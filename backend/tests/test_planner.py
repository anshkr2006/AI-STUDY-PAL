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


@pytest.mark.parametrize("survival,days", [(False, 8), (True, 2)])
def test_capacity_never_overloads_final_day(survival, days):
    from app.services.planner_engine import generate_study_schedule
    start = date(2026, 1, 1)
    tasks, _ = generate_study_schedule(
        start, start + timedelta(days=days - 1), 0.5,
        [{"subject_id": 1, "topic_name": str(n)} for n in range(12)],
        [], set(), survival, include_exam_day=True,
    )
    assert len(tasks) == 12
    assert sum(t["status"] == "unscheduled" for t in tasks) == 12 - days
    for day in range(days):
        assert sum(t["duration_hours"] for t in tasks
                   if t["scheduled_date"] == start + timedelta(days=day)) <= 0.5


def test_reschedule_keeps_completed_and_reports_expired_and_cycles(client):
    from app.models.planner import StudyPlan
    _login(client, "alice@example.com")
    res = client.post("/api/planner/plans", json={
        "exam_date": date.today().isoformat(), "daily_hours": 0.5,
        "subject_ids": [client.subject_id],
    }, headers=_csrf(client))
    assert res.status_code == 201
    plan = res.get_json()["plan"]
    assert plan["required_additional_hours"] == 0.5
    assert plan["unscheduled_topics"][0]["topic_name"] == "BCNF"
    first = next(t for t in plan["tasks"] if t["status"] == "pending")
    assert client.patch(f"/api/planner/tasks/{first['id']}", json={"status": "completed"},
                        headers=_csrf(client)).status_code == 200
    saved = db.session.get(StudyPlan, plan["id"])
    saved.exam_date = date.today() - timedelta(days=1)
    db.session.commit()
    response = client.post(f"/api/planner/plans/{plan['id']}/reschedule", headers=_csrf(client))
    assert response.status_code == 200
    updated = response.get_json()["plan"]
    assert updated["completed_tasks"] == 1
    assert updated["unscheduled_topics"][0]["scheduled_date"] is None


def test_prerequisite_cycles_and_occupied_capacity():
    from app.services.planner_engine import allocate_tasks
    today = date(2026, 1, 1)
    tasks = [{"subject_id": 1, "topic_name": name, "duration_hours": 1,
              "priority_score": priority} for name, priority in [("A", 1), ("B", 5), ("C", 9)]]
    edges = [{"subject_id": 1, "prerequisite_topic": "A", "topic_name": "B"},
             {"subject_id": 1, "prerequisite_topic": "B", "topic_name": "C"}]
    result = allocate_tasks(today, today + timedelta(days=2), 1, tasks, edges, {today: 1})
    assert [t["topic_name"] for t in result] == ["A", "B", "C"]
    assert result[0]["scheduled_date"] == today + timedelta(days=1)
    assert result[1]["scheduled_date"] == today + timedelta(days=2)
    assert result[2]["status"] == "unscheduled"
    edges.append({"subject_id": 1, "prerequisite_topic": "B", "topic_name": "A"})
    assert all(t["status"] == "unscheduled" for t in
               allocate_tasks(today, today + timedelta(days=2), 1, tasks, edges))


def test_reschedule_persists_same_day_prerequisite_order(client):
    from app.models.planner import StudyPlan, StudyPlanTask
    _login(client, "alice@example.com")
    user = User.query.filter_by(email="alice@example.com").first()
    plan = StudyPlan(user_id=user.id, title="Older plan", exam_date=date.today(),
                     daily_hours=2, subject_ids=[client.subject_id])
    db.session.add(plan)
    db.session.flush()
    for topic, priority in [("BCNF", 9), ("Functional Dependency", 1)]:
        db.session.add(StudyPlanTask(plan_id=plan.id, subject_id=client.subject_id,
            topic_name=topic, scheduled_date=date.today(), duration_hours=1,
            priority_score=priority, priority_reason="test"))
    db.session.commit()
    response = client.post(f"/api/planner/plans/{plan.id}/reschedule", headers=_csrf(client))
    assert response.status_code == 200
    expected = ["Functional Dependency", "BCNF"]
    assert [t["topic_name"] for t in response.get_json()["plan"]["tasks"]] == expected
    saved = client.get("/api/planner/plans").get_json()["plans"][0]
    assert [t["topic_name"] for t in saved["tasks"]] == expected


def test_allocator_uses_remaining_capacity_and_exact_fractional_hours():
    from app.services.planner_engine import allocate_tasks
    today = date(2026, 1, 1)
    tasks = [{"subject_id": 1, "topic_name": name, "duration_hours": duration,
              "priority_score": score} for name, duration, score in [
                  ("A", 0.505, 3), ("B", 0.6, 2), ("C", 0.495, 1)]]
    result = allocate_tasks(today, today, 1, tasks, [])
    assert [t["status"] for t in result] == ["pending", "unscheduled", "pending"]
    assert sum(t["duration_hours"] for t in result if t["scheduled_date"]) == 1
