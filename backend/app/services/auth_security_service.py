"""Security services for email OTP verification, password reset tokens, and session revocation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re
import secrets

from flask import current_app
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.auth_security import (
    EmailVerificationChallenge,
    PasswordResetToken,
    PendingRegistration,
)
from app.models.user import User
from app.services.email_service import EmailDeliveryError, send_email
from app.services.email_templates import (
    render_password_changed_email,
    render_password_reset_email,
    render_verification_otp_email,
)

logger = logging.getLogger(__name__)

PURPOSE_SIGNUP_OTP = "signup_otp"
PURPOSE_PASSWORD_RESET = "password_reset"
PENDING_REGISTRATION_TTL_MINUTES = 30
GENERIC_FORGOT_PASSWORD_MESSAGE = (
    "If an account exists for this email address, you will receive a password reset link shortly."
)
EMAIL_FORMAT_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RESERVED_PROD_TLDS = (".invalid", ".local", ".localhost")


def validate_email_address(raw_email: str) -> str:
    """Validate and normalize an email address while blocking reserved TLDs in production."""
    if not isinstance(raw_email, str) or not raw_email.strip():
        raise ValueError("Email is required.")
    normalized = raw_email.strip().lower()
    if len(normalized) > 255 or not EMAIL_FORMAT_REGEX.match(normalized):
        raise ValueError("Email format is invalid.")
    local, domain = normalized.split("@", 1)
    if (
        ".." in normalized
        or local.startswith(".")
        or local.endswith(".")
        or domain.startswith(".")
        or domain.endswith(".")
    ):
        raise ValueError("Email format is invalid.")
    is_prod = current_app.config.get("FLASK_ENV") == "production" and not current_app.config.get("TESTING")
    if is_prod and any(domain.endswith(tld) or domain == tld.lstrip(".") for tld in _RESERVED_PROD_TLDS):
        raise ValueError("Email domain is not valid for registration.")
    return normalized


class AuthSecurityError(Exception):
    """Domain error with HTTP status code and optional structured payload."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        *,
        code: str = "auth_error",
        extra: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.extra = extra or {}


def utcnow() -> datetime:
    """Return the current timezone-aware UTC datetime (monkeypatch-friendly for tests)."""
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    """Normalize naive SQLite datetimes to UTC for safe comparisons."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def mask_email(email: str) -> str:
    """Mask an email address for UI display without exposing full local part."""
    normalized = (email or "").strip().lower()
    if "@" not in normalized:
        return "***"
    local, domain = normalized.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[0]}{'*' * min(len(local) - 2, 4)}{local[-1]}"
    return f"{masked_local}@{domain}"


def _otp_hmac_key() -> bytes:
    """Return the dedicated HMAC key for short numeric OTP digests."""
    configured = str(current_app.config.get("AUTH_OTP_HMAC_SECRET") or "").strip()
    if configured:
        return configured.encode("utf-8")
    secret_key = str(current_app.config.get("SECRET_KEY") or "fallback-dev-key")
    return hashlib.sha256(f"{secret_key}:auth-otp-hmac-v1".encode("utf-8")).digest()


def _compute_otp_hmac(
    *,
    email: str,
    purpose: str,
    challenge_nonce: str,
    otp_code: str,
) -> str:
    """Compute a keyed SHA-256 HMAC bound to challenge nonce, email, and purpose."""
    message = f"{purpose}:{email}:{challenge_nonce}:{otp_code}".encode("utf-8")
    return hmac.new(_otp_hmac_key(), message, hashlib.sha256).hexdigest()


def _hash_reset_token(raw_token: str, *, purpose: str = PURPOSE_PASSWORD_RESET) -> str:
    """Compute a SHA-256 digest bound to token purpose."""
    payload = f"{purpose}:{raw_token}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _generate_numeric_otp(length: int) -> str:
    """Generate a cryptographically random numeric OTP of the configured length."""
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def _trusted_public_app_url() -> str:
    """Return the configured trusted PUBLIC_APP_URL (never untrusted Host headers)."""
    url = str(current_app.config.get("PUBLIC_APP_URL") or "http://localhost:5173").strip()
    return url.rstrip("/")


def _cleanup_expired_pending(email: str, now: datetime) -> None:
    """Remove expired pending registrations for an email so legitimate users can retry."""
    existing = PendingRegistration.query.filter_by(email=email).first()
    if existing is not None and _as_utc(existing.expires_at) <= now:
        db.session.delete(existing)
        db.session.flush()


def _enforce_otp_send_limits(email: str, client_ip: str | None, now: datetime) -> None:
    """Enforce cumulative hourly send limits across normalized email and client IP."""
    one_hour_ago = now - timedelta(hours=1)
    max_per_email = int(current_app.config.get("AUTH_OTP_MAX_SENDS_PER_HOUR", 5))
    max_per_ip = max(max_per_email * 3, 15)

    email_sends = EmailVerificationChallenge.query.filter(
        EmailVerificationChallenge.email == email,
        EmailVerificationChallenge.purpose == PURPOSE_SIGNUP_OTP,
        EmailVerificationChallenge.created_at >= one_hour_ago,
    ).count()
    if email_sends >= max_per_email:
        raise AuthSecurityError(
            "Too many verification codes requested. Please try again later.",
            429,
            code="otp_hourly_limit",
            extra={"retry_after": 3600},
        )

    if client_ip:
        ip_sends = EmailVerificationChallenge.query.filter(
            EmailVerificationChallenge.ip_address == client_ip,
            EmailVerificationChallenge.purpose == PURPOSE_SIGNUP_OTP,
            EmailVerificationChallenge.created_at >= one_hour_ago,
        ).count()
        if ip_sends >= max_per_ip:
            raise AuthSecurityError(
                "Too many verification requests from this network. Please try again later.",
                429,
                code="otp_ip_limit",
                extra={"retry_after": 3600},
            )


def start_signup_verification(
    *,
    name: str,
    email: str,
    password: str,
    client_ip: str | None = None,
) -> dict[str, object]:
    """Create a pending registration and dispatch a 6-digit email OTP without enumeration."""
    now = utcnow()
    normalized_email = User.normalize_email(email)
    otp_length = int(current_app.config.get("AUTH_OTP_LENGTH", 6))
    expiry_minutes = int(current_app.config.get("AUTH_OTP_EXPIRY_MINUTES", 10))
    cooldown_seconds = int(current_app.config.get("AUTH_OTP_RESEND_COOLDOWN_SECONDS", 60))
    max_attempts = int(current_app.config.get("AUTH_OTP_MAX_ATTEMPTS", 5))

    # Avoid account enumeration and prevent overwriting existing verified or active pending accounts.
    existing_user = User.query.filter_by(email=normalized_email).first()
    if existing_user is not None:
        generate_password_hash(password)
        return {
            "masked_email": mask_email(normalized_email),
            "resend_available_in": cooldown_seconds,
            "expires_in_seconds": expiry_minutes * 60,
        }

    _cleanup_expired_pending(normalized_email, now)
    existing_pending = PendingRegistration.query.filter_by(email=normalized_email).first()
    if existing_pending is not None:
        # Prevent pre-hijacking: never replace an active pending registration's password.
        generate_password_hash(password)
        return {
            "masked_email": mask_email(normalized_email),
            "resend_available_in": cooldown_seconds,
            "expires_in_seconds": expiry_minutes * 60,
        }

    _enforce_otp_send_limits(normalized_email, client_ip, now)

    pending = PendingRegistration(
        name=name.strip(),
        email=normalized_email,
        password_hash=generate_password_hash(password),
        created_at=now,
        updated_at=now,
        expires_at=now + timedelta(minutes=max(PENDING_REGISTRATION_TTL_MINUTES, expiry_minutes)),
    )
    try:
        db.session.add(pending)
        db.session.flush()
    except IntegrityError:
        # Concurrent signup race for the same email: another request already staged it.
        db.session.rollback()
        return {
            "masked_email": mask_email(normalized_email),
            "resend_available_in": cooldown_seconds,
            "expires_in_seconds": expiry_minutes * 60,
        }

    otp_code = _generate_numeric_otp(otp_length)
    nonce = secrets.token_hex(16)
    challenge = EmailVerificationChallenge(
        email=normalized_email,
        pending_registration_id=pending.id,
        purpose=PURPOSE_SIGNUP_OTP,
        challenge_nonce=nonce,
        otp_hmac=_compute_otp_hmac(
            email=normalized_email,
            purpose=PURPOSE_SIGNUP_OTP,
            challenge_nonce=nonce,
            otp_code=otp_code,
        ),
        attempt_count=0,
        max_attempts=max_attempts,
        created_at=now,
        expires_at=now + timedelta(minutes=expiry_minutes),
        ip_address=(client_ip or "")[:64] or None,
    )
    db.session.add(challenge)
    db.session.flush()

    subject, text_body, html_body = render_verification_otp_email(
        name=pending.name,
        otp_code=otp_code,
        expires_minutes=expiry_minutes,
    )
    try:
        send_email(
            to=normalized_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category="signup",
        )
    except EmailDeliveryError as exc:
        db.session.rollback()
        raise AuthSecurityError(
            "Unable to deliver verification email right now. Please try again shortly.",
            503,
            code="email_delivery_failed",
        ) from exc

    db.session.commit()
    return {
        "masked_email": mask_email(normalized_email),
        "resend_available_in": cooldown_seconds,
        "expires_in_seconds": expiry_minutes * 60,
    }


def resend_signup_otp(*, email: str, client_ip: str | None = None) -> dict[str, object]:
    """Invalidate prior active OTPs and issue a fresh verification code with cooldown/rate limits."""
    now = utcnow()
    normalized_email = User.normalize_email(email)
    otp_length = int(current_app.config.get("AUTH_OTP_LENGTH", 6))
    expiry_minutes = int(current_app.config.get("AUTH_OTP_EXPIRY_MINUTES", 10))
    cooldown_seconds = int(current_app.config.get("AUTH_OTP_RESEND_COOLDOWN_SECONDS", 60))
    max_attempts = int(current_app.config.get("AUTH_OTP_MAX_ATTEMPTS", 5))

    latest_challenge = (
        EmailVerificationChallenge.query.filter_by(
            email=normalized_email,
            purpose=PURPOSE_SIGNUP_OTP,
        )
        .order_by(EmailVerificationChallenge.created_at.desc(), EmailVerificationChallenge.id.desc())
        .first()
    )
    if latest_challenge is not None:
        elapsed = (now - _as_utc(latest_challenge.created_at)).total_seconds()
        if elapsed < cooldown_seconds:
            remaining = max(1, int(cooldown_seconds - elapsed))
            raise AuthSecurityError(
                f"Please wait {remaining} seconds before requesting another code.",
                429,
                code="otp_resend_cooldown",
                extra={"retry_after": remaining},
            )

    _enforce_otp_send_limits(normalized_email, client_ip, now)

    existing_user = User.query.filter_by(email=normalized_email).first()
    if existing_user is not None:
        return {
            "masked_email": mask_email(normalized_email),
            "resend_available_in": cooldown_seconds,
            "expires_in_seconds": expiry_minutes * 60,
        }

    pending = PendingRegistration.query.filter_by(email=normalized_email).first()
    if pending is None or _as_utc(pending.expires_at) <= now:
        if pending is not None:
            db.session.delete(pending)
            db.session.commit()
        return {
            "masked_email": mask_email(normalized_email),
            "resend_available_in": cooldown_seconds,
            "expires_in_seconds": expiry_minutes * 60,
        }

    # Invalidate all prior active challenges while preserving historical rows for hourly limits.
    db.session.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.email == normalized_email,
            EmailVerificationChallenge.purpose == PURPOSE_SIGNUP_OTP,
            EmailVerificationChallenge.consumed_at.is_(None),
            EmailVerificationChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )

    pending.expires_at = now + timedelta(minutes=max(PENDING_REGISTRATION_TTL_MINUTES, expiry_minutes))
    otp_code = _generate_numeric_otp(otp_length)
    nonce = secrets.token_hex(16)
    challenge = EmailVerificationChallenge(
        email=normalized_email,
        pending_registration_id=pending.id,
        purpose=PURPOSE_SIGNUP_OTP,
        challenge_nonce=nonce,
        otp_hmac=_compute_otp_hmac(
            email=normalized_email,
            purpose=PURPOSE_SIGNUP_OTP,
            challenge_nonce=nonce,
            otp_code=otp_code,
        ),
        attempt_count=0,
        max_attempts=max_attempts,
        created_at=now,
        expires_at=now + timedelta(minutes=expiry_minutes),
        ip_address=(client_ip or "")[:64] or None,
    )
    db.session.add(challenge)
    db.session.flush()

    subject, text_body, html_body = render_verification_otp_email(
        name=pending.name,
        otp_code=otp_code,
        expires_minutes=expiry_minutes,
    )
    try:
        send_email(
            to=normalized_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category="signup",
        )
    except EmailDeliveryError as exc:
        db.session.rollback()
        raise AuthSecurityError(
            "Unable to deliver verification email right now. Please try again shortly.",
            503,
            code="email_delivery_failed",
        ) from exc

    db.session.commit()
    return {
        "masked_email": mask_email(normalized_email),
        "resend_available_in": cooldown_seconds,
        "expires_in_seconds": expiry_minutes * 60,
    }


def verify_signup_otp(*, email: str, otp_code: str) -> User:
    """Verify a 6-digit OTP atomically, activate the User account, and consume the challenge."""
    now = utcnow()
    normalized_email = User.normalize_email(email)
    cleaned_otp = "".join(ch for ch in (otp_code or "") if ch.isdigit())
    otp_length = int(current_app.config.get("AUTH_OTP_LENGTH", 6))

    if len(cleaned_otp) != otp_length:
        raise AuthSecurityError(
            f"Enter the {otp_length}-digit verification code.",
            400,
            code="invalid_otp_format",
        )

    pending = PendingRegistration.query.filter_by(email=normalized_email).first()
    if pending is None or _as_utc(pending.expires_at) <= now:
        raise AuthSecurityError(
            "Invalid or expired verification code.",
            400,
            code="otp_invalid_or_expired",
        )

    challenge = (
        EmailVerificationChallenge.query.filter_by(
            pending_registration_id=pending.id,
            email=normalized_email,
            purpose=PURPOSE_SIGNUP_OTP,
        )
        .filter(
            EmailVerificationChallenge.consumed_at.is_(None),
            EmailVerificationChallenge.invalidated_at.is_(None),
        )
        .order_by(EmailVerificationChallenge.created_at.desc(), EmailVerificationChallenge.id.desc())
        .first()
    )
    if challenge is None:
        raise AuthSecurityError(
            "Invalid or expired verification code.",
            400,
            code="otp_invalid_or_expired",
        )

    if _as_utc(challenge.expires_at) <= now:
        raise AuthSecurityError(
            "This verification code has expired. Request a new code to continue.",
            400,
            code="otp_expired",
        )

    if challenge.attempt_count >= challenge.max_attempts:
        raise AuthSecurityError(
            "Too many incorrect attempts. Please request a new verification code.",
            429,
            code="otp_attempts_exceeded",
            extra={"attempts_remaining": 0},
        )

    expected_hmac = _compute_otp_hmac(
        email=normalized_email,
        purpose=PURPOSE_SIGNUP_OTP,
        challenge_nonce=challenge.challenge_nonce,
        otp_code=cleaned_otp,
    )
    if not hmac.compare_digest(expected_hmac, challenge.otp_hmac):
        db.session.execute(
            update(EmailVerificationChallenge)
            .where(
                EmailVerificationChallenge.id == challenge.id,
                EmailVerificationChallenge.consumed_at.is_(None),
                EmailVerificationChallenge.invalidated_at.is_(None),
            )
            .values(attempt_count=EmailVerificationChallenge.attempt_count + 1)
        )
        db.session.commit()
        db.session.refresh(challenge)
        remaining = max(0, challenge.max_attempts - challenge.attempt_count)
        if remaining == 0:
            raise AuthSecurityError(
                "Too many incorrect attempts. Please request a new verification code.",
                429,
                code="otp_attempts_exceeded",
                extra={"attempts_remaining": 0},
            )
        raise AuthSecurityError(
            f"Incorrect verification code. {remaining} attempt(s) remaining.",
            400,
            code="otp_incorrect",
            extra={"attempts_remaining": remaining},
        )

    # Atomic conditional consume to prevent concurrent OTP reuse.
    result = db.session.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.id == challenge.id,
            EmailVerificationChallenge.consumed_at.is_(None),
            EmailVerificationChallenge.invalidated_at.is_(None),
            EmailVerificationChallenge.attempt_count < EmailVerificationChallenge.max_attempts,
        )
        .values(consumed_at=now)
    )
    if result.rowcount != 1:
        db.session.rollback()
        raise AuthSecurityError(
            "This verification code has already been used. Please sign in or request a new code.",
            400,
            code="otp_already_consumed",
        )

    user = User(
        name=pending.name,
        email=pending.email,
        email_verified=True,
        email_verified_at=now,
        verification_required=True,
        session_version=1,
    )
    user.password_hash = pending.password_hash

    try:
        db.session.add(user)
        db.session.flush()
        db.session.delete(pending)
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AuthSecurityError(
            "This email is already verified. Please sign in.",
            409,
            code="already_verified",
        ) from exc

    return user


def request_password_reset(*, email: str, client_ip: str | None = None) -> str:
    """Create a single-use password reset token and email a trusted reset link without enumeration."""
    now = utcnow()
    normalized_email = User.normalize_email(email)
    expiry_minutes = int(current_app.config.get("AUTH_RESET_EXPIRY_MINUTES", 15))
    max_per_hour = int(current_app.config.get("AUTH_RESET_MAX_SENDS_PER_HOUR", 5))
    one_hour_ago = now - timedelta(hours=1)

    user = User.query.filter_by(email=normalized_email).first()
    if user is None:
        # Balance work without revealing whether the account exists.
        _hash_reset_token(secrets.token_urlsafe(32))
        return GENERIC_FORGOT_PASSWORD_MESSAGE

    recent_count = PasswordResetToken.query.filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.created_at >= one_hour_ago,
    ).count()
    if recent_count >= max_per_hour:
        return GENERIC_FORGOT_PASSWORD_MESSAGE

    if client_ip:
        ip_count = PasswordResetToken.query.filter(
            PasswordResetToken.requested_ip == client_ip,
            PasswordResetToken.created_at >= one_hour_ago,
        ).count()
        if ip_count >= max(max_per_hour * 3, 15):
            return GENERIC_FORGOT_PASSWORD_MESSAGE

    # Invalidate previous outstanding reset links for this account.
    db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.purpose == PURPOSE_PASSWORD_RESET,
            PasswordResetToken.consumed_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )

    raw_token = secrets.token_urlsafe(32)
    token_record = PasswordResetToken(
        user_id=user.id,
        purpose=PURPOSE_PASSWORD_RESET,
        token_digest=_hash_reset_token(raw_token, purpose=PURPOSE_PASSWORD_RESET),
        created_at=now,
        expires_at=now + timedelta(minutes=expiry_minutes),
        requested_ip=(client_ip or "")[:64] or None,
    )
    db.session.add(token_record)
    db.session.flush()

    reset_url = f"{_trusted_public_app_url()}/reset-password#token={raw_token}"
    subject, text_body, html_body = render_password_reset_email(
        name=user.name,
        reset_url=reset_url,
        expires_minutes=expiry_minutes,
    )
    try:
        send_email(
            to=user.email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category="security",
        )
    except EmailDeliveryError as exc:
        db.session.rollback()
        logger.warning("Password reset delivery suppressed/failed (%s)", type(exc).__name__)
        return GENERIC_FORGOT_PASSWORD_MESSAGE

    db.session.commit()
    return GENERIC_FORGOT_PASSWORD_MESSAGE


def validate_reset_token(*, raw_token: str) -> PasswordResetToken:
    """Validate a password reset token without consuming it."""
    token = (raw_token or "").strip()
    if len(token) < 20:
        raise AuthSecurityError(
            "This password reset link is invalid or has expired.",
            400,
            code="reset_token_invalid",
        )

    now = utcnow()
    digest = _hash_reset_token(token, purpose=PURPOSE_PASSWORD_RESET)
    record = PasswordResetToken.query.filter_by(
        token_digest=digest,
        purpose=PURPOSE_PASSWORD_RESET,
    ).first()
    if (
        record is None
        or record.consumed_at is not None
        or record.invalidated_at is not None
        or _as_utc(record.expires_at) <= now
    ):
        raise AuthSecurityError(
            "This password reset link is invalid or has expired.",
            400,
            code="reset_token_invalid",
        )
    return record


def complete_password_reset(*, raw_token: str, new_password: str) -> User:
    """Atomically consume a reset token, update the password, and revoke all existing sessions."""
    record = validate_reset_token(raw_token=raw_token)
    now = utcnow()

    result = db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == record.id,
            PasswordResetToken.purpose == PURPOSE_PASSWORD_RESET,
            PasswordResetToken.consumed_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(consumed_at=now)
    )
    if result.rowcount != 1:
        db.session.rollback()
        raise AuthSecurityError(
            "This password reset link has already been used or expired.",
            400,
            code="reset_token_consumed",
        )

    user = db.session.get(User, record.user_id)
    if user is None:
        db.session.rollback()
        raise AuthSecurityError(
            "This password reset link is invalid.",
            400,
            code="reset_token_invalid",
        )

    user.set_password(new_password)
    user.session_version = (user.session_version or 1) + 1

    # Invalidate any other outstanding reset tokens for this user.
    db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != record.id,
            PasswordResetToken.consumed_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )
    db.session.commit()

    from app.services.session_service import revoke_all_user_sessions

    revoke_all_user_sessions(user.id, reason="password_reset")

    # Best-effort confirmation email (password reset already succeeded).
    subject, text_body, html_body = render_password_changed_email(
        name=user.name,
        changed_at=now,
    )
    try:
        send_email(
            to=user.email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category="security",
        )
    except EmailDeliveryError:
        logger.warning("Password changed notification delivery failed for user_id=%s", user.id)

    return user
