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

WEAK_OTP_HMAC_SECRETS = frozenset(
    {
        "",
        "replace-with-a-dedicated-random-hmac-secret",
        "dev-otp-hmac-secret",
        "changeme",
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
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 300}
        if SQLALCHEMY_DATABASE_URI.startswith("postgresql")
        else {}
    )

    # Reverse-proxy & single-domain SPA serving (Phase 8O.7)
    TRUST_PROXY_HEADERS = (
        os.getenv("TRUST_PROXY_HEADERS", "true" if FLASK_ENV == "production" else "false")
        .strip()
        .lower()
        == "true"
    )
    FRONTEND_DIST_DIR = os.getenv("FRONTEND_DIST_DIR", "").strip()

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

    # Profile avatar storage (separate from academic PDF uploads)
    AVATAR_UPLOAD_FOLDER = os.getenv(
        "AVATAR_UPLOAD_FOLDER",
        os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "instance", "avatars")
        ),
    )
    MAX_AVATAR_BYTES = int(os.getenv("MAX_AVATAR_BYTES", str(5 * 1024 * 1024)))

    # Guest demo session settings (Phase 8J)
    GUEST_SESSION_TTL_MINUTES = int(os.getenv("GUEST_SESSION_TTL_MINUTES", "60"))
    GUEST_MAX_UPLOAD_BYTES = int(os.getenv("GUEST_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    GUEST_GEMINI_LIMIT = int(os.getenv("GUEST_GEMINI_LIMIT", "3"))
    GUEST_DAILY_GLOBAL_GEMINI_LIMIT = int(os.getenv("GUEST_DAILY_GLOBAL_GEMINI_LIMIT", "100"))
    GUEST_START_RATE_LIMIT = os.getenv("GUEST_START_RATE_LIMIT", "10 per hour; 4 per minute")

    # Comma-separated list of trusted CORS origins
    CORS_ORIGINS = parse_cors_origins(
        os.getenv("CORS_ORIGINS", "http://localhost:5173")
    )

    # Email & verification configuration (Phase 8H / 8N.2)
    MAIL_ENABLED = os.getenv("MAIL_ENABLED", "false").lower() == "true"
    MAIL_TRANSPORT = os.getenv("MAIL_TRANSPORT", "").strip().lower()
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
    BREVO_API_URL = os.getenv("BREVO_API_URL", "https://api.brevo.com/v3/smtp/email").strip()
    EMAIL_DAILY_TOTAL_LIMIT = int(os.getenv("EMAIL_DAILY_TOTAL_LIMIT", "280"))
    EMAIL_DAILY_SIGNUP_LIMIT = int(os.getenv("EMAIL_DAILY_SIGNUP_LIMIT", "230"))
    EMAIL_BUDGET_ENFORCED = os.getenv("EMAIL_BUDGET_ENFORCED", "true").lower() == "true"
    MAIL_SERVER = os.getenv("MAIL_SERVER", "127.0.0.1")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "1025"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "false").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_DEFAULT_SENDER = os.getenv(
        "MAIL_DEFAULT_SENDER", "AI Study Pal <noreply@aistudypal.local>"
    )
    MAIL_TIMEOUT_SECONDS = int(os.getenv("MAIL_TIMEOUT_SECONDS", "10"))
    PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "http://localhost:5173").rstrip("/")

    # OTP & password reset security policy
    AUTH_OTP_HMAC_SECRET = os.getenv("AUTH_OTP_HMAC_SECRET", "")
    AUTH_OTP_LENGTH = int(os.getenv("AUTH_OTP_LENGTH", "6"))
    AUTH_OTP_EXPIRY_MINUTES = int(os.getenv("AUTH_OTP_EXPIRY_MINUTES", "10"))
    AUTH_OTP_RESEND_COOLDOWN_SECONDS = int(
        os.getenv("AUTH_OTP_RESEND_COOLDOWN_SECONDS", "60")
    )
    AUTH_OTP_MAX_ATTEMPTS = int(os.getenv("AUTH_OTP_MAX_ATTEMPTS", "5"))
    AUTH_OTP_MAX_SENDS_PER_HOUR = int(os.getenv("AUTH_OTP_MAX_SENDS_PER_HOUR", "5"))
    AUTH_RESET_EXPIRY_MINUTES = int(os.getenv("AUTH_RESET_EXPIRY_MINUTES", "15"))
    AUTH_RESET_MAX_SENDS_PER_HOUR = int(
        os.getenv("AUTH_RESET_MAX_SENDS_PER_HOUR", "5")
    )

    # Google Identity Services configuration (Phase 8H.3)
    GOOGLE_AUTH_ENABLED = os.getenv("GOOGLE_AUTH_ENABLED", "false").lower() == "true"
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

    # Cloud/local file storage configuration (Phase 8O.6)
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower() or "local"
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "").strip()
    S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "").strip()
    S3_REGION = os.getenv("S3_REGION", "us-east-1").strip() or "us-east-1"
    S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "").strip()
    S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "").strip()
    S3_ADDRESSING_STYLE = os.getenv("S3_ADDRESSING_STYLE", "auto").strip().lower() or "auto"
    S3_DELETE_ALL_VERSIONS = os.getenv("S3_DELETE_ALL_VERSIONS", "false").lower() == "true"
    MAX_USER_STORAGE_BYTES = int(os.getenv("MAX_USER_STORAGE_BYTES", str(50 * 1024 * 1024)))
    GUEST_MAX_STORAGE_BYTES = int(os.getenv("GUEST_MAX_STORAGE_BYTES", str(15 * 1024 * 1024)))
