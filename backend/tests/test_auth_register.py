"""Tests for POST /api/auth/register using an isolated in-memory database."""

from unittest.mock import patch
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.user import User


class IsolatedAuthTestConfig(Config):
    """Test configuration using an isolated in-memory SQLite database."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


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


def test_register_success(client):
    """POST /api/auth/register should create user, normalize email, and hash password."""
    response = client.post(
        "/api/auth/register",
        json={
            "name": "  Ansh Kumar  ",
            "email": "  Ansh.Kumar@Example.COM ",
            "password": "SecurePassword123",
        },
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data is not None
    assert data["message"] == "User registered successfully."
    assert data["user"]["name"] == "Ansh Kumar"
    assert data["user"]["email"] == "ansh.kumar@example.com"
    assert "id" in data["user"]
    assert "created_at" in data["user"]
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]

    saved = User.query.filter_by(email="ansh.kumar@example.com").first()
    assert saved is not None
    assert saved.password_hash != "SecurePassword123"
    assert saved.check_password("SecurePassword123") is True


def test_register_duplicate_email_returns_409(client):
    """POST /api/auth/register should return 409 for duplicate normalized emails."""
    first = client.post(
        "/api/auth/register",
        json={
            "name": "User One",
            "email": "student@example.com",
            "password": "Password123",
        },
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/auth/register",
        json={
            "name": "User Two",
            "email": "  STUDENT@Example.com  ",
            "password": "AnotherPassword123",
        },
    )
    assert duplicate.status_code == 409
    data = duplicate.get_json()
    assert data == {"error": "Email is already registered."}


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
    assert data is not None
    assert data["error"] == "Invalid input."
    assert "name" in data["details"]
    assert "email" in data["details"]
    assert "password" in data["details"]


def test_register_database_error_rolls_back_and_returns_500(client):
    """POST /api/auth/register should roll back and return 500 on database error."""
    with patch("app.routes.auth.db.session.commit", side_effect=SQLAlchemyError("db error")), patch(
        "app.routes.auth.db.session.rollback"
    ) as mock_rollback:
        response = client.post(
            "/api/auth/register",
            json={
                "name": "Test User",
                "email": "test@example.com",
                "password": "Password123",
            },
        )

    mock_rollback.assert_called_once()
    assert response.status_code == 500
    assert response.get_json() == {"error": "Database error occurred during registration."}
