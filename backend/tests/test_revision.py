"""Tests for Smart Revision System (SM-2 intervals, queue, flashcards, isolation)."""

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture()
def client():
    class RevisionTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    app = create_app(RevisionTestConfig)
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


def test_sm2_flashcard_queue_review_and_isolation(client):
    """Create flashcard, review with SM-2, verify schedule & history, and enforce isolation."""
    _login(client, "alice@example.com")

    c_res = client.post(
        "/api/revision/cards",
        json={
            "subject_id": client.subject_id,
            "topic_name": "BCNF",
            "front_prompt": "What is the BCNF condition?",
            "back_answer": "For every non-trivial FD X -> Y, X must be a superkey.",
        },
        headers=_csrf(client),
    )
    assert c_res.status_code == 201
    card_id = c_res.get_json()["card"]["id"]

    q1 = client.get("/api/revision/queue").get_json()
    assert len(q1["due_today"]) == 1

    # Review with quality=5 (Easy) -> moves to upcoming (interval >= 1)
    r1 = client.post(
        f"/api/revision/cards/{card_id}/review",
        json={"quality": 5},
        headers=_csrf(client),
    )
    assert r1.status_code == 200
    assert r1.get_json()["card"]["interval_days"] == 1
    assert r1.get_json()["card"]["repetitions"] == 1

    q2 = client.get("/api/revision/queue").get_json()
    assert len(q2["due_today"]) == 0
    assert len(q2["upcoming"]) == 1
    assert len(q2["history"]) == 1

    # Isolation
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get("/api/revision/queue").get_json()["total_cards"] == 0
    assert (
        client.post(
            f"/api/revision/cards/{card_id}/review",
            json={"quality": 4},
            headers=_csrf(client),
        ).status_code
        == 404
    )
