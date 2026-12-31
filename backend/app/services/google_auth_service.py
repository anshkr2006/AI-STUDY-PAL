"""Google Identity Services ID-token verification and explicit account linking."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hmac
import logging
import secrets

from flask import current_app
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.auth_security import ExternalAuthIdentity, PendingRegistration
from app.models.user import User
from app.services.auth_security_service import AuthSecurityError, mask_email, utcnow

logger = logging.getLogger(__name__)

TRUSTED_GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})
AUTHORITATIVE_GOOGLE_DOMAINS = frozenset({"gmail.com", "googlemail.com"})
GOOGLE_CHALLENGE_TTL_MINUTES = 10


def is_google_authoritative_email(normalized_email: str, claims: dict[str, object]) -> bool:
    """Return True when Google authoritatively manages the email domain (Gmail or matching Workspace hd)."""
    if "@" not in normalized_email:
        return False
    domain = normalized_email.split("@", 1)[1].strip().lower()
    if domain in AUTHORITATIVE_GOOGLE_DOMAINS:
        return True
    hosted_domain = str(claims.get("hd") or "").strip().lower()
    return bool(hosted_domain and domain == hosted_domain)


def verify_google_id_token_claims(raw_credential: str, audience: str) -> dict[str, object]:
    """Verify a Google ID token via Google's official library and return validated claims."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    request_adapter = google_requests.Request()
    claims = google_id_token.verify_oauth2_token(
        raw_credential,
        request_adapter,
        audience,
    )
    if not isinstance(claims, dict):
        raise ValueError("Invalid Google token payload.")
    if claims.get("iss") not in TRUSTED_GOOGLE_ISSUERS:
        raise ValueError("Untrusted Google token issuer.")
    return claims


def is_google_auth_configured() -> tuple[bool, str]:
    """Return whether Google auth is enabled and has a configured client ID."""
    enabled = bool(current_app.config.get("GOOGLE_AUTH_ENABLED"))
    client_id = str(current_app.config.get("GOOGLE_CLIENT_ID") or "").strip()
    if not enabled or not client_id:
        return False, ""
    return True, client_id


def create_google_challenge_payload() -> tuple[dict[str, object], dict[str, str] | None]:
    """Create a session-bound single-use nonce payload when Google auth is enabled."""
    enabled, client_id = is_google_auth_configured()
    if not enabled:
        return {"enabled": False, "client_id": None, "nonce": None}, None

    now = utcnow()
    nonce = secrets.token_urlsafe(32)
    session_data = {
        "nonce": nonce,
        "expires_at": (now + timedelta(minutes=GOOGLE_CHALLENGE_TTL_MINUTES)).isoformat(),
    }
    return {"enabled": True, "client_id": client_id, "nonce": nonce}, session_data


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def authenticate_google_credential(
    *,
    raw_credential: str,
    session_challenge: dict[str, str] | list[dict[str, str]] | None,
) -> dict[str, object]:
    """Verify Google ID token + single-use nonce and authenticate or require explicit linking."""
    enabled, client_id = is_google_auth_configured()
    if not enabled:
        raise AuthSecurityError(
            "Google sign-in is not enabled on this server.",
            503,
            code="google_auth_disabled",
        )

    if not raw_credential or not isinstance(raw_credential, str):
        raise AuthSecurityError(
            "Google credential is required.",
            400,
            code="google_credential_missing",
        )

    now = utcnow()
    if isinstance(session_challenge, list):
        candidates = [c for c in session_challenge if isinstance(c, dict)]
    elif isinstance(session_challenge, dict):
        candidates = [session_challenge]
    else:
        candidates = []

    if not candidates:
        raise AuthSecurityError(
            "Google sign-in challenge expired or missing. Please try again.",
            400,
            code="google_nonce_invalid",
        )

    valid_candidates: list[dict[str, str]] = []
    for c in candidates:
        challenge_exp = _parse_iso_utc(c.get("expires_at"))
        expected_nonce = str(c.get("nonce") or "")
        if expected_nonce and challenge_exp is not None and challenge_exp > now:
            valid_candidates.append(c)

    if not valid_candidates:
        raise AuthSecurityError(
            "Google sign-in challenge expired. Please try again.",
            400,
            code="google_nonce_expired",
        )

    try:
        claims = verify_google_id_token_claims(raw_credential.strip(), client_id)
    except Exception as exc:
        logger.info("Google ID token verification failed")
        raise AuthSecurityError(
            "Google authentication could not be verified. Please try again.",
            401,
            code="google_token_invalid",
        ) from exc

    token_nonce = str(claims.get("nonce") or "")
    matched_idx = None
    for idx, cand in enumerate(valid_candidates):
        if token_nonce and hmac.compare_digest(token_nonce, str(cand.get("nonce") or "")):
            matched_idx = idx
            break
    if matched_idx is None:
        raise AuthSecurityError(
            "Google sign-in verification failed (nonce mismatch). Please try again.",
            401,
            code="google_nonce_mismatch",
        )
    remaining_challenges = [c for idx, c in enumerate(valid_candidates) if idx != matched_idx]

    sub = str(claims.get("sub") or "").strip()
    raw_email = str(claims.get("email") or "").strip()
    email_verified = claims.get("email_verified") is True
    display_name = str(claims.get("name") or "").strip()

    if not sub or not raw_email:
        raise AuthSecurityError(
            "Google account did not provide required identity claims.",
            400,
            code="google_claims_incomplete",
        )
    if not email_verified:
        raise AuthSecurityError(
            "Your Google account email must be verified before signing in.",
            403,
            code="google_email_unverified",
        )

    normalized_email = User.normalize_email(raw_email)

    # 1. Returning Google user
    existing_identity = ExternalAuthIdentity.query.filter_by(
        provider="google",
        provider_subject=sub,
    ).first()
    if existing_identity is not None:
        existing_identity.last_login_at = now
        existing_identity.provider_email = normalized_email
        existing_identity.email_verified = True
        db.session.commit()
        return {
            "status": "authenticated",
            "user": existing_identity.user,
            "is_new": False,
            "remaining_challenges": remaining_challenges,
        }

    # 2. Existing user with matching email -> NEVER silently merge; require authenticated linking
    existing_user = User.query.filter_by(email=normalized_email).first()
    if existing_user is not None:
        pending_link = {
            "provider": "google",
            "sub": sub,
            "email": normalized_email,
            "expires_at": (now + timedelta(minutes=GOOGLE_CHALLENGE_TTL_MINUTES)).isoformat(),
        }
        return {
            "status": "link_required",
            "pending_link": pending_link,
            "masked_email": mask_email(normalized_email),
            "remaining_challenges": remaining_challenges,
        }

    # 3. New Google user: require authoritative Google email domain (Gmail or Workspace hd)
    if not is_google_authoritative_email(normalized_email, claims):
        raise AuthSecurityError(
            "Please verify this non-Gmail email address via Sign Up first, then link your Google account.",
            403,
            code="google_additional_verification_required",
        )

    # Clean up any unverified pending registration for same verified authoritative email
    pending_reg = PendingRegistration.query.filter_by(email=normalized_email).first()
    if pending_reg is not None:
        db.session.delete(pending_reg)
        db.session.flush()

    fallback_name = normalized_email.split("@", 1)[0][:120] or "Student"
    safe_name = (display_name or fallback_name)[:120]
    new_user = User(
        name=safe_name,
        email=normalized_email,
        password=None,
        email_verified=True,
        email_verified_at=now,
        verification_required=True,
        session_version=1,
    )
    identity = ExternalAuthIdentity(
        user=new_user,
        provider="google",
        provider_subject=sub,
        provider_email=normalized_email,
        email_verified=True,
        created_at=now,
        last_login_at=now,
    )
    db.session.add(new_user)
    db.session.add(identity)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # Handle concurrent registration cleanly
        concurrent_identity = ExternalAuthIdentity.query.filter_by(
            provider="google",
            provider_subject=sub,
        ).first()
        if concurrent_identity is not None:
            return {
                "status": "authenticated",
                "user": concurrent_identity.user,
                "is_new": False,
                "remaining_challenges": remaining_challenges,
            }
        raise AuthSecurityError(
            "An account with this email already exists. Sign in with your password to link Google.",
            409,
            code="google_account_link_required",
            extra={"masked_email": mask_email(normalized_email)},
        )

    return {"status": "authenticated", "user": new_user, "is_new": True}


def complete_google_account_link(
    *,
    user: User,
    pending_link: dict[str, str] | None,
    password: str,
    explicit_consent: bool,
) -> ExternalAuthIdentity:
    """Explicitly link a verified pending Google subject to an authenticated existing User."""
    if not explicit_consent:
        raise AuthSecurityError(
            "Explicit consent is required to link your Google account.",
            400,
            code="google_link_consent_required",
        )
    if not isinstance(pending_link, dict):
        raise AuthSecurityError(
            "No pending Google link found. Please start Google sign-in again.",
            400,
            code="google_link_missing",
        )
    now = utcnow()
    exp = _parse_iso_utc(pending_link.get("expires_at"))
    if exp is None or exp <= now:
        raise AuthSecurityError(
            "Google account link request expired. Please try again.",
            400,
            code="google_link_expired",
        )

    if pending_link.get("email") != user.email:
        raise AuthSecurityError(
            "Google account email does not match your signed-in account.",
            403,
            code="google_link_email_mismatch",
        )

    if user.password_hash:
        if not password or not user.check_password(password):
            raise AuthSecurityError(
                "Current password is incorrect.",
                401,
                code="invalid_password",
            )

    sub = str(pending_link.get("sub") or "").strip()
    if not sub:
        raise AuthSecurityError("Invalid Google subject.", 400, code="google_link_missing")

    identity = ExternalAuthIdentity(
        user_id=user.id,
        provider="google",
        provider_subject=sub,
        provider_email=user.email,
        email_verified=True,
        created_at=now,
        last_login_at=now,
    )
    db.session.add(identity)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AuthSecurityError(
            "This Google identity or account is already linked.",
            409,
            code="google_already_linked",
        ) from exc

    return identity
