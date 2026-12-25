"""Tests for POST /api/auth/register and OTP verification using an isolated database."""

import re
from unittest.mock import patch
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import EmailVerificationChallenge, PendingRegistration
from app.models.user import User
from app.services.email_service import get_memory_outbox


class IsolatedAuthTestConfig(Config):
    """Test configuration using an isolated in-memory SQLite database."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False


@pytest.fixture()
def client():
    """Create a Flask test client with a fresh isolated database per test."""
    app = create_app(IsolatedAuthTestConfig)
    with app.app_context():
        db.create_all()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def _extract_latest_otp(email: str) -> str:
    messages = get_memory_outbox().get_messages(email)
    assert messages, f"No emails found for {email}"
    match = re.search(r"\b(\d{6})\b", messages[-1].text_body)
    assert match, "6-digit OTP not found in email"
    return match.group(1)


def test_register_and_verify_otp_success(client):
    """POST /api/auth/register should create a pending registration, send OTP, and activate on verify."""
    response = client.post(
        "/api/auth/register",
        json={
            "name": "  Ansh Kumar  ",
            "email": "  Ansh.Kumar@Example.COM ",
            "password": "SecurePassword123",
        },
    )

    assert response.status_code == 202
    data = response.get_json()
    assert data is not None
    assert data["verification_required"] is True
    assert data["masked_email"] == "a****r@example.com"

    # User is NOT active before OTP verification
    assert User.query.filter_by(email="ansh.kumar@example.com").first() is None
    pending = PendingRegistration.query.filter_by(email="ansh.kumar@example.com").first()
    assert pending is not None

    otp = _extract_latest_otp("ansh.kumar@example.com")
    challenge = EmailVerificationChallenge.query.filter_by(email="ansh.kumar@example.com").first()
    assert challenge is not None
    # Raw OTP must never be stored in plaintext in the database
    assert challenge.otp_hmac != otp
    assert otp not in challenge.otp_hmac

    verify_res = client.post(
        "/api/auth/verify-email",
        json={"email": "ansh.kumar@example.com", "otp": otp},
    )
    assert verify_res.status_code == 200
    v_data = verify_res.get_json()
    assert v_data["user"]["name"] == "Ansh Kumar"
    assert v_data["user"]["email"] == "ansh.kumar@example.com"
    assert v_data["user"]["email_verified"] is True
    assert "password" not in v_data["user"]
    assert "password_hash" not in v_data["user"]

    saved = User.query.filter_by(email="ansh.kumar@example.com").first()
    assert saved is not None
    assert saved.email_verified is True
    assert saved.verification_required is True
    assert saved.check_password("SecurePassword123") is True
    assert PendingRegistration.query.filter_by(email="ansh.kumar@example.com").first() is None


def test_register_duplicate_email_prevents_enumeration_and_hijack(client):
    """Repeated registration for an existing verified account must not enumerate or alter password."""
    first = client.post(
        "/api/auth/register",
        json={
            "name": "User One",
            "email": "student@example.com",
            "password": "Password123",
        },
    )
    assert first.status_code == 202
    otp = _extract_latest_otp("student@example.com")
    assert client.post(
        "/api/auth/verify-email",
        json={"email": "student@example.com", "otp": otp},
    ).status_code == 200

    duplicate = client.post(
        "/api/auth/register",
        json={
            "name": "Attacker",
            "email": "  STUDENT@Example.com  ",
            "password": "AttackerPassword123",
        },
    )
    assert duplicate.status_code == 202
    assert duplicate.get_json()["verification_required"] is True

    # Existing user's password and name must remain intact
    saved = User.query.filter_by(email="student@example.com").first()
    assert saved.name == "User One"
    assert saved.check_password("Password123") is True
    assert saved.check_password("AttackerPassword123") is False


def test_register_invalid_json_returns_400(client):
    """POST /api/auth/register should return 400 when body is not valid JSON."""
    response = client.post("/api/auth/register", data="not-json", content_type="text/plain")
    assert response.status_code == 400
    assert response.get_json() == {"error": "Request body must be valid JSON."}


def test_register_invalid_fields_returns_400(client):
    """POST /api/auth/register should validate name, email format, and password length."""
    response = client.post(
        "/api/auth/register",
        json={
            "name": "   ",
            "email": "invalid-email",
            "password": "short",
        },
    )

    assert response.status_code == 400
    data = response.get_json()
    assert data["error"] == "Invalid input."
    assert set(data["details"].keys()) == {"name", "email", "password"}


def test_register_database_error_returns_500(client):
    """POST /api/auth/register should return 500 and rollback when database commit fails."""
    with patch("app.services.auth_security_service.db.session.commit", side_effect=SQLAlchemyError("db fail")):
        response = client.post(
            "/api/auth/register",
            json={
                "name": "Test Student",
                "email": "rollback@example.com",
                "password": "Password123",
            },
        )

    assert response.status_code == 500
    assert response.get_json() == {"error": "Database error occurred during registration."}
