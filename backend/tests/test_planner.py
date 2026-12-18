"""Tests for Intelligent Study Planner APIs, prerequisite ordering, survival mode, and rescheduling."""

from datetime import date, timedelta
import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.prerequisite import TopicPrerequisite
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture()
def client():
    class PlannerTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    app = create_app(PlannerTestConfig)
    with app.app_context():
        db.create_all()
        alice = User(name="Alice", email="alice@example.com", password="Password123!")
        bob = User(name="Bob", email="bob@example.com", password="Password123!")
        db.session.add_all([alice, bob])
        db.session.flush()
        subj = Subject(user_id=alice.id, name="DBMS", subject_code="CS401")
        db.session.add(subj)
        db.session.flush()
        db.session.add(
            TopicPrerequisite(
                user_id=alice.id,
                subject_id=subj.id,
                prerequisite_topic="Functional Dependency",
                topic_name="BCNF",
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


def test_planner_generates_prerequisite_ordered_schedule_and_reschedules(client):
    """Planner respects prerequisites, completes tasks, reschedules, and isolates users."""
    _login(client, "alice@example.com")
    exam = (date.today() + timedelta(days=5)).isoformat()

    res = client.post(
        "/api/planner/plans",
        json={
            "title": "DBMS Midsem Plan",
            "exam_date": exam,
            "daily_hours": 2,
            "target_marks": 85,
            "subject_ids": [client.subject_id],
        },
        headers=_csrf(client),
    )
    assert res.status_code == 201
    plan = res.get_json()["plan"]
    assert plan["survival_mode"] is True  # <= 7 days activates survival mode
    assert len(plan["tasks"]) == 2

    names = [t["topic_name"] for t in plan["tasks"]]
    assert names.index("Functional Dependency") < names.index("BCNF")

    # Complete first task
    t1_id = plan["tasks"][0]["id"]
    upd = client.patch(
        f"/api/planner/tasks/{t1_id}",
        json={"status": "completed"},
        headers=_csrf(client),
    )
    assert upd.status_code == 200
    assert upd.get_json()["plan"]["completed_tasks"] == 1

    # Reschedule remaining tasks
    resched = client.post(
        f"/api/planner/plans/{plan['id']}/reschedule",
        headers=_csrf(client),
    )
    assert resched.status_code == 200

    # Isolation
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get("/api/planner/plans").get_json()["plans"] == []
    assert (
        client.patch(
            f"/api/planner/tasks/{t1_id}",
            json={"status": "completed"},
            headers=_csrf(client),
        ).status_code
        == 404
    )
