"""Tests for the health check API endpoint."""

import pytest
from app import create_app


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
