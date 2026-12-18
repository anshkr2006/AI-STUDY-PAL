"""Tests for SECRET_KEY enforcement and credentialed CORS origin restrictions."""

import pytest

from app import create_app
from app.config import Config, parse_cors_origins


class WeakProductionConfig(Config):
    """Production configuration with an insecure default SECRET_KEY."""

    FLASK_ENV = "production"
    TESTING = False
    SECRET_KEY = "dev-secret-key-change-in-production"
    SQLALCHEMY_DATABASE_URI = ""


class StrongProductionConfig(Config):
    """Production configuration with a strong SECRET_KEY."""

    FLASK_ENV = "production"
    TESTING = False
    SECRET_KEY = "a" * 64
    SQLALCHEMY_DATABASE_URI = ""


class WildcardCorsConfig(Config):
    """Configuration attempting to allow wildcard CORS with credentials."""

    TESTING = True
    CORS_ORIGINS = ["*"]
    SQLALCHEMY_DATABASE_URI = ""


def test_production_rejects_weak_secret_key():
    """Production mode must fail fast if SECRET_KEY is missing or weak."""
    with pytest.raises(RuntimeError):
        create_app(WeakProductionConfig)


def test_production_accepts_strong_secret_key():
    """Production mode should succeed with a strong SECRET_KEY (>= 32 chars)."""
    app = create_app(StrongProductionConfig)
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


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
