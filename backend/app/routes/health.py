"""Health check Blueprint for verifying backend availability."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():
    """Return service health status and metadata."""
    return (
        jsonify(
            {
                "status": "ok",
                "service": "AI Study Pal V2 Backend",
                "environment": current_app.config.get("FLASK_ENV", "development"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )
