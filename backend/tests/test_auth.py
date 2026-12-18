"""Tests for user authentication endpoints, session security, CSRF, and rate limiting."""

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.user import User


class AuthSecurityTestConfig(Config):
    """Isolated test configuration with CSRF and rate limiting enabled."""

    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = "memory://"


@pytest.fixture()
def client():
    """Create a Flask test client with a seeded user in an isolated database."""
    app = create_app(AuthSecurityTestConfig)
    with app.app_context():
        db.create_all()
        user = User(
            name="Ansh Kumar",
            email="ansh@example.com",
            password="SecurePassword123",
        )
        db.session.add(user)
        db.session.commit()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def _get_csrf_headers(client) -> dict[str, str]:
    """Fetch a CSRF token from /api/auth/csrf-token and return request headers."""
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    token = res.get_json()["csrf_token"]
    return {"X-CSRFToken": token}


def test_login_success_and_session_persistence(client):
    """POST /api/auth/login should set secure session cookie and persist across requests."""
    headers = _get_csrf_headers(client)
    login_res = client.post(
        "/api/auth/login",
        json={"email": "  ANSH@Example.COM ", "password": "SecurePassword123"},
        headers=headers,
    )

    assert login_res.status_code == 200
    login_data = login_res.get_json()
    assert login_data["message"] == "Logged in successfully."
    assert login_data["user"]["email"] == "ansh@example.com"
    assert "password" not in login_data["user"]
    assert "password_hash" not in login_data["user"]

    set_cookies = login_res.headers.getlist("Set-Cookie")
    assert any("HttpOnly" in cookie and "SameSite=Lax" in cookie for cookie in set_cookies)

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    me_data = me_res.get_json()
    assert me_data["user"]["email"] == "ansh@example.com"
    assert me_data["user"]["name"] == "Ansh Kumar"


def test_login_invalid_credentials_returns_401(client):
    """POST /api/auth/login should return 401 for wrong password or unknown email."""
    headers = _get_csrf_headers(client)

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "ansh@example.com", "password": "WrongPassword!"},
        headers=headers,
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.get_json() == {"error": "Invalid email or password."}

    unknown_user = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "SecurePassword123"},
        headers=headers,
    )
    assert unknown_user.status_code == 401
    assert unknown_user.get_json() == {"error": "Invalid email or password."}


def test_logout_clears_session(client):
    """POST /api/auth/logout should clear the session so subsequent /me returns 401."""
    headers = _get_csrf_headers(client)
    login_res = client.post(
        "/api/auth/login",
        json={"email": "ansh@example.com", "password": "SecurePassword123"},
        headers=headers,
    )
    assert login_res.status_code == 200

    logout_headers = _get_csrf_headers(client)
    logout_res = client.post("/api/auth/logout", headers=logout_headers)
    assert logout_res.status_code == 200
    assert logout_res.get_json() == {"message": "Logged out successfully."}

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 401
    assert me_res.get_json() == {"error": "Authentication required."}


def test_unauthorized_access_returns_401(client):
    """Protected auth endpoints should return 401 when not authenticated."""
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 401
    assert me_res.get_json() == {"error": "Authentication required."}

    headers = _get_csrf_headers(client)
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 401
    assert logout_res.get_json() == {"error": "Authentication required."}


def test_csrf_protection_blocks_missing_token(client):
    """State-changing requests without a valid CSRF token should be rejected with 400."""
    res = client.post(
        "/api/auth/login",
        json={"email": "ansh@example.com", "password": "SecurePassword123"},
    )
    assert res.status_code == 400
    assert res.get_json() == {"error": "CSRF token missing or invalid."}


def test_login_rate_limiting_returns_429(client):
    """Exceeding 5 login attempts per minute should return 429 Too Many Requests."""
    headers = _get_csrf_headers(client)
    for _ in range(5):
        res = client.post(
            "/api/auth/login",
            json={"email": "ansh@example.com", "password": "WrongPassword!"},
            headers=headers,
        )
        assert res.status_code == 401

    limited_res = client.post(
        "/api/auth/login",
        json={"email": "ansh@example.com", "password": "WrongPassword!"},
        headers=headers,
    )
    assert limited_res.status_code == 429
    assert limited_res.get_json() == {
        "error": "Too many requests. Please try again later."
    }


def test_preferences_persistence(client):
    """GET/PATCH /api/auth/preferences should persist study preferences and consent."""
    assert client.get("/api/auth/preferences").status_code == 401

    headers = _get_csrf_headers(client)
    client.post(
        "/api/auth/login",
        json={"email": "ansh@example.com", "password": "SecurePassword123"},
        headers=headers,
    )

    patch_res = client.patch(
        "/api/auth/preferences",
        json={
            "default_daily_hours": 4.5,
            "default_quiz_difficulty": "hard",
            "external_ai_consent": True,
        },
        headers=_get_csrf_headers(client),
    )
    assert patch_res.status_code == 200
    prefs = patch_res.get_json()["preferences"]
    assert prefs["default_daily_hours"] == 4.5
    assert prefs["default_quiz_difficulty"] == "hard"
    assert prefs["external_ai_consent"] is True

    get_res = client.get("/api/auth/preferences")
    assert get_res.status_code == 200
    assert get_res.get_json()["preferences"] == prefs
