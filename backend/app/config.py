"""Application configuration loaded from environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()

WEAK_SECRET_KEYS = frozenset(
    {
        "",
        "dev-secret-key-change-in-production",
        "local-dev-secret-key",
        "replace-with-a-secure-random-secret-key",
    }
)


def _normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to use the psycopg (v3) SQLAlchemy dialect."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def parse_cors_origins(raw_origins: str) -> list[str]:
    """Parse and validate comma-separated CORS origins for credentialed requests."""
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    for origin in origins:
        if origin == "*":
            raise ValueError(
                "Wildcard '*' is not allowed in CORS_ORIGINS with credentialed requests."
            )
        if not (origin.startswith("http://") or origin.startswith("https://")):
            raise ValueError(f"Invalid CORS origin scheme: {origin}")
    return origins


class Config:
    """Base configuration class."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = os.getenv("FLASK_DEBUG", "true").lower() == "true"

    # PostgreSQL connection URI (Phase 2+)
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.getenv("DATABASE_URL", ""))
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session & cookie security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "").lower() == "true"
        or FLASK_ENV == "production"
    )
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = SESSION_COOKIE_SAMESITE
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

    # CSRF protection for state-changing requests
    WTF_CSRF_ENABLED = os.getenv("WTF_CSRF_ENABLED", "true").lower() == "true"
    WTF_CSRF_TIME_LIMIT = int(os.getenv("WTF_CSRF_TIME_LIMIT", "3600"))

    # Rate limiting configuration
    RATELIMIT_ENABLED = os.getenv("RATELIMIT_ENABLED", "true").lower() == "true"
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

    # Document upload security (stored outside publicly served folders)
    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER",
        os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "instance", "uploads")
        ),
    )
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))

    # Comma-separated list of trusted CORS origins
    CORS_ORIGINS = parse_cors_origins(
        os.getenv("CORS_ORIGINS", "http://localhost:5173")
    )
