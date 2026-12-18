"""Health check Blueprint for verifying backend and database availability."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db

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


@health_bp.route("/health/db", methods=["GET"])
def db_health_check():
    """Verify database connectivity by executing a lightweight SELECT 1 query."""
    timestamp = datetime.now(timezone.utc).isoformat()

    if not current_app.config.get("SQLALCHEMY_DATABASE_URI"):
        return (
            jsonify(
                {
                    "status": "error",
                    "database": "disconnected",
                    "detail": "Database URI is not configured.",
                    "timestamp": timestamp,
                }
            ),
            503,
        )

    try:
        db.session.execute(text("SELECT 1"))
        return (
            jsonify(
                {
                    "status": "ok",
                    "database": "connected",
                    "timestamp": timestamp,
                }
            ),
            200,
        )
    except (SQLAlchemyError, RuntimeError):
        db.session.rollback()
        return (
            jsonify(
                {
                    "status": "error",
                    "database": "disconnected",
                    "detail": "Database connection check failed.",
                    "timestamp": timestamp,
                }
            ),
            503,
        )
