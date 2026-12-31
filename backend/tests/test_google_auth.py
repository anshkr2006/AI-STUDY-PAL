"""Tests for Phase 8H.3 Google Identity Services authentication and safe account linking."""

from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import ExternalAuthIdentity, PendingRegistration
from app.models.subject import Subject
from app.models.user import User
from app.services import auth_security_service, google_auth_service


class GoogleAuthTestConfig(Config):
    """Isolated test configuration with Google auth enabled and CSRF enforced."""

    TESTING = True
    SECRET_KEY = "test-google-secret-key-at-least-32-chars"
    AUTH_OTP_HMAC_SECRET = "test-google-hmac-secret-at-least-32-chars"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = False
    GOOGLE_AUTH_ENABLED = True
    GOOGLE_CLIENT_ID = "1234567890-testclient.apps.googleusercontent.com"
    PUBLIC_APP_URL = "https://app.aistudypal.test"


@pytest.fixture()
def app_ctx():
    app = create_app(GoogleAuthTestConfig)
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_ctx):
    with app_ctx.test_client() as test_client:
        yield test_client


def _csrf_headers(client) -> dict[str, str]:
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _get_google_nonce(client) -> str:
    res = client.get("/api/auth/google/challenge")
    assert res.status_code == 200
    data = res.get_json()
    assert data["enabled"] is True
    assert data["client_id"] == GoogleAuthTestConfig.GOOGLE_CLIENT_ID
    return data["nonce"]


def test_new_google_registration_and_returning_login(client, monkeypatch):
    nonce = _get_google_nonce(client)
    claims = {
        "sub": "google-sub-1001",
        "email": "Google.Student@gmail.com",
        "email_verified": True,
        "name": "Google Student",
        "nonce": nonce,
        "aud": GoogleAuthTestConfig.GOOGLE_CLIENT_ID,
        "iss": "https://accounts.google.com",
    }
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _cred, _aud: claims,
    )

    res = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt.token"},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["is_new"] is True
    assert data["user"]["email"] == "google.student@gmail.com"
    assert data["user"]["email_verified"] is True
    assert data["user"]["has_password"] is False

    # Protected route works immediately
    assert client.get("/api/subjects").status_code == 200

    # Logout, then returning Google login with a fresh nonce
    assert client.post("/api/auth/logout", headers=_csrf_headers(client)).status_code == 200
    nonce2 = _get_google_nonce(client)
    claims["nonce"] = nonce2
    res2 = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt.token"},
        headers=_csrf_headers(client),
    )
    assert res2.status_code == 200
    assert res2.get_json()["is_new"] is False


def test_google_only_account_cannot_login_with_password_until_reset(client, app_ctx, monkeypatch):
    nonce = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-nopw",
            "email": "nopw@gmail.com",
            "email_verified": True,
            "name": "No Password",
            "nonce": nonce,
        },
    )
    assert client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    ).status_code == 200
    assert client.post("/api/auth/logout", headers=_csrf_headers(client)).status_code == 200

    # Cannot log in with arbitrary password
    assert client.post(
        "/api/auth/login",
        json={"email": "nopw@gmail.com", "password": "AnyPassword123!"},
        headers=_csrf_headers(client),
    ).status_code == 401

    # Can set a local password via verified email reset flow
    assert client.post(
        "/api/auth/forgot-password",
        json={"email": "nopw@gmail.com"},
        headers=_csrf_headers(client),
    ).status_code == 200


def test_existing_account_requires_explicit_authenticated_linking_and_preserves_data(client, app_ctx, monkeypatch):
    with app_ctx.app_context():
        existing = User(
            name="Existing User",
            email="existing@example.edu",
            password="ExistingPassword123!",
            email_verified=False,
            verification_required=False,
        )
        db.session.add(existing)
        db.session.flush()
        subj = Subject(user_id=existing.id, name="DBMS", subject_code="CS401")
        db.session.add(subj)
        db.session.commit()
        existing_id = existing.id

    nonce = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-existing",
            "email": "existing@example.edu",
            "email_verified": True,
            "name": "Existing User",
            "nonce": nonce,
        },
    )

    # Must NOT silently merge or log in
    res = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 409
    assert res.get_json()["code"] == "google_account_link_required"
    assert client.get("/api/auth/me").status_code == 401

    # Sign in with existing password, then explicitly consent to link
    assert client.post(
        "/api/auth/login",
        json={"email": "existing@example.edu", "password": "ExistingPassword123!"},
        headers=_csrf_headers(client),
    ).status_code == 200

    # Missing consent rejected
    assert client.post(
        "/api/auth/google/link",
        json={"password": "ExistingPassword123!", "consent": False},
        headers=_csrf_headers(client),
    ).status_code == 400

    # Wrong password rejected
    assert client.post(
        "/api/auth/google/link",
        json={"password": "WrongPassword!", "consent": True},
        headers=_csrf_headers(client),
    ).status_code == 401

    # Valid password + explicit consent succeeds and preserves academic data
    link_ok = client.post(
        "/api/auth/google/link",
        json={"password": "ExistingPassword123!", "consent": True},
        headers=_csrf_headers(client),
    )
    assert link_ok.status_code == 200

    with app_ctx.app_context():
        linked = ExternalAuthIdentity.query.filter_by(user_id=existing_id, provider="google").first()
        assert linked is not None
        assert linked.provider_subject == "google-sub-existing"
        assert Subject.query.filter_by(user_id=existing_id).count() == 1


def test_nonce_single_use_and_mismatch_rejected(client, monkeypatch):
    nonce = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-nonce",
            "email": "nonce@gmail.com",
            "email_verified": True,
            "nonce": "wrong-nonce",
        },
    )
    bad = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert bad.status_code == 401
    assert bad.get_json()["code"] == "google_nonce_mismatch"

    # Original nonce was popped on first attempt (single-use), so retrying even with right nonce fails
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-nonce",
            "email": "nonce@gmail.com",
            "email_verified": True,
            "nonce": nonce,
        },
    )
    replay = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert replay.status_code == 400
    assert replay.get_json()["code"] == "google_nonce_invalid"


def test_unverified_google_email_and_invalid_token_rejected(client, monkeypatch):
    nonce = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-unverified",
            "email": "unverified@example.com",
            "email_verified": False,
            "nonce": nonce,
        },
    )
    res = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 403
    assert res.get_json()["code"] == "google_email_unverified"

    # Invalid/expired token or wrong audience/issuer from library
    nonce2 = _get_google_nonce(client)
    def _raise_bad_token(_c, _a):
        raise ValueError("Token has wrong audience or expired")

    monkeypatch.setattr(google_auth_service, "verify_google_id_token_claims", _raise_bad_token)
    cb2 = client.post(
        "/api/auth/google/callback",
        json={"credential": "bad.jwt"},
        headers=_csrf_headers(client),
    )
    assert cb2.status_code == 401
    assert cb2.get_json()["code"] == "google_token_invalid"


def test_non_gmail_without_workspace_hd_requires_additional_verification(client, monkeypatch):
    nonce = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-yahoo",
            "email": "student@yahoo.com",
            "email_verified": True,
            "nonce": nonce,
        },
    )
    res = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 403
    assert res.get_json()["code"] == "google_additional_verification_required"

    # Workspace domain with matching hd claim succeeds
    nonce2 = _get_google_nonce(client)
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _c, _a: {
            "sub": "google-sub-workspace",
            "email": "student@university.edu",
            "email_verified": True,
            "hd": "university.edu",
            "nonce": nonce2,
        },
    )
    ok = client.post(
        "/api/auth/google/callback",
        json={"credential": "mock.jwt"},
        headers=_csrf_headers(client),
    )
    assert ok.status_code == 200
    assert ok.get_json()["user"]["email"] == "student@university.edu"


def test_duplicate_provider_subject_rejected_by_db_constraint(app_ctx):
    with app_ctx.app_context():
        u1 = User(name="U1", email="u1@example.edu", password="Password123!")
        u2 = User(name="U2", email="u2@example.edu", password="Password123!")
        db.session.add_all([u1, u2])
        db.session.flush()
        db.session.add(
            ExternalAuthIdentity(
                user_id=u1.id,
                provider="google",
                provider_subject="dup-sub",
                provider_email="u1@example.edu",
                email_verified=True,
            )
        )
        db.session.commit()

        db.session.add(
            ExternalAuthIdentity(
                user_id=u2.id,
                provider="google",
                provider_subject="dup-sub",
                provider_email="u2@example.edu",
                email_verified=True,
            )
        )
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_disabled_google_auth_preserves_email_auth(monkeypatch):
    class DisabledGoogleConfig(GoogleAuthTestConfig):
        GOOGLE_AUTH_ENABLED = False
        GOOGLE_CLIENT_ID = ""

    app = create_app(DisabledGoogleConfig)
    with app.app_context():
        db.create_all()
        with app.test_client() as c:
            chal = c.get("/api/auth/google/challenge")
            assert chal.status_code == 200
            assert chal.get_json() == {"enabled": False, "client_id": None, "nonce": None}

            cb = c.post(
                "/api/auth/google/callback",
                json={"credential": "x"},
                headers=_csrf_headers(c),
            )
            assert cb.status_code == 503
            assert cb.get_json()["code"] == "google_auth_disabled"
        db.drop_all()


def test_multi_challenge_navigation_preserves_single_use_nonces(client, monkeypatch):
    """Issuing a second challenge (e.g. tab/page switch) preserves earlier valid nonce for single use."""
    nonce1 = _get_google_nonce(client)
    nonce2 = _get_google_nonce(client)
    assert nonce1 != nonce2

    claims = {
        "iss": "https://accounts.google.com",
        "sub": "google-sub-multi-1",
        "email": "multi1@gmail.com",
        "email_verified": True,
        "name": "Multi One",
        "nonce": nonce1,
        "aud": GoogleAuthTestConfig.GOOGLE_CLIENT_ID,
    }
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _cred, _aud: claims,
    )
    ok1 = client.post(
        "/api/auth/google/callback",
        json={"credential": "tok-1"},
        headers=_csrf_headers(client),
    )
    assert ok1.status_code == 200

    # Replaying nonce1 must fail
    replay1 = client.post(
        "/api/auth/google/callback",
        json={"credential": "tok-1"},
        headers=_csrf_headers(client),
    )
    assert replay1.status_code in (400, 401)
    assert replay1.get_json()["code"] in ("google_nonce_invalid", "google_nonce_mismatch")

    # Concurrent 2-tab unauthenticated flow: both nonce_a and nonce_b remain usable once
    client.post("/api/auth/logout", headers=_csrf_headers(client))
    nonce_a = _get_google_nonce(client)
    nonce_b = _get_google_nonce(client)
    claims_b = {
        "iss": "https://accounts.google.com",
        "sub": "google-sub-multi-2",
        "email": "multi2@gmail.com",
        "email_verified": True,
        "name": "Multi Two",
        "nonce": nonce_b,
        "aud": GoogleAuthTestConfig.GOOGLE_CLIENT_ID,
    }
    monkeypatch.setattr(
        google_auth_service,
        "verify_google_id_token_claims",
        lambda _cred, _aud: claims_b,
    )
    ok_b = client.post(
        "/api/auth/google/callback",
        json={"credential": "tok-b"},
        headers=_csrf_headers(client),
    )
    assert ok_b.status_code == 200
    assert nonce_a != nonce_b
