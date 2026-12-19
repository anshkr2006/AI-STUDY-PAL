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


def test_cross_subject_metrics_preserve_mastery_coverage_and_plan_completion(client):
    from datetime import date
    from app.models.document import StudyDocument
    from app.models.planner import StudyPlan, StudyPlanTask
    from app.models.quiz import QuizAttempt
    from app.models.syllabus_analysis import SyllabusAnalysis

    alice = User.query.filter_by(email="alice@example.com").first()
    first = Subject.query.filter_by(user_id=alice.id).first()
    second = Subject(user_id=alice.id, name="Networks")
    bob = User(name="Bob", email="bob@example.com", password="Password123!")
    db.session.add_all([second, bob])
    db.session.flush()
    other = Subject(user_id=bob.id, name="Other")
    db.session.add(other)
    db.session.flush()
    for subject, correct, total in [(first, 1, 10), (second, 9, 10), (other, 10, 10)]:
        db.session.add(QuizAttempt(user_id=subject.user_id, subject_id=subject.id,
            topic_name="Architecture", status="submitted", correct_count=correct,
            total_questions=total, score_percent=100 * correct / total))
    db.session.add(QuizAttempt(user_id=alice.id, subject_id=first.id,
        topic_name="Untested", status="submitted", total_questions=0))
    for subject, coverage in [(first, 30), (second, 90)]:
        doc = StudyDocument(user_id=alice.id, subject_id=subject.id, title="Syllabus",
            category="syllabus", original_filename="test.pdf",
            stored_filename=f"test-{subject.id}.pdf", file_size=100)
        db.session.add(doc)
        db.session.flush()
        db.session.add(SyllabusAnalysis(user_id=alice.id, subject_id=subject.id,
            syllabus_document_id=doc.id, overall_coverage=coverage))
    plan = StudyPlan(user_id=alice.id, title="Test", exam_date=date.today(),
                     daily_hours=1, subject_ids=[first.id, second.id])
    db.session.add(plan)
    db.session.flush()
    for status, scheduled in [("completed", date.today()), ("pending", date.today()), ("unscheduled", None)]:
        db.session.add(StudyPlanTask(plan_id=plan.id, subject_id=first.id,
            topic_name=status, scheduled_date=scheduled, status=status,
            duration_hours=1, priority_reason="test"))
    db.session.commit()
    csrf = client.get("/api/auth/csrf-token").get_json()["csrf_token"]
    assert client.post("/api/auth/login", json={"email": alice.email, "password": "Password123!"},
                       headers={"X-CSRFToken": csrf}).status_code == 200
    data = client.get("/api/analytics/overview").get_json()
    assert [(c["subject_id"], c["accuracy_percent"]) for c in data["weak_concepts"]] == [(first.id, 10)]
    assert [(c["subject_id"], c["accuracy_percent"]) for c in data["strong_concepts"]] == [(second.id, 90)]
    assert data["syllabus_coverage_avg"] == 60
    progress = {s["id"]: s for s in data["subject_progress"]}
    assert progress[first.id]["quiz_accuracy"] == 10
    assert progress[second.id]["quiz_accuracy"] == 90
    assert data["plan_completion"] == {"completed_tasks": 1, "total_tasks": 3, "percent": 33.3}
    assert data["recommended_next_task"]["type"] == "planner"
    history = client.get("/api/quizzes/attempts").get_json()["topic_accuracy"]
    scores = {t["subject_id"]: t["accuracy_percent"] for t in history if t["topic_name"] == "Architecture"}
    assert scores == {first.id: 10, second.id: 90}
