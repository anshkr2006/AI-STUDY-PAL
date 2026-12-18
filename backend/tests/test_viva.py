"""Tests for AI Viva Simulator APIs, adaptive follow-ups, and isolation."""

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture()
def client():
    class VivaTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    app = create_app(VivaTestConfig)
    with app.app_context():
        db.create_all()
        alice = User(name="Alice", email="alice@example.com", password="Password123!")
        bob = User(name="Bob", email="bob@example.com", password="Password123!")
        db.session.add_all([alice, bob])
        db.session.flush()
        subj = Subject(user_id=alice.id, name="DBMS", subject_code="CS401")
        db.session.add(subj)
        db.session.commit()
        with app.test_client() as test_client:
            test_client.subject_id = subj.id
            yield test_client
        db.session.remove()
        db.drop_all()


def _csrf(client):
    return {"X-CSRFToken": client.get("/api/auth/csrf-token").get_json()["csrf_token"]}


def _login(client, email):
    assert (
        client.post(
            "/api/auth/login",
            json={"email": email, "password": "Password123!"},
            headers=_csrf(client),
        ).status_code
        == 200
    )


def test_viva_session_turns_evaluation_and_isolation(client):
    """Start viva, answer turns one-at-a-time, complete session, and enforce isolation."""
    _login(client, "alice@example.com")

    start_res = client.post(
        "/api/viva/sessions",
        json={
            "subject_id": client.subject_id,
            "topic_name": "Normalization",
            "difficulty": "medium",
        },
        headers=_csrf(client),
    )
    assert start_res.status_code == 201
    session = start_res.get_json()["session"]
    assert session["status"] == "in_progress"
    assert len(session["turns"]) == 1
    assert session["turns"][0]["reference_answer"] is None  # hidden before answer

    # Answer turn 1
    ans_res = client.post(
        f"/api/viva/sessions/{session['id']}/answer",
        json={
            "answer": "Normalization is the process of organizing database tables to reduce redundancy and dependency anomalies."
        },
        headers=_csrf(client),
    )
    assert ans_res.status_code == 200
    updated = ans_res.get_json()["session"]
    assert updated["turns"][0]["score"] is not None
    assert updated["turns"][0]["reference_answer"] is not None
    assert len(updated["turns"]) == 2

    # Finish early
    done_res = client.post(
        f"/api/viva/sessions/{session['id']}/complete",
        headers=_csrf(client),
    )
    assert done_res.status_code == 200
    assert done_res.get_json()["session"]["status"] == "completed"

    # Isolation
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get("/api/viva/sessions").get_json()["sessions"] == []
    assert (
        client.post(
            f"/api/viva/sessions/{session['id']}/complete",
            headers=_csrf(client),
        ).status_code
        == 404
    )
