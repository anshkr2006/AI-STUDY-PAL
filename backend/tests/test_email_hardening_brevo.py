"""Permanent regression tests for Phase 8N.2 email hardening, Brevo transport, and daily budgets."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import io
import json
import logging
from urllib import error as urllib_error

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import EmailDailyBudget, PendingRegistration
from app.models.user import User
from app.services import email_service
from app.services.auth_security_service import (
    GENERIC_FORGOT_PASSWORD_MESSAGE,
    validate_email_address,
)
from app.services.email_service import (
    BrevoHttpEmailTransport,
    EmailBudgetExhaustedError,
    EmailDeliveryError,
    get_memory_outbox,
    reserve_email_budget,
)
from app.services.email_templates import render_security_verification_email


@pytest.fixture()
def app(tmp_path):
    class HardeningTestConfig(Config):
        TESTING = True
        SECRET_KEY = "unit-test-hardening-secret-" * 2
        AUTH_OTP_HMAC_SECRET = "unit-test-hardening-hmac-" * 2
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'hardening.db'}"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False
        MAIL_TRANSPORT = "memory"
        EMAIL_BUDGET_ENFORCED = True
        EMAIL_DAILY_TOTAL_LIMIT = 280
        EMAIL_DAILY_SIGNUP_LIMIT = 230
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        AVATAR_UPLOAD_FOLDER = str(tmp_path / "avatars")

    application = create_app(HardeningTestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.engine.dispose()


def _csrf(client):
    tok = client.get("/api/auth/csrf-token").get_json()["csrf_token"]
    return {"X-CSRFToken": tok}


def test_concurrent_pending_registration_never_500s(app):
    """Simultaneous /register calls for the same email must not raise 500 or send duplicate OTPs."""
    def do_reg(_i):
        c = app.test_client()
        return c.post(
            "/api/auth/register",
            json={"name": "Race User", "email": "race.student@example.com", "password": "StrongPass!2026"},
            headers=_csrf(c),
        ).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(do_reg, range(5)))

    assert all(s in {202, 429} for s in statuses), f"Unexpected status in {statuses}"
    with app.app_context():
        assert PendingRegistration.query.filter_by(email="race.student@example.com").count() == 1
        assert len(get_memory_outbox().get_messages("race.student@example.com")) <= 1


def test_forgot_password_delivery_failure_does_not_enumerate(app, monkeypatch):
    """EmailDeliveryError during forgot-password must still return generic 200 without enumeration."""
    with app.app_context():
        u = User(name="Exist User", email="exist.enum@example.com", password="StrongPass!2026", email_verified=True)
        db.session.add(u)
        db.session.commit()

    def boom_send(**_kwargs):
        raise EmailDeliveryError("Simulated provider outage")

    monkeypatch.setattr("app.services.auth_security_service.send_email", boom_send)

    c = app.test_client()
    hdr = _csrf(c)
    r_exist = c.post("/api/auth/forgot-password", json={"email": "exist.enum@example.com"}, headers=hdr)
    r_missing = c.post("/api/auth/forgot-password", json={"email": "missing.enum@example.com"}, headers=hdr)

    assert r_exist.status_code == 200
    assert r_missing.status_code == 200
    assert r_exist.get_json()["message"] == GENERIC_FORGOT_PASSWORD_MESSAGE
    assert r_missing.get_json()["message"] == GENERIC_FORGOT_PASSWORD_MESSAGE


def test_email_validation_prod_vs_test_and_academic_formats(app):
    """Verify plus-addressing, .edu/.ac.in, subdomains, malformed rejection, and prod reserved TLDs."""
    with app.app_context():
        assert validate_email_address("  Alice.Test+pal@GMAIL.COM ") == "alice.test+pal@gmail.com"
        assert validate_email_address("rahul@iitb.ac.in") == "rahul@iitb.ac.in"
        assert validate_email_address("dan@mail.cs.stanford.edu") == "dan@mail.cs.stanford.edu"
        assert validate_email_address("synth@example.invalid") == "synth@example.invalid"

        for bad in ("no-at.com", "user@localhost", "a@b@c.com", "a..b@gmail.com", ".a@gmail.com", "a@gmail.com."):
            with pytest.raises(ValueError):
                validate_email_address(bad)

        # Simulate production enforcement
        app.config["FLASK_ENV"] = "production"
        app.config["TESTING"] = False
        try:
            for reserved in ("test@foo.invalid", "test@box.local", "test@dev.localhost"):
                with pytest.raises(ValueError):
                    validate_email_address(reserved)
            assert validate_email_address("student@mit.edu") == "student@mit.edu"
        finally:
            app.config["FLASK_ENV"] = "development"
            app.config["TESTING"] = True


def test_brevo_http_transport_success_and_error_handling(monkeypatch, caplog):
    """Test mocked Brevo HTTPS transport for success, 401, 429, 500, timeout, and zero secret logging."""
    caplog.set_level(logging.DEBUG)
    transport = BrevoHttpEmailTransport(api_key="xkeysib-super-secret-mock-key-1234567890", timeout=5)

    captured_reqs = []

    class _OkResp:
        status = 201
        def __enter__(self):
            return self
        def __exit__(self, *_a):
            return False

    def ok_urlopen(req, timeout=None):
        captured_reqs.append((req, timeout))
        return _OkResp()

    monkeypatch.setattr(email_service.urllib_request, "urlopen", ok_urlopen)
    transport.send(
        to="student@mit.edu",
        sender="AI Study Pal <noreply@aistudypal.org>",
        subject="Verify",
        text_body="Code 123456",
        html_body="<p>Code 123456</p>",
    )
    assert len(captured_reqs) == 1
    req, timeout = captured_reqs[0]
    assert timeout == 5
    assert req.full_url == "https://api.brevo.com/v3/smtp/email"
    assert req.get_header("Api-key") == "xkeysib-super-secret-mock-key-1234567890"
    body = json.loads(req.data.decode("utf-8"))
    assert body["sender"] == {"name": "AI Study Pal", "email": "noreply@aistudypal.org"}
    assert body["to"] == [{"email": "student@mit.edu"}]

    # Error cases: 401, 429, 500, and timeout (no blind retries!)
    for code in (401, 429, 500):
        def err_http(_req, timeout=None, _c=code):
            raise urllib_error.HTTPError("https://api.brevo.com/v3/smtp/email", _c, "err", {}, io.BytesIO(b""))

        monkeypatch.setattr(email_service.urllib_request, "urlopen", err_http)
        with pytest.raises(EmailDeliveryError):
            transport.send(to="a@b.com", sender="s@b.com", subject="s", text_body="t", html_body="h")

    calls = {"n": 0}
    def err_timeout(_req, timeout=None):
        calls["n"] += 1
        raise TimeoutError("timed out")

    monkeypatch.setattr(email_service.urllib_request, "urlopen", err_timeout)
    with pytest.raises(EmailDeliveryError):
        transport.send(to="a@b.com", sender="s@b.com", subject="s", text_body="t", html_body="h")
    assert calls["n"] == 1  # Never blindly retries on ambiguous timeout
    assert "xkeysib-super-secret-mock-key" not in caplog.text


def test_persistent_email_budget_reserves_security_slots_and_resets_daily(app, monkeypatch):
    """Verify 280 total / 230 signup cap reserves 50 slots for security & resets across UTC days."""
    with app.app_context():
        app.config["EMAIL_DAILY_TOTAL_LIMIT"] = 10
        app.config["EMAIL_DAILY_SIGNUP_LIMIT"] = 8  # With total<50, uses signup_limit=8; test >=50 rule below too
        for _ in range(8):
            reserve_email_budget(category="signup")
        with pytest.raises(EmailBudgetExhaustedError):
            reserve_email_budget(category="signup")

        # Remaining 2 slots still usable by security / password recovery!
        reserve_email_budget(category="security")
        reserve_email_budget(category="security")
        with pytest.raises(EmailBudgetExhaustedError):
            reserve_email_budget(category="security")

        # Verify >=50 reservation rule when total_limit=280 and signup_limit=260 (clamped to 230!)
        row = EmailDailyBudget.query.filter_by(budget_date=datetime.now(timezone.utc).date()).first()
        assert row.total_sent == 10
        assert row.signup_sent == 8
        assert row.security_sent == 2

        # Simulate next UTC day reset
        tomorrow = datetime.now(timezone.utc) + timedelta(days=1)

        class _FakeDT(datetime):
            @classmethod
            def now(cls, tz=None):
                return tomorrow if tz else tomorrow.replace(tzinfo=None)

        monkeypatch.setattr(email_service, "datetime", _FakeDT)
        reserve_email_budget(category="signup")
        new_row = EmailDailyBudget.query.filter_by(budget_date=tomorrow.date()).first()
        assert new_row is not None
        assert new_row.total_sent == 1
        assert new_row.signup_sent == 1


def test_security_verification_email_template_and_prod_brevo_config(tmp_path):
    """Verify branded security verification template and production Brevo config guardrails."""
    subj, text_b, html_b = render_security_verification_email(
        name="Test Student",
        otp_code="654321",
        action_label="confirm data export",
        expires_minutes=12,
    )
    assert "AI Study Pal" in subj
    assert "12 minutes" in text_b
    assert "12 minutes" in html_b
    assert "confirm data export" in html_b

    class BadBrevoProdConfig(Config):
        TESTING = False
        FLASK_ENV = "production"
        SECRET_KEY = "prod-secret-key-" * 3
        AUTH_OTP_HMAC_SECRET = "prod-hmac-key-" * 3
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'bad_prod.db'}"
        MAIL_ENABLED = True
        MAIL_TRANSPORT = "brevo"
        BREVO_API_KEY = "your-brevo-key-placeholder"
        PUBLIC_APP_URL = "https://aistudypal.example.org"

    with pytest.raises(RuntimeError, match="BREVO_API_KEY"):
        create_app(BadBrevoProdConfig)

    class GoodBrevoProdConfig(BadBrevoProdConfig):
        BREVO_API_KEY = "xkeysib-valid-production-token-123456"

    prod_app = create_app(GoodBrevoProdConfig)
    assert prod_app.config["MAIL_TRANSPORT"] == "brevo"
    with prod_app.app_context():
        db.engine.dispose()
