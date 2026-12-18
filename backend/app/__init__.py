"""Flask application factory and extension initialization."""

from flask import Flask
from flask_cors import CORS

from app.config import Config
from app.extensions import db, migrate
from app.routes.auth import auth_bp
from app.routes.health import health_bp


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure the Flask application instance.

    Args:
        config_class: Configuration class to load settings from.

    Returns:
        Configured Flask application.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Enable CORS for frontend communication
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    # Initialize database and migration extensions when a URI is configured
    if app.config.get("SQLALCHEMY_DATABASE_URI"):
        db.init_app(app)
        migrate.init_app(app, db)
        from app import models  # noqa: F401

    # Register Blueprints
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")

    return app
