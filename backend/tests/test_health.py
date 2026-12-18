"""Tests for the health check API endpoints."""

from unittest.mock import patch
import pytest
from sqlalchemy.exc import OperationalError

from app import create_app
from app.config import Config


class UnconfiguredDbConfig(Config):
    """Test configuration with no database URI."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = ""


class ConfiguredDbConfig(Config):
    """Test configuration with a sample PostgreSQL URI."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "postgresql+psycopg://user:pass@localhost:5432/ai_study_pal_v2"


@pytest.fixture()
def client():
    """Create a Flask test client for each test."""
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_health_check_returns_ok(client):
    """GET /api/health should return 200 OK with expected JSON payload."""
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.get_json()
    assert data is not None
    assert data["status"] == "ok"
    assert data["service"] == "AI Study Pal V2 Backend"
    assert "environment" in data
    assert "timestamp" in data


def test_health_db_returns_503_when_unconfigured():
    """GET /api/health/db should return 503 when DATABASE_URL is not configured."""
    app = create_app(UnconfiguredDbConfig)
    with app.test_client() as test_client:
        response = test_client.get("/api/health/db")

    assert response.status_code == 503
    data = response.get_json()
    assert data is not None
    assert data["status"] == "error"
    assert data["database"] == "disconnected"
    assert "timestamp" in data


def test_health_db_returns_ok_when_connected():
    """GET /api/health/db should return 200 OK when SELECT 1 succeeds."""
    app = create_app(ConfiguredDbConfig)
    with patch("app.routes.health.db.session.execute") as mock_execute:
        with app.test_client() as test_client:
            response = test_client.get("/api/health/db")

    mock_execute.assert_called_once()
    assert response.status_code == 200
    data = response.get_json()
    assert data is not None
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert "timestamp" in data


def test_health_db_returns_503_on_database_error():
    """GET /api/health/db should return 503 without leaking connection details on error."""
    app = create_app(ConfiguredDbConfig)
    with patch(
        "app.routes.health.db.session.execute",
        side_effect=OperationalError("SELECT 1", {}, Exception("secret-password")),
    ), patch("app.routes.health.db.session.rollback") as mock_rollback:
        with app.test_client() as test_client:
            response = test_client.get("/api/health/db")

    mock_rollback.assert_called_once()
    assert response.status_code == 503
    data = response.get_json()
    assert data is not None
    assert data["status"] == "error"
    assert data["database"] == "disconnected"
    assert "secret-password" not in str(data)
