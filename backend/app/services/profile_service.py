"""Profile management, existing-email verification, password change, and Google unlinking."""

from __future__ import annotations

from datetime import timedelta
import hmac
import logging
import secrets

from flask import current_app
from sqlalchemy import text, update

from app.extensions import db
from app.models.auth_security import (
    EmailVerificationChallenge,
    ExternalAuthIdentity,
    PasswordResetToken,
)
from app.models.user import User
from app.services.auth_security_service import (
    AuthSecurityError,
    _as_utc,
    _compute_otp_hmac,
    _generate_numeric_otp,
    mask_email,
    utcnow,
)
from app.services.email_service import EmailDeliveryError, send_email
from app.services.email_templates import (
    render_password_changed_email,
    render_security_verification_email,
)

logger = logging.getLogger(__name__)

PURPOSE_EXISTING_EMAIL_OTP = "existing_email_otp"
PURPOSE_SET_PASSWORD_OTP = "set_password_otp"


def validate_profile_name(raw_name: object) -> str:
    """Validate and normalize a user's display name (supports international Unicode)."""
    if not isinstance(raw_name, str):
        raise AuthSecurityError("Full name is required.", 400, code="invalid_name")
    cleaned = raw_name.strip()
    if not cleaned:
        raise AuthSecurityError("Full name cannot be empty.", 400, code="invalid_name")
    if len(cleaned) < 2:
        raise AuthSecurityError(
            "Full name must be at least 2 characters.",
            400,
            code="invalid_name",
        )
    if len(cleaned) > 120:
        raise AuthSecurityError(
            "Full name must be 120 characters or fewer.",
            400,
            code="invalid_name",
        )
    if any(ord(ch) < 32 for ch in cleaned):
        raise AuthSecurityError(
            "Full name contains invalid control characters.",
            400,
            code="invalid_name",
        )
    return cleaned


def _issue_user_otp_challenge(
    *,
    user: User,
    purpose: str,
    client_ip: str | None = None,
) -> dict[str, object]:
    """Send a purpose-scoped 6-digit OTP to an authenticated user's registered email."""
    now = utcnow()
    otp_length = int(current_app.config.get("AUTH_OTP_LENGTH", 6))
    expiry_minutes = int(current_app.config.get("AUTH_OTP_EXPIRY_MINUTES", 10))
    cooldown_seconds = int(current_app.config.get("AUTH_OTP_RESEND_COOLDOWN_SECONDS", 60))
    max_attempts = int(current_app.config.get("AUTH_OTP_MAX_ATTEMPTS", 5))
    max_per_hour = int(current_app.config.get("AUTH_OTP_MAX_SENDS_PER_HOUR", 5))
    one_hour_ago = now - timedelta(hours=1)

    latest = (
        EmailVerificationChallenge.query.filter_by(
            user_id=user.id,
            purpose=purpose,
        )
        .order_by(EmailVerificationChallenge.created_at.desc(), EmailVerificationChallenge.id.desc())
        .first()
    )
    if latest is not None:
        elapsed = (now - _as_utc(latest.created_at)).total_seconds()
        if elapsed < cooldown_seconds:
            remaining = max(1, int(cooldown_seconds - elapsed))
            raise AuthSecurityError(
                f"Please wait {remaining} seconds before requesting another code.",
                429,
                code="otp_resend_cooldown",
                extra={"retry_after": remaining},
            )

    hourly_count = EmailVerificationChallenge.query.filter(
        EmailVerificationChallenge.user_id == user.id,
        EmailVerificationChallenge.purpose == purpose,
        EmailVerificationChallenge.created_at >= one_hour_ago,
    ).count()
    if hourly_count >= max_per_hour:
        raise AuthSecurityError(
            "Too many verification codes requested. Please try again later.",
            429,
            code="otp_hourly_limit",
            extra={"retry_after": 3600},
        )

    # Invalidate prior active OTPs of this purpose for this user
    db.session.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.user_id == user.id,
            EmailVerificationChallenge.purpose == purpose,
            EmailVerificationChallenge.consumed_at.is_(None),
            EmailVerificationChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )

    otp_code = _generate_numeric_otp(otp_length)
    nonce = secrets.token_hex(16)
    challenge = EmailVerificationChallenge(
        email=user.email,
        user_id=user.id,
        purpose=purpose,
        challenge_nonce=nonce,
        otp_hmac=_compute_otp_hmac(
            email=user.email,
            purpose=purpose,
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

    subject, text_body, html_body = render_security_verification_email(
        name=user.name,
        otp_code=otp_code,
        action_label="verify your account security action",
        expires_minutes=expiry_minutes,
    )
    try:
        send_email(
            to=user.email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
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
        "masked_email": mask_email(user.email),
        "resend_available_in": cooldown_seconds,
        "expires_in_seconds": expiry_minutes * 60,
    }


def _consume_user_otp_challenge(*, user: User, purpose: str, otp_code: str) -> None:
    """Verify and atomically consume a purpose-scoped OTP challenge for this user."""
    now = utcnow()
    cleaned_otp = "".join(ch for ch in (otp_code or "") if ch.isdigit())
    otp_length = int(current_app.config.get("AUTH_OTP_LENGTH", 6))

    if len(cleaned_otp) != otp_length:
        raise AuthSecurityError(
            f"Enter the {otp_length}-digit verification code.",
            400,
            code="invalid_otp_format",
        )

    challenge = (
        EmailVerificationChallenge.query.filter_by(
            user_id=user.id,
            email=user.email,
            purpose=purpose,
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
        email=user.email,
        purpose=purpose,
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
            "This verification code has already been used.",
            400,
            code="otp_already_consumed",
        )

def send_existing_email_verification_otp(
    *,
    user: User,
    client_ip: str | None = None,
) -> dict[str, object]:
    """Send a 6-digit OTP to an authenticated unverified user's registered email."""
    if user.email_verified:
        raise AuthSecurityError(
            "Your email address is already verified.",
            400,
            code="already_verified",
        )
    return _issue_user_otp_challenge(
        user=user,
        purpose=PURPOSE_EXISTING_EMAIL_OTP,
        client_ip=client_ip,
    )


def send_set_password_otp(
    *,
    user: User,
    client_ip: str | None = None,
) -> dict[str, object]:
    """Send a purpose-scoped OTP before allowing a Google-only account to set a password."""
    if user.password_hash:
        raise AuthSecurityError(
            "Your account already has a password. Use Change password instead.",
            400,
            code="password_already_set",
        )
    return _issue_user_otp_challenge(
        user=user,
        purpose=PURPOSE_SET_PASSWORD_OTP,
        client_ip=client_ip,
    )


def confirm_existing_email_verification_otp(*, user: User, otp_code: str) -> User:
    """Verify an existing-email OTP atomically and mark the user's email verified."""
    _consume_user_otp_challenge(
        user=user,
        purpose=PURPOSE_EXISTING_EMAIL_OTP,
        otp_code=otp_code,
    )
    user.email_verified = True
    user.email_verified_at = utcnow()
    db.session.commit()
    return user


def change_or_set_user_password(
    *,
    user: User,
    current_password: str,
    new_password: str,
    confirm_password: str,
    otp_code: str = "",
    google_credential: str = "",
    google_nonce: str = "",
    min_length: int = 8,
) -> User:
    """Change or set local password, revoke all prior sessions, and notify via email."""
    had_password = bool(user.password_hash)
    if had_password:
        if not current_password or not user.check_password(current_password):
            raise AuthSecurityError(
                "Current password is incorrect.",
                401,
                code="invalid_current_password",
            )
    else:
        if otp_code and otp_code.strip():
            _consume_user_otp_challenge(
                user=user,
                purpose=PURPOSE_SET_PASSWORD_OTP,
                otp_code=otp_code,
            )
        elif google_credential and google_nonce:
            from app.services.google_auth_service import verify_google_id_token

            verified_google = verify_google_id_token(
                credential=google_credential,
                expected_nonce=google_nonce,
            )
            linked = ExternalAuthIdentity.query.filter_by(
                user_id=user.id,
                provider="google",
                provider_subject=verified_google["sub"],
            ).first()
            if linked is None:
                raise AuthSecurityError(
                    "Google re-authentication did not match your linked Google account.",
                    403,
                    code="google_reauth_mismatch",
                )
        else:
            raise AuthSecurityError(
                "Fresh identity verification via email OTP or Google re-authentication is required to set a password.",
                403,
                code="fresh_verification_required",
            )

    if not isinstance(new_password, str) or len(new_password) < min_length:
        raise AuthSecurityError(
            f"New password must be at least {min_length} characters long.",
            400,
            code="invalid_password",
        )
    if new_password != confirm_password:
        raise AuthSecurityError(
            "Passwords do not match.",
            400,
            code="password_mismatch",
        )
    if had_password and user.check_password(new_password):
        raise AuthSecurityError(
            "New password must be different from your current password.",
            400,
            code="password_unchanged",
        )

    now = utcnow()
    user.set_password(new_password)
    user.session_version = (user.session_version or 1) + 1

    # Invalidate all outstanding reset tokens for this user
    db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.consumed_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )
    db.session.commit()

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
        )
    except EmailDeliveryError:
        logger.warning("Password changed notification failed for user_id=%s", user.id)

    return user


def disconnect_google_identity(
    *,
    user: User,
    current_password: str,
    explicit_consent: bool,
) -> None:
    """Atomically disconnect Google only if the user has a verified local password."""
    if not explicit_consent:
        raise AuthSecurityError(
            "Explicit confirmation is required to disconnect Google.",
            400,
            code="disconnect_consent_required",
        )

    # Lock the user row on PostgreSQL to prevent concurrent removal of the last login method
    locked_user = (
        db.session.query(User)
        .filter(User.id == user.id)
        .with_for_update()
        .one()
    )
    if not locked_user.password_hash:
        raise AuthSecurityError(
            "Set a local password before disconnecting Google so you do not lose access to your account.",
            400,
            code="last_auth_method",
        )
    if not current_password or not locked_user.check_password(current_password):
        raise AuthSecurityError(
            "Current password is incorrect.",
            401,
            code="invalid_current_password",
        )

    deleted = (
        db.session.query(ExternalAuthIdentity)
        .filter_by(user_id=locked_user.id, provider="google")
        .delete(synchronize_session=False)
    )
    if deleted == 0:
        db.session.rollback()
        raise AuthSecurityError(
            "Google account is not connected.",
            404,
            code="google_not_connected",
        )
    db.session.commit()
