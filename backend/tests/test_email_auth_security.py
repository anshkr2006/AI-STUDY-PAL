"""Comprehensive security and regression tests for Phase 8H email OTP and password reset."""

from datetime import datetime, timedelta, timezone
import logging
import re

import pytest
from flask import Flask

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import EmailVerificationChallenge, PasswordResetToken, PendingRegistration
from app.models.user import User
from app.services import auth_security_service
from app.services.email_service import EmailDeliveryError, get_memory_outbox, send_email


class SecurityAuthConfig(Config):
    """Isolated test configuration with CSRF enabled and in-memory email transport."""

    TESTING = True
    SECRET_KEY = "test-secret-key-at-least-32-chars-long"
    AUTH_OTP_HMAC_SECRET = "dedicated-test-hmac-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = False
    PUBLIC_APP_URL = "https://app.aistudypal.test"


@pytest.fixture()
def app_ctx():
    app = create_app(SecurityAuthConfig)
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_ctx):
    with app_ctx.app_context():
        with app_ctx.test_client() as test_client:
            yield test_client


def _csrf_headers(client) -> dict[str, str]:
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _latest_otp(email: str) -> str:
    msgs = get_memory_outbox().get_messages(email)
    assert msgs
    match = re.search(r"\b(\d{6})\b", msgs[-1].text_body)
    assert match
    return match.group(1)


def _latest_reset_token(email: str) -> str:
    msgs = get_memory_outbox().get_messages(email)
    assert msgs
    match = re.search(r"https://app\.aistudypal\.test/reset-password#token=([A-Za-z0-9_-]+)", msgs[-1].text_body)
    assert match
    return match.group(1)


def test_unverified_registration_cannot_access_protected_routes_until_verified(client):
    headers = _csrf_headers(client)
    reg = client.post(
        "/api/auth/register",
        json={"name": "Student", "email": "new@example.edu", "password": "Password123!"},
        headers=headers,
    )
    assert reg.status_code == 202

    # Unverified user cannot log in or access protected academic routes
    assert client.post(
        "/api/auth/login",
        json={"email": "new@example.edu", "password": "Password123!"},
        headers=headers,
    ).status_code == 401
    assert client.get("/api/subjects").status_code == 401

    otp = _latest_otp("new@example.edu")
    assert client.post(
        "/api/auth/verify-email",
        json={"email": "new@example.edu", "otp": otp},
        headers=headers,
    ).status_code == 200

    assert client.post(
        "/api/auth/login",
        json={"email": "new@example.edu", "password": "Password123!"},
        headers=headers,
    ).status_code == 200
    assert client.get("/api/subjects").status_code == 200


def test_incorrect_otp_and_excessive_attempts_lockout(client):
    headers = _csrf_headers(client)
    client.post(
        "/api/auth/register",
        json={"name": "Student", "email": "attempts@example.edu", "password": "Password123!"},
        headers=headers,
    )
    real_otp = _latest_otp("attempts@example.edu")
    wrong_otp = "000000" if real_otp != "000000" else "111111"

    for idx in range(4):
        res = client.post(
            "/api/auth/verify-email",
            json={"email": "attempts@example.edu", "otp": wrong_otp},
            headers=headers,
        )
        assert res.status_code == 400
        assert res.get_json()["attempts_remaining"] == 4 - idx

    # 5th incorrect attempt locks the challenge
    fifth = client.post(
        "/api/auth/verify-email",
        json={"email": "attempts@example.edu", "otp": wrong_otp},
        headers=headers,
    )
    assert fifth.status_code == 429
    assert fifth.get_json()["attempts_remaining"] == 0

    # Even the real OTP is now rejected
    blocked = client.post(
        "/api/auth/verify-email",
        json={"email": "attempts@example.edu", "otp": real_otp},
        headers=headers,
    )
    assert blocked.status_code == 429


def test_expired_otp_and_otp_reuse_rejected(client, monkeypatch):
    base_time = datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(auth_security_service, "utcnow", lambda: base_time)

    headers = _csrf_headers(client)
    client.post(
        "/api/auth/register",
        json={"name": "Timed", "email": "timed@example.edu", "password": "Password123!"},
        headers=headers,
    )
    otp = _latest_otp("timed@example.edu")

    # Advance clock past 10-minute OTP validity
    monkeypatch.setattr(
        auth_security_service,
        "utcnow",
        lambda: base_time + timedelta(minutes=11),
    )
    expired = client.post(
        "/api/auth/verify-email",
        json={"email": "timed@example.edu", "otp": otp},
        headers=headers,
    )
    assert expired.status_code == 400
    assert "expired" in expired.get_json()["error"].lower()

    # Reset clock to valid window, verify once, then verify reuse is rejected
    monkeypatch.setattr(
        auth_security_service,
        "utcnow",
        lambda: base_time + timedelta(minutes=2),
    )
    ok = client.post(
        "/api/auth/verify-email",
        json={"email": "timed@example.edu", "otp": otp},
        headers=headers,
    )
    assert ok.status_code == 200

    reuse = client.post(
        "/api/auth/verify-email",
        json={"email": "timed@example.edu", "otp": otp},
        headers=headers,
    )
    assert reuse.status_code == 400


def test_resend_invalidates_previous_otp_and_enforces_cooldown_and_hourly_limit(client, monkeypatch):
    clock = [datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)]
    monkeypatch.setattr(auth_security_service, "utcnow", lambda: clock[0])

    headers = _csrf_headers(client)
    client.post(
        "/api/auth/register",
        json={"name": "Resend", "email": "resend@example.edu", "password": "Password123!"},
        headers=headers,
    )
    first_otp = _latest_otp("resend@example.edu")

    # Immediate resend hits 60s cooldown
    too_soon = client.post(
        "/api/auth/resend-otp",
        json={"email": "resend@example.edu"},
        headers=headers,
    )
    assert too_soon.status_code == 429
    assert too_soon.get_json()["retry_after"] > 0

    # Advance 65s -> resend succeeds and invalidates first_otp
    clock[0] = clock[0] + timedelta(seconds=65)
    resend_ok = client.post(
        "/api/auth/resend-otp",
        json={"email": "resend@example.edu"},
        headers=headers,
    )
    assert resend_ok.status_code == 202
    second_otp = _latest_otp("resend@example.edu")

    if first_otp != second_otp:
        old_res = client.post(
            "/api/auth/verify-email",
            json={"email": "resend@example.edu", "otp": first_otp},
            headers=headers,
        )
        assert old_res.status_code == 400

    # Exhaust remaining 3 of 5 hourly sends (initial + 4 resends = 5 total)
    for _ in range(3):
        clock[0] = clock[0] + timedelta(seconds=65)
        r = client.post(
            "/api/auth/resend-otp",
            json={"email": "resend@example.edu"},
            headers=headers,
        )
        assert r.status_code == 202

    # 6th send within 1 hour is rejected even after cooldown
    clock[0] = clock[0] + timedelta(seconds=65)
    hourly_blocked = client.post(
        "/api/auth/resend-otp",
        json={"email": "resend@example.edu"},
        headers=headers,
    )
    assert hourly_blocked.status_code == 429


def test_pending_registration_cannot_be_hijacked_by_second_register_call(client):
    headers = _csrf_headers(client)
    client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.edu", "password": "AlicePassword123"},
        headers=headers,
    )
    otp = _latest_otp("alice@example.edu")

    # Attacker tries registering same email with different password while pending
    client.post(
        "/api/auth/register",
        json={"name": "Mallory", "email": "alice@example.edu", "password": "MalloryPassword123"},
        headers=headers,
    )

    assert client.post(
        "/api/auth/verify-email",
        json={"email": "alice@example.edu", "otp": otp},
        headers=headers,
    ).status_code == 200

    user = User.query.filter_by(email="alice@example.edu").first()
    assert user.name == "Alice"
    assert user.check_password("AlicePassword123") is True
    assert user.check_password("MalloryPassword123") is False


def test_existing_historical_user_compatibility_without_lockout(client):
    """Historical users with verification_required=False and email_verified=False can still sign in."""
    legacy = User(
        name="Legacy User",
        email="legacy@example.edu",
        password="LegacyPassword123",
        email_verified=False,
        verification_required=False,
    )
    db.session.add(legacy)
    db.session.commit()

    headers = _csrf_headers(client)
    res = client.post(
        "/api/auth/login",
        json={"email": "legacy@example.edu", "password": "LegacyPassword123"},
        headers=headers,
    )
    assert res.status_code == 200


def test_password_reset_full_lifecycle_and_multi_browser_session_invalidation(app_ctx, monkeypatch):
    with app_ctx.app_context():
        user = User(
            name="Reset User",
            email="reset@example.edu",
            password="OldPassword123!",
            email_verified=True,
            verification_required=True,
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.id

    browser_a = app_ctx.test_client()
    browser_b = app_ctx.test_client()

    # Both browsers log in (Browser B with remember=True)
    assert browser_a.post(
        "/api/auth/login",
        json={"email": "reset@example.edu", "password": "OldPassword123!"},
        headers=_csrf_headers(browser_a),
    ).status_code == 200
    assert browser_b.post(
        "/api/auth/login",
        json={"email": "reset@example.edu", "password": "OldPassword123!", "remember": True},
        headers=_csrf_headers(browser_b),
    ).status_code == 200
    headers_a = _csrf_headers(browser_a)
    assert browser_a.get("/api/auth/me").status_code == 200
    assert browser_b.get("/api/auth/me").status_code == 200

    # Forgot password returns identical message for existing and unknown emails
    known_res = browser_a.post(
        "/api/auth/forgot-password",
        json={"email": "reset@example.edu"},
        headers=headers_a,
    )
    unknown_res = browser_a.post(
        "/api/auth/forgot-password",
        json={"email": "doesnotexist@example.edu"},
        headers=headers_a,
    )
    assert known_res.status_code == 200
    assert unknown_res.status_code == 200
    assert known_res.get_json() == unknown_res.get_json()

    with app_ctx.app_context():
        token = _latest_reset_token("reset@example.edu")
        stored = PasswordResetToken.query.filter_by(user_id=user_id).first()
        assert stored is not None
        assert stored.token_digest != token

    # Viewing/validating link does NOT consume it
    val = browser_a.post(
        "/api/auth/reset-password/validate",
        json={"token": token},
        headers=headers_a,
    )
    assert val.status_code == 200
    assert val.get_json()["valid"] is True

    # Reset password atomically consumes token and increments session_version
    reset_res = browser_a.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "password": "NewStrongPassword99!",
            "confirm_password": "NewStrongPassword99!",
        },
        headers=headers_a,
    )
    assert reset_res.status_code == 200

    # Both Browser A and Browser B sessions are immediately invalidated
    assert browser_a.get("/api/auth/me").status_code == 401
    assert browser_b.get("/api/auth/me").status_code == 401

    # Token cannot be reused
    reuse = browser_a.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "password": "AnotherPassword99!",
            "confirm_password": "AnotherPassword99!",
        },
        headers=_csrf_headers(browser_a),
    )
    assert reuse.status_code == 400

    # Old password rejected, new password accepted
    fresh_headers = _csrf_headers(browser_a)
    assert browser_a.post(
        "/api/auth/login",
        json={"email": "reset@example.edu", "password": "OldPassword123!"},
        headers=fresh_headers,
    ).status_code == 401
    assert browser_a.post(
        "/api/auth/login",
        json={"email": "reset@example.edu", "password": "NewStrongPassword99!"},
        headers=fresh_headers,
    ).status_code == 200

    # Password changed confirmation email was delivered
    with app_ctx.app_context():
        msgs = get_memory_outbox().get_messages("reset@example.edu")
        assert any("changed" in m.subject.lower() for m in msgs)


def test_expired_reset_link_rejected(client, monkeypatch):
    base_time = datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(auth_security_service, "utcnow", lambda: base_time)

    user = User(name="Expire", email="expire@example.edu", password="OldPassword123!")
    db.session.add(user)
    db.session.commit()

    headers = _csrf_headers(client)
    client.post(
        "/api/auth/forgot-password",
        json={"email": "expire@example.edu"},
        headers=headers,
    )
    token = _latest_reset_token("expire@example.edu")

    monkeypatch.setattr(
        auth_security_service,
        "utcnow",
        lambda: base_time + timedelta(minutes=16),
    )
    val = client.post(
        "/api/auth/reset-password/validate",
        json={"token": token},
        headers=headers,
    )
    assert val.status_code == 400
    assert val.get_json()["valid"] is False


def test_csrf_enforced_on_new_auth_endpoints(client):
    for path in (
        "/api/auth/register",
        "/api/auth/verify-email",
        "/api/auth/resend-otp",
        "/api/auth/forgot-password",
        "/api/auth/reset-password/validate",
        "/api/auth/reset-password",
    ):
        res = client.post(path, json={"email": "a@b.com"})
        assert res.status_code == 400
        assert res.get_json() == {"error": "CSRF token missing or invalid."}


def test_smtp_failure_rolls_back_and_production_blocks_memory_transport(app_ctx, client, monkeypatch):
    headers = _csrf_headers(client)

    def _fail_send(**_kwargs):
        raise EmailDeliveryError("SMTP down")

    monkeypatch.setattr(auth_security_service, "send_email", _fail_send)
    res = client.post(
        "/api/auth/register",
        json={"name": "Fail", "email": "fail@example.edu", "password": "Password123!"},
        headers=headers,
    )
    assert res.status_code == 503
    assert PendingRegistration.query.filter_by(email="fail@example.edu").first() is None

    # Production config must never silently fall back to in-memory transport
    prod_app = Flask("prod-check")
    prod_app.config.update(
        FLASK_ENV="production",
        TESTING=False,
        MAIL_ENABLED=False,
        MAIL_TRANSPORT="memory",
        MAIL_DEFAULT_SENDER="noreply@aistudypal.test",
    )
    with prod_app.app_context():
        with pytest.raises(EmailDeliveryError):
            send_email(
                to="user@example.edu",
                subject="Test",
                text_body="Test",
                html_body="<p>Test</p>",
            )


def test_sensitive_otp_and_reset_tokens_never_logged(client, caplog):
    caplog.set_level(logging.DEBUG)
    headers = _csrf_headers(client)
    client.post(
        "/api/auth/register",
        json={"name": "LogCheck", "email": "logcheck@example.edu", "password": "SecretPassword123!"},
        headers=headers,
    )
    otp = _latest_otp("logcheck@example.edu")
    client.post(
        "/api/auth/verify-email",
        json={"email": "logcheck@example.edu", "otp": otp},
        headers=headers,
    )
    client.post(
        "/api/auth/forgot-password",
        json={"email": "logcheck@example.edu"},
        headers=headers,
    )
    token = _latest_reset_token("logcheck@example.edu")

    joined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert otp not in joined_logs
    assert token not in joined_logs
    assert "SecretPassword123!" not in joined_logs
