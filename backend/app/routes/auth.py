"""Authentication Blueprint for registration, login, logout, and session status."""

import re
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db, limiter
from app.models.user import User

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def _serialize_user(user: User) -> dict[str, object]:
    """Return safe public user fields and study preferences without sensitive attributes."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "created_at": user.created_at.isoformat(),
        "preferences": {
            "default_daily_hours": user.default_daily_hours,
            "default_quiz_difficulty": user.default_quiz_difficulty,
            "external_ai_consent": user.external_ai_consent,
        },
    }


@auth_bp.route("/csrf-token", methods=["GET"])
def get_csrf_token():
    """Return a CSRF token for state-changing API requests."""
    return jsonify({"csrf_token": generate_csrf()}), 200


@auth_bp.route("/register", methods=["POST"])
def register():
    """Register a new user account."""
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
        existing_user = User.query.filter_by(email=normalized_email).first()
        if existing_user is not None:
            return jsonify({"error": "Email is already registered."}), 409

        user = User(
            name=raw_name.strip(),
            email=normalized_email,
            password=raw_password,
        )
        db.session.add(user)
        db.session.commit()

        return (
            jsonify(
                {
                    "message": "User registered successfully.",
                    "user": _serialize_user(user),
                }
            ),
            201,
        )
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Email is already registered."}), 409
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred during registration."}), 500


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

    login_user(user)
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
