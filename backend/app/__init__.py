"""Flask application factory and extension initialization."""

from flask import Flask, jsonify
from flask_cors import CORS
from flask_wtf.csrf import CSRFError

from app.config import Config, WEAK_SECRET_KEYS, parse_cors_origins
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
from app.routes.revision import revision_bp
from app.routes.subjects import subjects_bp
from app.routes.weakness import weakness_bp
from app.routes.syllabus import syllabus_bp
from app.routes.viva import viva_bp


def _validate_security_config(app: Flask) -> None:
    """Enforce strong SECRET_KEY in production and valid credentialed CORS origins."""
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
        if not isinstance(secret_key, str) or secret_key in WEAK_SECRET_KEYS or len(secret_key) < 32:
            raise RuntimeError(
                "A strong SECRET_KEY (at least 32 characters) must be configured in production."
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
        return jsonify({"error": "Authentication required."}), 401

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
        def load_user(user_id: str) -> User | None:
            try:
                return db.session.get(User, int(user_id))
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

    return app
