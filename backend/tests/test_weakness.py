"""Tests for Adaptive Weakness Detection & NetworkX Prerequisite Graph."""

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture()
def client():
    class WeaknessTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    app = create_app(WeaknessTestConfig)
    with app.app_context():
        db.create_all()
        alice = User(name="Alice", email="alice@example.com", password="Password123!")
        bob = User(name="Bob", email="bob@example.com", password="Password123!")
        db.session.add_all([alice, bob])
        db.session.flush()
        subj = Subject(user_id=alice.id, name="DBMS", subject_code="CS401")
        db.session.add(subj)
        db.session.flush()

        # Seed a failed quiz attempt on BCNF so BCNF is weak (0%)
        q = QuizQuestionBank(
            user_id=alice.id,
            subject_id=subj.id,
            topic_name="BCNF",
            difficulty="medium",
            question_text="What does BCNF require for every non-trivial FD?",
            options=["Superkey determinant", "Partial key", "Null key", "Foreign key"],
            correct_index=0,
            explanation="Every determinant must be a superkey.",
        )
        db.session.add(q)
        db.session.flush()
        attempt = QuizAttempt(
            user_id=alice.id,
            subject_id=subj.id,
            topic_name="BCNF",
            difficulty="medium",
            total_questions=1,
            correct_count=0,
            score_percent=0.0,
            status="submitted",
        )
        db.session.add(attempt)
        db.session.flush()
        db.session.add(
            QuizResponse(
                attempt_id=attempt.id,
                question_id=q.id,
                selected_index=1,
                is_correct=False,
            )
        )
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


def test_weakness_detects_weak_vs_untested_and_traverses_prerequisites(client):
    """Weakness engine must distinguish weak vs untested topics and flag weak/untested prerequisites."""
    _login(client, "alice@example.com")

    # Add prerequisite chain: Functional Dependency -> Attribute Closure -> Candidate Keys -> BCNF
    edges = [
        ("Functional Dependency", "Attribute Closure"),
        ("Attribute Closure", "Candidate Keys"),
        ("Candidate Keys", "BCNF"),
    ]
    for prereq, topic in edges:
        res = client.post(
            "/api/weakness/prerequisites",
            json={
                "subject_id": client.subject_id,
                "prerequisite_topic": prereq,
                "topic_name": topic,
            },
            headers=_csrf(client),
        )
        assert res.status_code == 201

    analysis = client.get(
        f"/api/weakness/subjects/{client.subject_id}/analysis"
    ).get_json()

    assert "BCNF" in analysis["weak_topics"]
    assert "Functional Dependency" in analysis["untested_topics"]
    assert "Candidate Keys" in analysis["untested_topics"]

    bcnf_diag = next(
        d for d in analysis["diagnostic_recommendations"] if d["weak_topic"] == "BCNF"
    )
    flagged_names = {p["topic_name"] for p in bcnf_diag["prerequisite_checks"]}
    assert flagged_names == {
        "Functional Dependency",
        "Attribute Closure",
        "Candidate Keys",
    }

    # Isolation
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert (
        client.get(f"/api/weakness/subjects/{client.subject_id}/analysis").status_code
        == 404
    )
