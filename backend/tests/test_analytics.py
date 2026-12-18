"""Tests for Performance Analytics Dashboard API."""

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture()
def client():
    class AnalyticsTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    app = create_app(AnalyticsTestConfig)
    with app.app_context():
        db.create_all()
        alice = User(name="Alice", email="alice@example.com", password="Password123!")
        db.session.add(alice)
        db.session.flush()
        db.session.add(Subject(user_id=alice.id, name="DBMS", subject_code="CS401"))
        db.session.commit()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def test_analytics_overview_requires_auth_and_returns_real_data(client):
    """GET /api/analytics/overview requires auth and returns non-fabricated metrics."""
    assert client.get("/api/analytics/overview").status_code == 401

    csrf = client.get("/api/auth/csrf-token").get_json()["csrf_token"]
    client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
        headers={"X-CSRFToken": csrf},
    )

    res = client.get("/api/analytics/overview")
    assert res.status_code == 200
    data = res.get_json()
    assert data["totals"]["subjects"] == 1
    assert data["totals"]["quizzes_completed"] == 0
    assert data["syllabus_coverage_avg"] is None
    assert data["plan_completion"]["percent"] is None
    assert data["weak_concepts"] == []
    assert data["strong_concepts"] == []
