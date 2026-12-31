"""Authentication Blueprint for registration, login, logout, and session status."""

import io
import re
from flask import Blueprint, current_app, g, jsonify, make_response, request, send_file, session
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.models.auth_security import ExternalAuthIdentity
from app.models.user import User
from app.services.account_privacy_service import (
    PURPOSE_DATA_EXPORT_OTP,
    build_user_data_export_zip,
    delete_user_account_permanently,
    get_account_deletion_summary,
    send_account_delete_otp,
    send_data_export_otp,
    verify_fresh_identity,
)
from app.services.auth_security_service import (
    AuthSecurityError,
    complete_password_reset,
    request_password_reset,
    resend_signup_otp,
    start_signup_verification,
    utcnow,
    validate_email_address,
    validate_reset_token,
    verify_signup_otp,
)
from app.services.storage_service import StorageUnavailableError, get_avatar_bytes
from app.services.avatar_service import (
    AvatarValidationError,
    delete_avatar_file,
    process_and_save_avatar,
    resolve_avatar_path,
)
from app.services.google_auth_service import (
    authenticate_google_credential,
    complete_google_account_link,
    create_google_challenge_payload,
    is_google_auth_configured,
)
from app.services.profile_service import (
    change_or_set_user_password,
    confirm_existing_email_verification_otp,
    disconnect_google_identity,
    send_existing_email_verification_otp,
    send_set_password_otp,
    validate_profile_name,
)
from app.services.session_service import (
    create_auth_session,
    list_user_sessions,
    revoke_other_user_sessions,
    revoke_user_session,
    rotate_current_session_credential,
)

auth_bp = Blueprint("auth", __name__)

_GUEST_RESTRICTED_ENDPOINTS = {
    "auth.verify_email",
    "auth.resend_otp",
    "auth.update_preferences",
    "auth.google_link",
    "auth.get_profile",
    "auth.update_profile",
    "auth.upload_avatar",
    "auth.remove_avatar",
    "auth.send_existing_email_otp",
    "auth.confirm_existing_email_otp",
    "auth.set_password_send_otp",
    "auth.change_password",
    "auth.google_disconnect",
    "auth.list_sessions",
    "auth.revoke_session",
    "auth.revoke_other_sessions",
    "auth.request_export_otp",
    "auth.export_account_data",
    "auth.account_deletion_summary",
    "auth.request_delete_otp",
    "auth.delete_account",
}


@auth_bp.before_request
def _block_restricted_guest_endpoints():
    if (
        current_user.is_authenticated
        and getattr(current_user, "is_guest", False)
        and request.endpoint in _GUEST_RESTRICTED_ENDPOINTS
    ):
        from app.services.guest_service import guest_restricted_response

        return guest_restricted_response("Account settings and security actions")


def _establish_user_session(user: User, *, auth_method: str, remember: bool = False):
    """Create a server-backed AuthSession and bind Flask-Login to it."""
    if (
        current_user.is_authenticated
        and getattr(current_user, "is_guest", False)
        and current_user.id != user.id
    ):
        old_guest_id = current_user.id
        logout_user()
        try:
            from app.services.guest_cleanup_service import cleanup_guest_user

            cleanup_guest_user(old_guest_id)
        except Exception:
            db.session.rollback()

    auth_session, raw_secret = create_auth_session(
        user.id,
        user_agent=request.headers.get("User-Agent"),
        auth_method=auth_method,
        is_remembered=remember,
    )
    session.permanent = bool(remember)
    g.current_auth_session_id = auth_session.public_id
    g.current_auth_session_secret = raw_secret
    login_user(user, remember=remember)
    session["auth_sid"] = auth_session.public_id
    session["auth_secret"] = raw_secret
    return auth_session

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def _serialize_user(user: User) -> dict[str, object]:
    """Return safe public user fields and study preferences without sensitive attributes."""
    google_identity = ExternalAuthIdentity.query.filter_by(
        user_id=user.id, provider="google"
    ).first()
    google_enabled, _ = is_google_auth_configured()
    avatar_url = None
    if user.avatar_filename and user.avatar_updated_at:
        avatar_url = f"/api/auth/avatar/{user.id}?v={int(user.avatar_updated_at.timestamp())}"

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "is_guest": bool(getattr(user, "is_guest", False)),
        "guest_expires_at": (
            user.guest_expires_at.isoformat()
            if getattr(user, "guest_expires_at", None) is not None
            else None
        ),
        "email_verified": bool(user.email_verified),
        "has_password": bool(user.password_hash),
        "google_connected": google_identity is not None,
        "google_email": google_identity.provider_email if google_identity else None,
        "google_auth_enabled": google_enabled,
        "avatar_url": avatar_url,
        "created_at": user.created_at.isoformat(),
        "preferences": {
            "default_daily_hours": user.default_daily_hours,
            "default_quiz_difficulty": user.default_quiz_difficulty,
            "external_ai_consent": user.external_ai_consent,
        },
    }


def _client_ip() -> str | None:
    """Return the request remote address for rate-limit and abuse accounting."""
    return (request.remote_addr or "").strip() or None


@auth_bp.after_request
def _add_auth_security_headers(response):
    """Prevent auth pages/responses from leaking tokens via Referrer headers."""
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@auth_bp.route("/csrf-token", methods=["GET"])
def get_csrf_token():
    """Return a CSRF token for state-changing API requests."""
    return jsonify({"csrf_token": generate_csrf()}), 200


@auth_bp.route("/register", methods=["POST"])
@limiter.limit("10 per minute")
def register():
    """Validate registration and dispatch a 6-digit email verification OTP."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_name = payload.get("name")
    raw_email = payload.get("email")
    raw_password = payload.get("password")

    errors: dict[str, str] = {}

    if not isinstance(raw_name, str) or not raw_name.strip():
        errors["name"] = "Name is required."
    elif len(raw_name.strip()) > 120:
        errors["name"] = "Name must be 120 characters or fewer."

    normalized_email = ""
    if not isinstance(raw_email, str) or not raw_email.strip():
        errors["email"] = "Email is required."
    else:
        try:
            normalized_email = validate_email_address(raw_email)
        except ValueError as exc:
            errors["email"] = str(exc)

    if not isinstance(raw_password, str) or not raw_password:
        errors["password"] = "Password is required."
    elif len(raw_password) < MIN_PASSWORD_LENGTH:
        errors["password"] = (
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )

    if errors:
        return jsonify({"error": "Invalid input.", "details": errors}), 400

    try:
        result = start_signup_verification(
            name=raw_name.strip(),
            email=normalized_email,
            password=raw_password,
            client_ip=_client_ip(),
        )
        return (
            jsonify(
                {
                    "message": "If this email is eligible for registration, a verification code has been sent.",
                    "verification_required": True,
                    **result,
                }
            ),
            202,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during registration."}), 500


@auth_bp.route("/verify-email", methods=["POST"])
@limiter.limit("10 per minute")
def verify_email():
    """Verify a 6-digit signup OTP and activate the student account."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_email = payload.get("email")
    raw_otp = payload.get("otp")
    if not isinstance(raw_email, str) or not raw_email.strip():
        return jsonify({"error": "Email is required."}), 400
    if not isinstance(raw_otp, str) or not raw_otp.strip():
        return jsonify({"error": "Verification code is required."}), 400

    try:
        normalized_email = validate_email_address(raw_email)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        user = verify_signup_otp(email=normalized_email, otp_code=raw_otp)
        return (
            jsonify(
                {
                    "message": "Email verified successfully. Please sign in.",
                    "user": _serialize_user(user),
                }
            ),
            200,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during verification."}), 500


@auth_bp.route("/resend-otp", methods=["POST"])
@limiter.limit("10 per minute")
def resend_otp():
    """Re-issue a fresh signup verification OTP subject to cooldown and hourly limits."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_email = payload.get("email")
    if not isinstance(raw_email, str) or not raw_email.strip():
        return jsonify({"error": "Email is required."}), 400

    try:
        normalized_email = validate_email_address(raw_email)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        result = resend_signup_otp(email=normalized_email, client_ip=_client_ip())
        return (
            jsonify(
                {
                    "message": "If this email has a pending registration, a new verification code has been sent.",
                    **result,
                }
            ),
            202,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while resending verification code."}), 500


@auth_bp.route("/forgot-password", methods=["POST"])
@limiter.limit("10 per minute")
def forgot_password():
    """Send a password reset link if the account exists, using a generic response."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_email = payload.get("email")
    if not isinstance(raw_email, str) or not raw_email.strip():
        return jsonify({"error": "Email is required."}), 400

    try:
        normalized_email = validate_email_address(raw_email)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        message = request_password_reset(email=normalized_email, client_ip=_client_ip())
        return jsonify({"message": message}), 200
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while processing request."}), 500


@auth_bp.route("/reset-password/validate", methods=["POST"])
@limiter.limit("20 per minute")
def validate_password_reset():
    """Validate a password reset token from JSON body without consuming it."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_token = payload.get("token")
    if not isinstance(raw_token, str) or not raw_token.strip():
        return jsonify({"valid": False, "error": "Reset token is missing."}), 400

    try:
        validate_reset_token(raw_token=raw_token)
        return jsonify({"valid": True}), 200
    except AuthSecurityError as exc:
        return jsonify({"valid": False, "error": exc.message, "code": exc.code}), exc.status_code


@auth_bp.route("/reset-password", methods=["POST"])
@limiter.limit("10 per minute")
def reset_password():
    """Consume a valid reset token, update the password, and invalidate existing sessions."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_token = payload.get("token")
    raw_password = payload.get("password")
    raw_confirm = payload.get("confirm_password")

    if not isinstance(raw_token, str) or not raw_token.strip():
        return jsonify({"error": "Reset token is required.", "code": "reset_token_invalid"}), 400
    if not isinstance(raw_password, str) or len(raw_password) < MIN_PASSWORD_LENGTH:
        return (
            jsonify(
                {
                    "error": f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.",
                    "code": "invalid_password",
                }
            ),
            400,
        )
    if raw_confirm is not None and raw_password != raw_confirm:
        return jsonify({"error": "Passwords do not match.", "code": "password_mismatch"}), 400

    try:
        complete_password_reset(raw_token=raw_token, new_password=raw_password)
        logout_user()
        session.clear()
        return (
            jsonify(
                {
                    "message": "Your password has been updated. Please sign in with your new password."
                }
            ),
            200,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while resetting password."}), 500


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    """Authenticate a user and establish a secure session."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_email = payload.get("email")
    raw_password = payload.get("password")

    errors: dict[str, str] = {}
    if not isinstance(raw_email, str) or not raw_email.strip():
        errors["email"] = "Email is required."
    if not isinstance(raw_password, str) or not raw_password:
        errors["password"] = "Password is required."

    if errors:
        return jsonify({"error": "Invalid input.", "details": errors}), 400

    normalized_email = User.normalize_email(raw_email)
    user = User.query.filter_by(email=normalized_email).first()

    if user is None or not user.check_password(raw_password):
        return jsonify({"error": "Invalid email or password."}), 401

    if user.verification_required and not user.email_verified:
        return jsonify({"error": "Please verify your email address before signing in."}), 403

    remember = bool(payload.get("remember"))
    _establish_user_session(user, auth_method="password", remember=remember)
    return (
        jsonify(
            {
                "message": "Logged in successfully.",
                "user": _serialize_user(user),
            }
        ),
        200,
    )


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Clear the authenticated user session and revoke its server-side record."""
    was_guest = bool(getattr(current_user, "is_guest", False))
    old_id = current_user.id
    auth_sid = session.get("auth_sid")
    if auth_sid:
        try:
            revoke_user_session(
                current_user.id,
                auth_sid,
                reason="logout",
                allow_current=True,
            )
        except SQLAlchemyError:
            db.session.rollback()
    csrf_token = session.get("csrf_token")
    logout_user()
    session.clear()
    if csrf_token:
        session["csrf_token"] = csrf_token
    if was_guest:
        try:
            from app.services.guest_cleanup_service import cleanup_guest_user

            cleanup_guest_user(old_id)
        except Exception:
            db.session.rollback()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def get_current_user():
    """Return the currently authenticated user's profile details."""
    payload = {"user": _serialize_user(current_user)}
    if getattr(current_user, "is_guest", False):
        from app.services.guest_service import get_guest_status

        payload["guest"] = get_guest_status(current_user)
    return jsonify(payload), 200


@auth_bp.route("/preferences", methods=["GET"])
@login_required
def get_preferences():
    """Return the authenticated user's persisted study preferences."""
    return jsonify({"preferences": _serialize_user(current_user)["preferences"]}), 200


@auth_bp.route("/preferences", methods=["PATCH"])
@login_required
def update_preferences():
    """Update and persist the authenticated user's study preferences."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    if "default_daily_hours" in payload:
        try:
            hours = float(payload["default_daily_hours"])
        except (TypeError, ValueError):
            return jsonify({"error": "default_daily_hours must be a number."}), 400
        if not (0.5 <= hours <= 16.0):
            return (
                jsonify({"error": "default_daily_hours must be between 0.5 and 16."}),
                400,
            )
        current_user.default_daily_hours = hours

    if "default_quiz_difficulty" in payload:
        diff = str(payload["default_quiz_difficulty"] or "").strip().lower()
        if diff not in ("easy", "medium", "hard"):
            return (
                jsonify({"error": "default_quiz_difficulty must be easy, medium, or hard."}),
                400,
            )
        current_user.default_quiz_difficulty = diff

    if "external_ai_consent" in payload:
        if not isinstance(payload["external_ai_consent"], bool):
            return jsonify({"error": "external_ai_consent must be a boolean."}), 400
        current_user.external_ai_consent = payload["external_ai_consent"]

    try:
        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Preferences saved.",
                    "preferences": _serialize_user(current_user)["preferences"],
                    "user": _serialize_user(current_user),
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving preferences."}), 500


@auth_bp.route("/google/challenge", methods=["GET"])
@limiter.limit("20 per minute")
def google_challenge():
    """Issue a session-bound single-use nonce for Google Identity Services."""
    payload, session_data = create_google_challenge_payload()
    if session_data is not None:
        existing = session.get("google_auth_challenges")
        challenges = [c for c in existing if isinstance(c, dict)] if isinstance(existing, list) else []
        challenges.append(session_data)
        session["google_auth_challenges"] = challenges[-3:]
        session["google_auth_challenge"] = session_data
    else:
        session.pop("google_auth_challenges", None)
        session.pop("google_auth_challenge", None)
    return jsonify(payload), 200


@auth_bp.route("/google/callback", methods=["POST"])
@limiter.limit("10 per minute")
def google_callback():
    """Verify Google ID token, enforce single-use nonce, and authenticate or request linking."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    credential = payload.get("credential")
    challenges = session.pop("google_auth_challenges", None)
    legacy_challenge = session.pop("google_auth_challenge", None)
    session_challenges = challenges if isinstance(challenges, list) and challenges else legacy_challenge

    try:
        result = authenticate_google_credential(
            raw_credential=credential,
            session_challenge=session_challenges,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during Google sign-in."}), 500

    remaining = result.get("remaining_challenges")
    if isinstance(remaining, list) and remaining:
        session["google_auth_challenges"] = remaining
        session["google_auth_challenge"] = remaining[-1]

    if result["status"] == "link_required":
        session["google_pending_link"] = result["pending_link"]
        return (
            jsonify(
                {
                    "error": "An account with this email already exists. Sign in with your password and confirm linking.",
                    "code": "google_account_link_required",
                    "masked_email": result["masked_email"],
                }
            ),
            409,
        )

    user = result["user"]
    _establish_user_session(user, auth_method="google", remember=False)
    return (
        jsonify(
            {
                "message": "Signed in with Google successfully.",
                "user": _serialize_user(user),
                "is_new": bool(result.get("is_new")),
            }
        ),
        200,
    )


@auth_bp.route("/google/link", methods=["POST"])
@login_required
@limiter.limit("10 per minute")
def google_link():
    """Explicitly link a pending verified Google identity to the signed-in user."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    password = str(payload.get("password") or "")
    explicit_consent = payload.get("consent") is True
    pending_link = session.get("google_pending_link")

    try:
        complete_google_account_link(
            user=current_user,
            pending_link=pending_link,
            password=password,
            explicit_consent=explicit_consent,
        )
        session.pop("google_pending_link", None)
        return (
            jsonify(
                {
                    "message": "Google account linked successfully.",
                    "user": _serialize_user(current_user),
                }
            ),
            200,
        )
    except AuthSecurityError as exc:
        if exc.code in {"google_link_expired", "google_already_linked"}:
            session.pop("google_pending_link", None)
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while linking Google account."}), 500


@auth_bp.route("/profile", methods=["GET"])
@login_required
def get_profile():
    """Return the authenticated user's profile and security summary."""
    return jsonify({"user": _serialize_user(current_user)}), 200


@auth_bp.route("/profile", methods=["PATCH"])
@login_required
@limiter.limit("20 per minute")
def update_profile():
    """Update the authenticated user's display name."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    try:
        cleaned_name = validate_profile_name(payload.get("name"))
        current_user.name = cleaned_name
        db.session.commit()
        return jsonify({"message": "Profile updated.", "user": _serialize_user(current_user)}), 200
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while updating profile."}), 500


@auth_bp.route("/avatar", methods=["POST"])
@login_required
@limiter.limit("10 per minute")
def upload_avatar():
    """Validate, crop, strip metadata, and store a user's profile photo."""
    file_storage = request.files.get("avatar")
    if file_storage is None:
        return jsonify({"error": "No image file provided."}), 400

    def _opt_float(key: str) -> float | None:
        val = request.form.get(key)
        if val is None or val == "":
            return None
        try:
            return float(val)
        except ValueError:
            return None

    raw_bytes = file_storage.read()
    actual_user = current_user._get_current_object()
    try:
        new_filename = process_and_save_avatar(
            raw_bytes,
            crop_x=_opt_float("crop_x"),
            crop_y=_opt_float("crop_y"),
            crop_size=_opt_float("crop_size"),
            user_id=actual_user.id,
        )
    except AvatarValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except StorageUnavailableError as exc:
        return jsonify({"error": exc.message, "code": exc.code}), exc.status_code

    old_filename = None
    try:
        locked_user = (
            db.session.query(User)
            .populate_existing()
            .filter(User.id == actual_user.id)
            .with_for_update()
            .one()
        )
        old_filename = locked_user.avatar_filename
        locked_user.avatar_filename = new_filename
        locked_user.avatar_updated_at = utcnow()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        delete_avatar_file(new_filename, user_id=actual_user.id)
        return jsonify({"error": "Database error occurred while saving profile photo."}), 500

    if old_filename and old_filename != new_filename:
        delete_avatar_file(old_filename, user_id=actual_user.id)

    return jsonify({"message": "Profile photo updated.", "user": _serialize_user(locked_user)}), 200


@auth_bp.route("/avatar", methods=["DELETE"])
@login_required
@limiter.limit("10 per minute")
def remove_avatar():
    """Remove the authenticated user's profile photo."""
    actual_user = current_user._get_current_object()
    old_filename = None
    try:
        locked_user = (
            db.session.query(User)
            .populate_existing()
            .filter(User.id == actual_user.id)
            .with_for_update()
            .one()
        )
        old_filename = locked_user.avatar_filename
        locked_user.avatar_filename = None
        locked_user.avatar_updated_at = None
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while removing profile photo."}), 500

    if old_filename:
        delete_avatar_file(old_filename, user_id=actual_user.id)

    return jsonify({"message": "Profile photo removed.", "user": _serialize_user(locked_user)}), 200


@auth_bp.route("/avatar/<int:user_id>", methods=["GET"])
@login_required
def get_avatar(user_id: int):
    """Serve the authenticated user's own avatar image with strict ownership enforcement."""
    if user_id != current_user.id:
        return jsonify({"error": "Avatar not found."}), 404
    data = get_avatar_bytes(current_user.id, current_user.avatar_filename or "")
    if not data:
        return jsonify({"error": "Avatar not found."}), 404
    from io import BytesIO
    resp = send_file(BytesIO(data), mimetype="image/webp")
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@auth_bp.route("/verify-existing-email/send", methods=["POST"])
@login_required
@limiter.limit("10 per minute")
def send_existing_email_otp():
    """Send a 6-digit verification OTP to the authenticated user's registered email."""
    try:
        result = send_existing_email_verification_otp(
            user=current_user,
            client_ip=_client_ip(),
        )
        return jsonify({"message": "Verification code sent.", **result}), 202
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while sending code."}), 500


@auth_bp.route("/verify-existing-email/confirm", methods=["POST"])
@login_required
@limiter.limit("10 per minute")
def confirm_existing_email_otp():
    """Verify the 6-digit OTP for an existing unverified account."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    raw_otp = payload.get("otp")
    if not isinstance(raw_otp, str) or not raw_otp.strip():
        return jsonify({"error": "Verification code is required."}), 400

    try:
        user = confirm_existing_email_verification_otp(user=current_user, otp_code=raw_otp)
        return jsonify({"message": "Email verified successfully.", "user": _serialize_user(user)}), 200
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during verification."}), 500


@auth_bp.route("/set-password/send-otp", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def set_password_send_otp():
    """Send a fresh verification OTP before allowing a Google-only user to set a password."""
    try:
        result = send_set_password_otp(
            user=current_user._get_current_object(),
            client_ip=request.remote_addr,
        )
        return jsonify(result), 202
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while sending verification code."}), 500


@auth_bp.route("/change-password", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def change_password():
    """Change or set the authenticated user's local password and revoke prior sessions."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    try:
        actual_user = current_user._get_current_object()
        current_sid = session.get("auth_sid")
        google_credential = str(payload.get("google_credential") or "")
        google_nonce = session.pop("google_auth_nonce", None) if google_credential else ""
        user = change_or_set_user_password(
            user=actual_user,
            current_password=str(payload.get("current_password") or ""),
            new_password=str(payload.get("new_password") or ""),
            confirm_password=str(payload.get("confirm_password") or ""),
            otp_code=str(payload.get("otp") or ""),
            google_credential=google_credential,
            google_nonce=str(google_nonce or payload.get("google_nonce") or ""),
            min_length=MIN_PASSWORD_LENGTH,
        )
        # Revoke all other sessions and rotate current session credential while preserving it
        revoke_other_user_sessions(user.id, current_sid, reason="password_changed")
        new_secret = rotate_current_session_credential(user.id, current_sid)
        if new_secret and current_sid:
            remember = bool(session.permanent)
            g.current_auth_session_id = current_sid
            g.current_auth_session_secret = new_secret
            login_user(user, remember=remember)
            session["auth_sid"] = current_sid
            session["auth_secret"] = new_secret
        else:
            _establish_user_session(user, auth_method="password", remember=bool(session.permanent))
        return jsonify({"message": "Password updated successfully.", "user": _serialize_user(user)}), 200
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while updating password."}), 500


@auth_bp.route("/google/disconnect", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def google_disconnect():
    """Explicitly disconnect Google after verifying password and preserving login access."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    try:
        disconnect_google_identity(
            user=current_user,
            current_password=str(payload.get("password") or ""),
            explicit_consent=payload.get("consent") is True,
        )
        return jsonify({"message": "Google account disconnected.", "user": _serialize_user(current_user)}), 200
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while disconnecting Google."}), 500


@auth_bp.route("/sessions", methods=["GET"])
@login_required
@limiter.limit("30 per minute")
def list_sessions():
    """List active sessions for the authenticated user with current session first."""
    current_sid = getattr(g, "current_auth_session_id", None) or session.get("auth_sid")
    sessions = list_user_sessions(current_user.id, current_public_id=current_sid)
    return jsonify({"sessions": sessions}), 200


@auth_bp.route("/sessions/<session_id>/revoke", methods=["POST"])
@login_required
@limiter.limit("20 per minute")
def revoke_session(session_id: str):
    """Sign out another active session belonging to the authenticated user."""
    current_sid = getattr(g, "current_auth_session_id", None) or session.get("auth_sid")
    try:
        status, _ = revoke_user_session(
            current_user.id,
            session_id,
            current_public_id=current_sid,
            reason="user_revoked",
            allow_current=False,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while signing out session."}), 500

    if status == "cannot_revoke_current":
        return (
            jsonify(
                {
                    "error": "Use Sign out to end your current session.",
                    "code": "cannot_revoke_current",
                }
            ),
            400,
        )
    if status == "not_found":
        return jsonify({"error": "Session not found.", "code": "session_not_found"}), 404

    return jsonify({"message": "Session signed out.", "revoked_session_id": session_id}), 200


@auth_bp.route("/sessions/revoke-others", methods=["POST"])
@login_required
@limiter.limit("10 per minute")
def revoke_other_sessions():
    """Sign out all other active sessions for the authenticated user."""
    current_sid = getattr(g, "current_auth_session_id", None) or session.get("auth_sid")
    try:
        revoked_count = revoke_other_user_sessions(
            current_user.id,
            current_sid,
            reason="revoke_others",
        )
        return (
            jsonify(
                {
                    "message": "Signed out all other sessions.",
                    "revoked_count": revoked_count,
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while signing out other sessions."}), 500


@auth_bp.route("/account/export-otp", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def request_export_otp():
    """Send a purpose-scoped OTP for Google-only users before exporting account data."""
    try:
        result = send_data_export_otp(
            user=current_user._get_current_object(),
            client_ip=request.remote_addr,
        )
        return jsonify(result), 202
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while sending verification code."}), 500


@auth_bp.route("/account/export", methods=["POST"])
@login_required
@limiter.limit("3 per 10 minutes")
def export_account_data():
    """Generate and download a private ZIP archive of the authenticated user's data."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    actual_user = current_user._get_current_object()
    google_credential = str(payload.get("google_credential") or "")
    google_nonce = session.pop("google_auth_nonce", None) if google_credential else ""

    try:
        verify_fresh_identity(
            user=actual_user,
            purpose=PURPOSE_DATA_EXPORT_OTP,
            password=str(payload.get("password") or ""),
            otp_code=str(payload.get("otp") or ""),
            google_credential=google_credential,
            google_nonce=str(google_nonce or payload.get("google_nonce") or ""),
        )
        tmp_path, download_name = build_user_data_export_zip(actual_user)
        try:
            zip_bytes = tmp_path.read_bytes()
        finally:
            tmp_path.unlink(missing_ok=True)
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while preparing data export."}), 500

    response = make_response(
        send_file(
            io.BytesIO(zip_bytes),
            mimetype="application/zip",
            as_attachment=True,
            download_name=download_name,
        )
    )
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@auth_bp.route("/account/deletion-summary", methods=["GET"])
@login_required
@limiter.limit("20 per minute")
def account_deletion_summary():
    """Return user-owned data counts prior to permanent account deletion."""
    summary = get_account_deletion_summary(current_user._get_current_object())
    return jsonify(summary), 200


@auth_bp.route("/account/delete-otp", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def request_delete_otp():
    """Send a purpose-scoped OTP for Google-only users before permanent account deletion."""
    try:
        result = send_account_delete_otp(
            user=current_user._get_current_object(),
            client_ip=request.remote_addr,
        )
        return jsonify(result), 202
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while sending verification code."}), 500


@auth_bp.route("/account/delete", methods=["POST"])
@login_required
@limiter.limit("3 per 10 minutes")
def delete_account():
    """Permanently delete the authenticated user's account, records, and owned files."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    actual_user = current_user._get_current_object()
    google_credential = str(payload.get("google_credential") or "")
    google_nonce = session.pop("google_auth_nonce", None) if google_credential else ""

    try:
        result = delete_user_account_permanently(
            user_id=actual_user.id,
            acknowledge=payload.get("acknowledge") is True,
            confirmation=str(payload.get("confirmation") or ""),
            password=str(payload.get("password") or ""),
            otp_code=str(payload.get("otp") or ""),
            google_credential=google_credential,
            google_nonce=str(google_nonce or payload.get("google_nonce") or ""),
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting account."}), 500

    logout_user()
    session.clear()

    resp = make_response(
        jsonify(
            {
                "message": "Your AI Study Pal account has been deleted. You've been signed out on all devices.",
                **result,
            }
        ),
        200,
    )
    resp.delete_cookie(
        current_app.config.get("SESSION_COOKIE_NAME", "session"),
        path="/",
    )
    resp.delete_cookie(
        current_app.config.get("REMEMBER_COOKIE_NAME", "remember_token"),
        path="/",
    )
    resp.headers["Cache-Control"] = "no-store, private"
    return resp
