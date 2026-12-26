"""Tests for Phase 8H.5 active session tracking, revocation, and isolation."""

from datetime import datetime, timedelta, timezone
import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import AuthSession
from app.models.user import User
from app.services.session_service import (
    create_auth_session,
    parse_user_agent_summary,
    validate_active_session,
)


@pytest.fixture()
def app(tmp_path):
    class SessionTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-session-secret-key-at-least-32-chars"
        AUTH_OTP_HMAC_SECRET = "test-session-hmac-secret-at-least-32-chars"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False
        MAIL_TRANSPORT = "memory"
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        AVATAR_UPLOAD_FOLDER = str(tmp_path / "avatars")

    application = create_app(SessionTestConfig)
    with application.app_context():
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


def _csrf_headers(client):
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    token = res.get_json()["csrf_token"]
    return {"X-CSRFToken": token}


def _create_verified_user(email: str, password: str = "StrongPass123!"):
    user = User(
        name="Session Tester",
        email=email,
        email_verified=True,
        verification_required=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def test_user_agent_summary_coarse_parsing():
    win_chrome = parse_user_agent_summary(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
    )
    assert win_chrome == {
        "browser_name": "Chrome",
        "os_name": "Windows",
        "device_category": "desktop",
    }

    android_mobile = parse_user_agent_summary(
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"
    )
    assert android_mobile == {
        "browser_name": "Chrome",
        "os_name": "Android",
        "device_category": "mobile",
    }

    ipad_safari = parse_user_agent_summary(
        "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 Version/17.4 Mobile/15E148 Safari/604.1"
    )
    assert ipad_safari == {
        "browser_name": "Safari",
        "os_name": "iOS",
        "device_category": "tablet",
    }


def test_multi_browser_sessions_listing_and_individual_revocation(app):
    with app.app_context():
        user = _create_verified_user("multi@example.test")
        user_id = user.id

    browser_a = app.test_client()
    browser_b = app.test_client()

    res_a = browser_a.post(
        "/api/auth/login",
        json={"email": "multi@example.test", "password": "StrongPass123!"},
        headers={
            **_csrf_headers(browser_a),
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36",
        },
    )
    assert res_a.status_code == 200

    res_b = browser_b.post(
        "/api/auth/login",
        json={"email": "multi@example.test", "password": "StrongPass123!", "remember": True},
        headers={
            **_csrf_headers(browser_b),
            "User-Agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8) Chrome/131.0.0.0 Mobile Safari/537.36",
        },
    )
    assert res_b.status_code == 200

    list_res = browser_a.get("/api/auth/sessions")
    assert list_res.status_code == 200
    sessions = list_res.get_json()["sessions"]
    assert len(sessions) == 2
    # Current session is always first
    assert sessions[0]["is_current"] is True
    assert sessions[0]["os_name"] == "Windows"
    assert sessions[1]["is_current"] is False
    assert sessions[1]["os_name"] == "Android"
    assert sessions[1]["device_category"] == "mobile"
    assert sessions[1]["is_remembered"] is True
    # No sensitive fields exposed
    for item in sessions:
        assert "credential_digest" not in item
        assert "user_id" not in item
        assert str(item["id"]).startswith("sess_")

    current_sid = sessions[0]["id"]
    other_sid = sessions[1]["id"]

    # Cannot revoke current session via remote revoke endpoint
    self_revoke = browser_a.post(
        f"/api/auth/sessions/{current_sid}/revoke",
        headers=_csrf_headers(browser_a),
    )
    assert self_revoke.status_code == 400
    assert self_revoke.get_json()["code"] == "cannot_revoke_current"

    # Revoke Browser B from Browser A (remember-me must NOT bypass revocation)
    revoke_res = browser_a.post(
        f"/api/auth/sessions/{other_sid}/revoke",
        headers=_csrf_headers(browser_a),
    )
    assert revoke_res.status_code == 200

    # Idempotent second revoke call returns 200
    revoke_again = browser_a.post(
        f"/api/auth/sessions/{other_sid}/revoke",
        headers=_csrf_headers(browser_a),
    )
    assert revoke_again.status_code == 200

    # Browser B immediately loses access; Browser A remains signed in
    assert browser_b.get("/api/auth/me").status_code == 401
    assert browser_a.get("/api/auth/me").status_code == 200

    with app.app_context():
        revoked_row = AuthSession.query.filter_by(public_id=other_sid, user_id=user_id).first()
        assert revoked_row is not None
        assert revoked_row.revoked_at is not None
        assert revoked_row.revocation_reason == "user_revoked"


def test_revoke_other_sessions_and_cross_user_isolation(app):
    with app.app_context():
        _create_verified_user("owner@example.test")
        _create_verified_user("other@example.test")

    c1 = app.test_client()
    c2 = app.test_client()
    c3 = app.test_client()
    attacker = app.test_client()

    for client in (c1, c2, c3):
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "owner@example.test", "password": "StrongPass123!"},
                headers=_csrf_headers(client),
            ).status_code
            == 200
        )

    assert (
        attacker.post(
            "/api/auth/login",
            json={"email": "other@example.test", "password": "StrongPass123!"},
            headers=_csrf_headers(attacker),
        ).status_code
        == 200
    )

    owner_sessions = c1.get("/api/auth/sessions").get_json()["sessions"]
    assert len(owner_sessions) == 3
    target_sid = owner_sessions[1]["id"]

    # Cross-user revocation is rejected with 404
    cross_res = attacker.post(
        f"/api/auth/sessions/{target_sid}/revoke",
        headers=_csrf_headers(attacker),
    )
    assert cross_res.status_code == 404

    # Revoke all others from c1
    bulk_res = c1.post(
        "/api/auth/sessions/revoke-others",
        headers=_csrf_headers(c1),
    )
    assert bulk_res.status_code == 200
    assert bulk_res.get_json()["revoked_count"] == 2

    assert c1.get("/api/auth/me").status_code == 200
    assert c2.get("/api/auth/me").status_code == 401
    assert c3.get("/api/auth/me").status_code == 401


def test_legacy_unverifiable_and_tampered_session_cookies_rejected(app):
    with app.app_context():
        user = _create_verified_user("legacy@example.test")
        user_id = user.id
        sess_row, raw_secret = create_auth_session(user_id)
        sess_id = sess_row.public_id

    # Legacy cookie without auth_sid / auth_secret is rejected
    legacy_client = app.test_client()
    with legacy_client.session_transaction() as sess:
        sess["_user_id"] = f"{user_id}:1"
    assert legacy_client.get("/api/auth/me").status_code == 401

    # Tampered auth_secret is rejected
    tampered_client = app.test_client()
    with tampered_client.session_transaction() as sess:
        sess["_user_id"] = f"{user_id}:1"
        sess["auth_sid"] = sess_id
        sess["auth_secret"] = raw_secret + "tampered"
    assert tampered_client.get("/api/auth/me").status_code == 401


def test_logout_change_password_and_activity_throttling(app):
    with app.app_context():
        user = _create_verified_user("lifecycle@example.test")
        user_id = user.id

    c1 = app.test_client()
    c2 = app.test_client()

    c1.post(
        "/api/auth/login",
        json={"email": "lifecycle@example.test", "password": "StrongPass123!"},
        headers=_csrf_headers(c1),
    )
    old_c1_cookie = c1.get_cookie("session").value
    c2.post(
        "/api/auth/login",
        json={"email": "lifecycle@example.test", "password": "StrongPass123!"},
        headers=_csrf_headers(c2),
    )

    # Change password on c1 -> c1 stays valid with rotated credential, c2 is revoked
    cp_res = c1.post(
        "/api/auth/change-password",
        json={
            "current_password": "StrongPass123!",
            "new_password": "UpdatedPass456!",
            "confirm_password": "UpdatedPass456!",
        },
        headers=_csrf_headers(c1),
    )
    assert cp_res.status_code == 200
    assert c1.get("/api/auth/me").status_code == 200
    assert c2.get("/api/auth/me").status_code == 401

    # Replaying c1's pre-rotation session cookie must fail (401)
    stale_c1 = app.test_client()
    stale_c1.set_cookie("session", old_c1_cookie)
    assert stale_c1.get("/api/auth/me").status_code == 401

    # Activity throttling: validate_active_session only updates after >= 5 minutes
    with app.app_context():
        row = AuthSession.query.filter_by(user_id=user_id, revoked_at=None).first()
        assert row is not None
        initial_activity = row.last_activity_at
        # Rewind by 10 minutes
        row.last_activity_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.session.commit()

        # Retrieve raw secret via rotate or direct session check
    with c1.session_transaction() as sess:
        sid = sess["auth_sid"]
        secret = sess["auth_secret"]

    with app.app_context():
        validated = validate_active_session(user_id, sid, secret, touch=True)
        assert validated is not None
        assert validated.last_activity_at >= initial_activity

    # Logout revokes current session in DB
    logout_res = c1.post("/api/auth/logout", headers=_csrf_headers(c1))
    assert logout_res.status_code == 200
    assert c1.get("/api/auth/me").status_code == 401

    with app.app_context():
        logged_out_row = AuthSession.query.filter_by(public_id=sid).first()
        assert logged_out_row.revoked_at is not None
        assert logged_out_row.revocation_reason == "logout"


def test_remember_me_restoration_when_session_cookie_cleared_and_revocation_rejection(app):
    with app.app_context():
        user = _create_verified_user("remember@example.test")
        user_id = user.id

    remember_client = app.test_client()
    res = remember_client.post(
        "/api/auth/login",
        json={"email": "remember@example.test", "password": "StrongPass123!", "remember": True},
        headers=_csrf_headers(remember_client),
    )
    assert res.status_code == 200
    assert remember_client.get_cookie("remember_token") is not None

    # Simulate browser restart where ordinary session cookie is gone, leaving only remember_token
    remember_client.delete_cookie("session")
    assert remember_client.get_cookie("session") is None

    me_res = remember_client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["email"] == "remember@example.test"
    # Restored remember-me session must remain non-fresh
    with remember_client.session_transaction() as sess:
        assert sess.get("_fresh") is False

    with app.app_context():
        rows = AuthSession.query.filter_by(user_id=user_id, revoked_at=None).all()
        assert len(rows) == 1
        sid = rows[0].public_id

    # Revoke the remembered session from another browser -> remember_token must fail without recreating
    other_client = app.test_client()
    assert (
        other_client.post(
            "/api/auth/login",
            json={"email": "remember@example.test", "password": "StrongPass123!"},
            headers=_csrf_headers(other_client),
        ).status_code
        == 200
    )
    assert (
        other_client.post(
            f"/api/auth/sessions/{sid}/revoke",
            headers=_csrf_headers(other_client),
        ).status_code
        == 200
    )

    remember_client.delete_cookie("session")
    assert remember_client.get("/api/auth/me").status_code == 401
    with app.app_context():
        assert AuthSession.query.filter_by(user_id=user_id, revoked_at=None).count() == 1

    # Expired remembered session is rejected without recreating a new session
    with app.app_context():
        other_row = AuthSession.query.filter_by(user_id=user_id, revoked_at=None).first()
        other_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()
    assert other_client.get("/api/auth/me").status_code == 401
    with app.app_context():
        assert (
            AuthSession.query.filter(
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > datetime.now(timezone.utc),
            ).count()
            == 0
        )
        assert AuthSession.query.filter_by(user_id=user_id).count() == 2


def test_bounded_session_cleanup_preserves_active_sessions(app):
    from app.services.session_service import cleanup_stale_auth_sessions

    with app.app_context():
        user = _create_verified_user("cleanup@example.test")
        active_row, _ = create_auth_session(user.id)
        expired_row, _ = create_auth_session(user.id)
        revoked_row, _ = create_auth_session(user.id)
        expired_row.expires_at = datetime.now(timezone.utc) - timedelta(days=10)
        revoked_row.revoked_at = datetime.now(timezone.utc) - timedelta(days=35)
        db.session.commit()

        deleted_first = cleanup_stale_auth_sessions(batch_size=1)
        assert deleted_first == 1
        deleted_second = cleanup_stale_auth_sessions(batch_size=50)
        assert deleted_second == 1
        # Idempotent when nothing stale remains
        assert cleanup_stale_auth_sessions(batch_size=50) == 0
        # Active session is preserved
        assert AuthSession.query.filter_by(public_id=active_row.public_id).first() is not None
