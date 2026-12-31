"""Flask application factory and extension initialization."""

import os
from urllib.parse import urlparse
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import safe_join

from app.config import Config, WEAK_OTP_HMAC_SECRETS, WEAK_SECRET_KEYS, parse_cors_origins
from app.extensions import csrf, db, limiter, login_manager, migrate
from app.routes.adaptive import adaptive_bp
from app.routes.ai import ai_bp
from app.routes.analytics import analytics_bp
from app.routes.auth import auth_bp
from app.routes.documents import documents_bp
from app.routes.exam_priority import exam_priority_bp
from app.routes.health import health_bp
from app.routes.mentor import mentor_bp
from app.routes.mistakes import mistakes_bp
from app.routes.mock_exams import mock_exams_bp
from app.routes.planner import planner_bp
from app.routes.pyq import pyq_bp
from app.routes.quizzes import quizzes_bp
from app.routes.readiness import readiness_bp
from app.routes.guest import guest_bp
from app.routes.revision import revision_bp
from app.routes.subjects import subjects_bp
from app.routes.weakness import weakness_bp
from app.routes.syllabus import syllabus_bp
from app.routes.viva import viva_bp


def _validate_security_config(app: Flask) -> None:
    """Enforce strong production secrets, mail TLS, HTTPS PUBLIC_APP_URL, and valid CORS origins."""
    cors_origins = app.config.get("CORS_ORIGINS", [])
    if isinstance(cors_origins, str):
        cors_origins = parse_cors_origins(cors_origins)
        app.config["CORS_ORIGINS"] = cors_origins
    elif "*" in cors_origins:
        raise ValueError(
            "Wildcard '*' is not allowed in CORS_ORIGINS with credentialed requests."
        )

    if app.config.get("FLASK_ENV") == "production" and not app.config.get("TESTING"):
        secret_key = app.config.get("SECRET_KEY", "")
        if (
            not isinstance(secret_key, str)
            or secret_key in WEAK_SECRET_KEYS
            or len(secret_key) < 32
        ):
            raise RuntimeError(
                "A strong SECRET_KEY (at least 32 characters) must be configured in production."
            )

        hmac_secret = app.config.get("AUTH_OTP_HMAC_SECRET", "")
        if (
            not isinstance(hmac_secret, str)
            or hmac_secret in WEAK_OTP_HMAC_SECRETS
            or hmac_secret in WEAK_SECRET_KEYS
            or len(hmac_secret) < 32
        ):
            raise RuntimeError(
                "A dedicated AUTH_OTP_HMAC_SECRET (at least 32 random characters; e.g. python -c \"import secrets; print(secrets.token_urlsafe(32))\") is required in production."
            )
        if hmac_secret == secret_key:
            raise RuntimeError(
                "AUTH_OTP_HMAC_SECRET must be distinct from SECRET_KEY in production."
            )

        mail_transport = str(app.config.get("MAIL_TRANSPORT") or "").strip().lower()
        if mail_transport == "memory":
            raise RuntimeError(
                "In-memory test email transport cannot be configured in production."
            )
        if not app.config.get("MAIL_ENABLED"):
            raise RuntimeError("MAIL_ENABLED=true is required in production.")

        if mail_transport == "brevo":
            brevo_key = str(app.config.get("BREVO_API_KEY") or "").strip()
            if (
                not brevo_key
                or brevo_key.startswith("your-")
                or brevo_key.startswith("replace-with-")
                or len(brevo_key) < 16
            ):
                raise RuntimeError(
                    "A valid BREVO_API_KEY is required when MAIL_TRANSPORT=brevo in production."
                )
        else:
            mail_server = str(app.config.get("MAIL_SERVER") or "").strip()
            if not mail_server or mail_server.lower() in {"127.0.0.1", "localhost", "::1"}:
                raise RuntimeError(
                    "A valid external MAIL_SERVER (not localhost) is required in production."
                )
            if not (app.config.get("MAIL_USE_TLS") or app.config.get("MAIL_USE_SSL")):
                raise RuntimeError(
                    "Production SMTP must enable TLS (MAIL_USE_TLS=true or MAIL_USE_SSL=true)."
                )

        public_url = str(app.config.get("PUBLIC_APP_URL") or "").strip()
        parsed_url = urlparse(public_url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise RuntimeError(
                "PUBLIC_APP_URL must be a valid https:// URL in production."
            )

        if app.config.get("GOOGLE_AUTH_ENABLED"):
            google_client_id = str(app.config.get("GOOGLE_CLIENT_ID") or "").strip()
            if (
                not google_client_id
                or google_client_id.startswith("your-google-oauth-client-id")
                or not google_client_id.endswith(".apps.googleusercontent.com")
            ):
                raise RuntimeError(
                    "A valid GOOGLE_CLIENT_ID is required when GOOGLE_AUTH_ENABLED=true in production."
                )


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure the Flask application instance.

    Args:
        config_class: Configuration class to load settings from.

    Returns:
        Configured Flask application.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)
    _validate_security_config(app)

    if app.config.get("TRUST_PROXY_HEADERS"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Enable CORS with credentials for session-based authentication
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Initialize security extensions
    csrf.init_app(app)
    limiter.init_app(app)
    login_manager.init_app(app)

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        from flask import g

        payload = {"error": "Authentication required."}
        if getattr(g, "guest_session_expired", False):
            payload["guest_expired"] = True
        return jsonify(payload), 401

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        return jsonify({"error": "CSRF token missing or invalid."}), 400

    @app.errorhandler(429)
    def handle_rate_limit(_error):
        return jsonify({"error": "Too many requests. Please try again later."}), 429

    @app.errorhandler(413)
    def handle_file_too_large(_error):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size."}), 413

    # Initialize database and migration extensions when a URI is configured
    if app.config.get("SQLALCHEMY_DATABASE_URI"):
        db.init_app(app)
        migrate.init_app(app, db)
        from app import models  # noqa: F401
        from app.models.user import User

        @login_manager.user_loader
        def load_user(user_token: str) -> User | None:
            from datetime import datetime, timezone
            from flask import g, session
            from app.services.session_service import validate_active_session

            try:
                parts = str(user_token).split(":", 3)
                uid = int(parts[0])
                expected_version = int(parts[1]) if len(parts) >= 2 else 1
                token_sid = parts[2] if len(parts) == 4 else None
                token_secret = parts[3] if len(parts) == 4 else None

                user = db.session.get(User, uid)
                if user is None or (user.session_version or 1) != expected_version:
                    return None

                if getattr(user, "is_guest", False):
                    exp = getattr(user, "guest_expires_at", None)
                    if exp is not None and exp.tzinfo is None:
                        exp = exp.replace(tzinfo=timezone.utc)
                    if exp is None or exp <= datetime.now(timezone.utc):
                        session.pop("auth_sid", None)
                        session.pop("auth_secret", None)
                        g.guest_session_expired = True
                        try:
                            from app.services.guest_cleanup_service import cleanup_guest_user

                            cleanup_guest_user(uid)
                        except Exception:
                            app.logger.exception("Deferred cleanup failed for expired guest %s", uid)
                        return None

                auth_sid = session.get("auth_sid") or token_sid
                auth_secret = session.get("auth_secret") or token_secret
                active_session = validate_active_session(
                    uid,
                    auth_sid,
                    auth_secret,
                    touch=True,
                )
                if active_session is None:
                    session.pop("auth_sid", None)
                    session.pop("auth_secret", None)
                    return None

                if session.get("auth_sid") != active_session.public_id:
                    session["auth_sid"] = active_session.public_id
                    session["auth_secret"] = auth_secret
                    session.permanent = bool(active_session.is_remembered)

                g.current_auth_session_id = active_session.public_id
                g.current_auth_session_secret = auth_secret
                return user
            except (TypeError, ValueError):
                return None

    # Register Blueprints
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(subjects_bp, url_prefix="/api/subjects")
    app.register_blueprint(documents_bp, url_prefix="/api/documents")
    app.register_blueprint(syllabus_bp, url_prefix="/api/syllabus")
    app.register_blueprint(pyq_bp, url_prefix="/api/pyq")
    app.register_blueprint(quizzes_bp, url_prefix="/api/quizzes")
    app.register_blueprint(weakness_bp, url_prefix="/api/weakness")
    app.register_blueprint(planner_bp, url_prefix="/api/planner")
    app.register_blueprint(viva_bp, url_prefix="/api/viva")
    app.register_blueprint(revision_bp, url_prefix="/api/revision")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
    app.register_blueprint(ai_bp, url_prefix="/api/ai")
    app.register_blueprint(mentor_bp, url_prefix="/api/mentor")
    app.register_blueprint(mistakes_bp, url_prefix="/api/mistakes")
    app.register_blueprint(adaptive_bp, url_prefix="/api/adaptive")
    app.register_blueprint(exam_priority_bp, url_prefix="/api/exam-priority")
    app.register_blueprint(mock_exams_bp, url_prefix="/api/mock-exams")
    app.register_blueprint(readiness_bp, url_prefix="/api/readiness")
    app.register_blueprint(guest_bp, url_prefix="/api/guest")

    @app.cli.command("cleanup-sessions")
    def cleanup_sessions_command():
        """Remove long-expired (>7d) and long-revoked (>30d) auth sessions, expired guests, and pending privacy files."""
        from app.services.account_privacy_service import retry_pending_privacy_deletions
        from app.services.guest_cleanup_service import cleanup_expired_guests
        from app.services.session_service import cleanup_stale_auth_sessions

        deleted = cleanup_stale_auth_sessions(batch_size=500)
        guests_cleaned = cleanup_expired_guests(limit=200)
        files_removed = retry_pending_privacy_deletions()
        print(
            f"Cleaned up {deleted} stale auth session(s), {guests_cleaned} expired guest(s), "
            f"and {files_removed} pending file(s)."
        )

    @app.cli.command("cleanup-guests")
    def cleanup_guests_command():
        """Idempotently remove expired guest demo users, their DB records, and temporary files."""
        from app.services.guest_cleanup_service import cleanup_expired_guests

        cleaned = cleanup_expired_guests(limit=200)
        print(f"Cleaned up {cleaned} expired guest demo session(s).")

    frontend_dist = str(app.config.get("FRONTEND_DIST_DIR") or "").strip()
    if frontend_dist and os.path.isfile(os.path.join(frontend_dist, "index.html")):
        abs_dist = os.path.abspath(frontend_dist)

        @app.route("/", defaults={"path": ""}, methods=["GET", "HEAD"])
        @app.route("/<path:path>", methods=["GET", "HEAD"])
        def serve_spa(path: str):
            if path == "api" or path.startswith("api/"):
                return jsonify({"error": "Not found."}), 404
            if path:
                candidate = safe_join(abs_dist, path)
                if candidate and os.path.isfile(candidate):
                    return send_from_directory(abs_dist, path)
            return send_from_directory(abs_dist, "index.html")

    return app
