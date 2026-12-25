"""Authentication Blueprint for registration, login, logout, and session status."""

import re
from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.models.user import User
from app.services.auth_security_service import (
    AuthSecurityError,
    complete_password_reset,
    request_password_reset,
    resend_signup_otp,
    start_signup_verification,
    validate_reset_token,
    verify_signup_otp,
)
from app.services.google_auth_service import (
    authenticate_google_credential,
    complete_google_account_link,
    create_google_challenge_payload,
)

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def _serialize_user(user: User) -> dict[str, object]:
    """Return safe public user fields and study preferences without sensitive attributes."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "email_verified": bool(user.email_verified),
        "has_password": bool(user.password_hash),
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
        normalized_email = User.normalize_email(raw_email)
        if len(normalized_email) > 255 or not EMAIL_REGEX.match(normalized_email):
            errors["email"] = "Email format is invalid."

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

    normalized_email = User.normalize_email(raw_email)
    if len(normalized_email) > 255 or not EMAIL_REGEX.match(normalized_email):
        return jsonify({"error": "Email format is invalid."}), 400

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

    normalized_email = User.normalize_email(raw_email)
    if len(normalized_email) > 255 or not EMAIL_REGEX.match(normalized_email):
        return jsonify({"error": "Email format is invalid."}), 400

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

    normalized_email = User.normalize_email(raw_email)
    if len(normalized_email) > 255 or not EMAIL_REGEX.match(normalized_email):
        return jsonify({"error": "Email format is invalid."}), 400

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
    login_user(user, remember=remember)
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
    """Clear the authenticated user session."""
    logout_user()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def get_current_user():
    """Return the currently authenticated user's profile details."""
    return jsonify({"user": _serialize_user(current_user)}), 200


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
        session["google_auth_challenge"] = session_data
    else:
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
    session_challenge = session.pop("google_auth_challenge", None)

    try:
        result = authenticate_google_credential(
            raw_credential=credential,
            session_challenge=session_challenge,
        )
    except AuthSecurityError as exc:
        return jsonify({"error": exc.message, "code": exc.code, **exc.extra}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during Google sign-in."}), 500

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
    login_user(user)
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
