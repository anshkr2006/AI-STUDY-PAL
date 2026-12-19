"""Opt-in PostgreSQL migration, persistence and transaction verification.

Supply an empty, dedicated database whose name starts with study_pal_test_.
The suite never drops a database or resets an existing schema.
"""
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from flask_migrate import upgrade
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, OperationalError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.prerequisite import TopicPrerequisite
from app.models.subject import Subject
from app.models.user import User

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")


@pytest.fixture(scope="module")
def postgres_app(tmp_path_factory):
    url = os.environ.get("STUDY_PAL_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set STUDY_PAL_TEST_POSTGRES_URL to an empty dedicated PostgreSQL test database.")
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql" or not (parsed.database or "").startswith("study_pal_test_"):
        pytest.fail("PostgreSQL integration requires a dedicated study_pal_test_ database.")
    upload_dir = tmp_path_factory.mktemp("postgres-uploads")

    class PostgresTestConfig(Config):
        TESTING = True
        SECRET_KEY = "isolated-postgres-test-secret"
        SQLALCHEMY_DATABASE_URI = url
        UPLOAD_FOLDER = str(upload_dir)
        RATELIMIT_ENABLED = False
        WTF_CSRF_ENABLED = True
        SESSION_COOKIE_SECURE = False

    app = create_app(PostgresTestConfig)
    with app.app_context():
        if inspect(db.engine).get_table_names():
            pytest.fail("Refusing to migrate a non-empty PostgreSQL integration database.")
        upgrade(directory=MIGRATIONS, revision="0c49e46262ce")
        now = datetime.now(timezone.utc)
        user = User(name="Migration Student", email="migration@example.test", password="Password123!")
        db.session.add(user)
        db.session.flush()
        subject = Subject(user_id=user.id, name="Database systems")
        db.session.add(subject)
        db.session.flush()
        plan_id = db.session.execute(text("""
            INSERT INTO study_plans (user_id,title,exam_date,daily_hours,subject_ids,survival_mode,created_at)
            VALUES (:user_id,'Existing plan',:exam,1,CAST(:subjects AS json),false,:now)
            RETURNING id
        """), dict(user_id=user.id, exam=date.today(), subjects=f"[{subject.id}]", now=now)).scalar_one()
        db.session.execute(text("""
            INSERT INTO study_plan_tasks (plan_id,subject_id,topic_name,scheduled_date,duration_hours,
              priority_score,priority_reason,status)
            VALUES (:plan_id,:subject_id,'Existing task',:today,1,1,'Preservation','completed')
        """), dict(plan_id=plan_id, subject_id=subject.id, today=date.today()))
        db.session.commit()
        app.test_ids = (user.id, subject.id, plan_id)
        db.session.remove()
        upgrade(directory=MIGRATIONS)
        app.test_engine = db.engine
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_migration_preserves_records_and_planner_api(postgres_app):
    user_id, subject_id, plan_id = postgres_app.test_ids
    with postgres_app.app_context():
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "15a7c9e2b401"
        existing = db.session.get(StudyPlan, plan_id)
        assert existing.user_id == user_id
        assert existing.tasks[0].topic_name == "Existing task"
        assert existing.tasks[0].status == "completed"
        assert existing.tasks[0].scheduled_date == date.today()
        assert existing.tasks[0].schedule_order is None
        db.session.add(TopicPrerequisite(user_id=user_id, subject_id=subject_id,
                                         prerequisite_topic="Basics", topic_name="Advanced"))
        db.session.commit()
    with postgres_app.test_client() as client:
        def csrf():
            return {"X-CSRFToken": client.get("/api/auth/csrf-token").get_json()["csrf_token"]}
        assert client.post("/api/auth/login", json={"email": "migration@example.test",
            "password": "Password123!"}, headers=csrf()).status_code == 200
        response = client.post("/api/planner/plans", json={"exam_date": date.today().isoformat(),
            "daily_hours": 0.5, "subject_ids": [subject_id]}, headers=csrf())
        assert response.status_code == 201
        plan = response.get_json()["plan"]
        assert len(plan["tasks"]) == 2
        assert plan["required_additional_hours"] == 0.5
        assert plan["unscheduled_topics"][0]["scheduled_date"] is None
        assert plan["unscheduled_topics"][0]["topic_name"] == "Advanced"
        saved = next(p for p in client.get("/api/planner/plans").get_json()["plans"] if p["id"] == plan["id"])
        assert saved["tasks"] == plan["tasks"]
        assert client.post(f"/api/planner/plans/{plan['id']}/reschedule", headers=csrf()).status_code == 200
        with postgres_app.app_context():
            assert db.session.get(StudyPlan, plan_id).tasks[0].status == "completed"


def test_postgres_transaction_rollback_and_subject_row_lock(postgres_app):
    user_id, subject_id, _ = postgres_app.test_ids
    with postgres_app.app_context():
        original_name = db.session.get(Subject, subject_id).name
        db.session.rollback()
        with db.engine.connect() as first, db.engine.connect() as second:
            transaction = first.begin()
            first.execute(text("SELECT id FROM subjects WHERE id=:id FOR UPDATE"), {"id": subject_id})
            first.execute(text("UPDATE subjects SET name='uncommitted' WHERE id=:id"), {"id": subject_id})
            assert second.execute(text("SELECT name FROM subjects WHERE id=:id"), {"id": subject_id}).scalar_one() == original_name
            second.rollback()
            second.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with pytest.raises(OperationalError) as error:
                second.execute(text("SELECT id FROM subjects WHERE id=:id FOR UPDATE"), {"id": subject_id})
            assert error.value.orig.sqlstate == "55P03"
            second.rollback()
            transaction.rollback()
            assert second.execute(text("SELECT id FROM subjects WHERE id=:id FOR UPDATE"), {"id": subject_id}).scalar_one() == subject_id
            second.rollback()
        db.session.add(User(name="Duplicate", email="migration@example.test", password="Password123!"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        assert db.session.get(Subject, subject_id).name == original_name
        assert db.session.get(User, user_id).email == "migration@example.test"


def test_document_delete_waits_for_postgres_subject_lock(postgres_app):
    import io
    import pymupdf
    user_id, subject_id, _ = postgres_app.test_ids
    with postgres_app.test_client() as client:
        def csrf():
            return {"X-CSRFToken": client.get("/api/auth/csrf-token").get_json()["csrf_token"]}
        client.post("/api/auth/login", json={"email": "migration@example.test",
                    "password": "Password123!"}, headers=csrf())
        pdf = pymupdf.open()
        pdf.new_page().insert_text((72, 72), "Synthetic database notes.")
        contents = pdf.tobytes()
        pdf.close()
        response = client.post("/api/documents", data={"file": (io.BytesIO(contents), "notes.pdf"),
            "subject_id": str(subject_id), "category": "notes"}, headers=csrf())
        assert response.status_code == 201
        document_id = response.get_json()["document"]["id"]
        headers = csrf()
        cookies = client.get_cookie(postgres_app.config["SESSION_COOKIE_NAME"])
        with postgres_app.test_engine.connect() as connection:
            lock = connection.begin()
            connection.execute(text("SELECT id FROM subjects WHERE id=:id FOR UPDATE"), {"id": subject_id})
            def delete():
                with postgres_app.test_client() as worker:
                    worker.set_cookie(postgres_app.config["SESSION_COOKIE_NAME"], cookies.value)
                    return worker.delete(f"/api/documents/{document_id}", headers=headers).status_code
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(delete)
                try:
                    with pytest.raises(TimeoutError):
                        future.result(timeout=0.3)
                finally:
                    lock.rollback()
                assert future.result(timeout=5) == 200
        assert client.get(f"/api/documents/{document_id}").status_code == 404
        assert not list(Path(postgres_app.config["UPLOAD_FOLDER"]).rglob("*.pdf"))
