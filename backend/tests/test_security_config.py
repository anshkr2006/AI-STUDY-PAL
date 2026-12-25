"""Tests for production security configuration, HMAC separation, mail TLS, and CORS."""

import pytest

from app import create_app
from app.config import Config, parse_cors_origins


class StrongProductionConfig(Config):
    """Valid production configuration with distinct secrets, TLS SMTP, and HTTPS URL."""

    FLASK_ENV = "production"
    TESTING = False
    SECRET_KEY = "s" * 64
    AUTH_OTP_HMAC_SECRET = "h" * 64
    MAIL_ENABLED = True
    MAIL_TRANSPORT = "smtp"
    MAIL_SERVER = "smtp.example.org"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    PUBLIC_APP_URL = "https://app.aistudypal.example"
    SQLALCHEMY_DATABASE_URI = ""


class WeakProductionConfig(StrongProductionConfig):
    """Production configuration with an insecure default SECRET_KEY."""

    SECRET_KEY = "dev-secret-key-change-in-production"


class MissingHmacProductionConfig(StrongProductionConfig):
    """Production configuration missing dedicated AUTH_OTP_HMAC_SECRET."""

    AUTH_OTP_HMAC_SECRET = ""


class ReusedSecretHmacProductionConfig(StrongProductionConfig):
    """Production configuration reusing SECRET_KEY as AUTH_OTP_HMAC_SECRET."""

    AUTH_OTP_HMAC_SECRET = "s" * 64


class DisabledMailProductionConfig(StrongProductionConfig):
    """Production configuration with MAIL_ENABLED disabled."""

    MAIL_ENABLED = False


class MemoryMailProductionConfig(StrongProductionConfig):
    """Production configuration attempting to use in-memory test transport."""

    MAIL_TRANSPORT = "memory"


class NoTlsMailProductionConfig(StrongProductionConfig):
    """Production configuration missing SMTP TLS/SSL."""

    MAIL_USE_TLS = False
    MAIL_USE_SSL = False


class LocalhostMailProductionConfig(StrongProductionConfig):
    """Production configuration pointing SMTP to localhost."""

    MAIL_SERVER = "127.0.0.1"


class HttpPublicUrlProductionConfig(StrongProductionConfig):
    """Production configuration using non-HTTPS PUBLIC_APP_URL."""

    PUBLIC_APP_URL = "http://app.aistudypal.example"


class InvalidGoogleClientProductionConfig(StrongProductionConfig):
    """Production configuration enabling Google auth with a placeholder client ID."""

    GOOGLE_AUTH_ENABLED = True
    GOOGLE_CLIENT_ID = "your-google-oauth-client-id.apps.googleusercontent.com"


class WildcardCorsConfig(Config):
    """Configuration attempting to allow wildcard CORS with credentials."""

    TESTING = True
    CORS_ORIGINS = ["*"]
    SQLALCHEMY_DATABASE_URI = ""


@pytest.mark.parametrize(
    "bad_config",
    [
        WeakProductionConfig,
        MissingHmacProductionConfig,
        ReusedSecretHmacProductionConfig,
        DisabledMailProductionConfig,
        MemoryMailProductionConfig,
        NoTlsMailProductionConfig,
        LocalhostMailProductionConfig,
        HttpPublicUrlProductionConfig,
        InvalidGoogleClientProductionConfig,
    ],
)
def test_production_rejects_insecure_configuration(bad_config):
    """Production mode must fail fast if secrets, HMAC, TLS SMTP, or HTTPS URL are insecure."""
    with pytest.raises(RuntimeError):
        create_app(bad_config)


def test_production_accepts_strong_security_configuration():
    """Production mode should succeed with distinct >=32-char secrets, TLS SMTP, and HTTPS URL."""
    app = create_app(StrongProductionConfig)
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.config["WTF_CSRF_ENABLED"] is True


def test_wildcard_cors_rejected():
    """Wildcard '*' must be rejected for credentialed CORS."""
    with pytest.raises(ValueError):
        parse_cors_origins("*")

    with pytest.raises(ValueError):
        create_app(WildcardCorsConfig)


def test_credentialed_cors_allows_only_trusted_origins():
    """Credentialed CORS should echo only trusted origins and reject untrusted ones."""
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        trusted = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert trusted.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
        assert trusted.headers.get("Access-Control-Allow-Credentials") == "true"

        untrusted = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
        assert untrusted.headers.get("Access-Control-Allow-Origin") is None
