"""Authentication Blueprint for user registration."""

import re
from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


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
                    "user": {
                        "id": user.id,
                        "name": user.name,
                        "email": user.email,
                        "created_at": user.created_at.isoformat(),
                    },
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
