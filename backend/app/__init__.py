"""Flask application factory and extension initialization."""

from flask import Flask
from flask_cors import CORS

from app.config import Config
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

    # Register Blueprints
    app.register_blueprint(health_bp, url_prefix="/api")

    return app
