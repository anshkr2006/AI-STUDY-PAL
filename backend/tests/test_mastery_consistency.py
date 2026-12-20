"""Regression tests ensuring Dashboard and Weakness Detection share one mastery rule."""

from datetime import datetime, timezone

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.quiz import QuizAttempt
from app.models.subject import Subject
from app.models.user import User
from app.services.weakness_engine import (
    MIN_QUESTIONS_FOR_STRONG,
    classify_mastery_status,
    compute_topic_mastery_and_weaknesses,
)


@pytest.fixture()
def mastery_client():
    class MasteryTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-mastery-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False

    app = create_app(MasteryTestConfig)
    with app.app_context():
        db.create_all()
        user = User(name="Student", email="student@example.test", password="Password123!")
        db.session.add(user)
        db.session.flush()
        subj = Subject(user_id=user.id, name="DECA", subject_code="ECL255")
        db.session.add(subj)
        db.session.flush()

        # 1/1 = 100% -> Developing in BOTH Dashboard and Weakness Detection
        db.session.add(
            QuizAttempt(
                user_id=user.id,
                subject_id=subj.id,
                topic_name="RAM - Static and Dynamic",
                difficulty="medium",
                total_questions=1,
                correct_count=1,
                score_percent=100.0,
                status="submitted",
                submitted_at=datetime.now(timezone.utc),
            )
        )
        # 3/3 = 100% -> Strong in BOTH
        db.session.add(
            QuizAttempt(
                user_id=user.id,
                subject_id=subj.id,
                topic_name="Gray Code",
                difficulty="medium",
                total_questions=3,
                correct_count=3,
                score_percent=100.0,
                status="submitted",
                submitted_at=datetime.now(timezone.utc),
            )
        )
        # 1/3 = 33.3% -> Weak in BOTH
        db.session.add(
            QuizAttempt(
                user_id=user.id,
                subject_id=subj.id,
                topic_name="K-Maps",
                difficulty="easy",
                total_questions=3,
                correct_count=1,
                score_percent=33.3,
                status="submitted",
                submitted_at=datetime.now(timezone.utc),
            )
        )
        db.session.commit()

        with app.test_client() as client:
            resp = client.post(
                "/api/auth/login",
                json={"email": "student@example.test", "password": "Password123!"},
            )
            assert resp.status_code == 200
            yield client

        db.session.remove()
        db.drop_all()


def test_classify_mastery_status_thresholds():
    assert MIN_QUESTIONS_FOR_STRONG == 3
    assert classify_mastery_status(0.0, 0) == "untested"
    assert classify_mastery_status(0.0, 1) == "weak"
    assert classify_mastery_status(59.9, 5) == "weak"
    assert classify_mastery_status(60.0, 1) == "developing"
    assert classify_mastery_status(100.0, 1) == "developing"
    assert classify_mastery_status(100.0, 2) == "developing"
    assert classify_mastery_status(79.9, 10) == "developing"
    assert classify_mastery_status(80.0, 3) == "strong"
    assert classify_mastery_status(100.0, 3) == "strong"


def test_dashboard_and_weakness_agree_for_single_perfect_question(mastery_client):
    overview = mastery_client.get("/api/analytics/overview").get_json()
    weak_names = {c["topic_name"] for c in overview["weak_concepts"]}
    dev_names = {c["topic_name"] for c in overview["developing_concepts"]}
    strong_names = {c["topic_name"] for c in overview["strong_concepts"]}

    assert "RAM - Static and Dynamic" in dev_names
    assert "RAM - Static and Dynamic" not in strong_names
    assert "Gray Code" in strong_names
    assert "K-Maps" in weak_names
    assert overview["mastery_rule"]["min_questions_for_strong"] == 3

    engine_out = compute_topic_mastery_and_weaknesses(
        known_topics=["RAM - Static and Dynamic", "Gray Code", "K-Maps"],
        submitted_attempts=[
            {"topic_name": "RAM - Static and Dynamic", "total_questions": 1, "correct_count": 1, "score_percent": 100.0},
            {"topic_name": "Gray Code", "total_questions": 3, "correct_count": 3, "score_percent": 100.0},
            {"topic_name": "K-Maps", "total_questions": 3, "correct_count": 1, "score_percent": 33.3},
        ],
        prerequisite_edges=[],
    )
    by_topic = {p["topic_name"]: p["status"] for p in engine_out["topics"]}
    assert by_topic["RAM - Static and Dynamic"] == "developing"
    assert by_topic["Gray Code"] == "strong"
    assert by_topic["K-Maps"] == "weak"
