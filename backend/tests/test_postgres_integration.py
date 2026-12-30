"""Opt-in PostgreSQL migration, persistence and transaction verification.

Supply an empty, dedicated database whose name starts with study_pal_test_.
The suite never drops a database or resets an existing schema.
"""
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import date, datetime, timezone
from pathlib import Path
import threading

import pytest
from flask_migrate import downgrade, upgrade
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
    avatar_dir = tmp_path_factory.mktemp("postgres-avatars")

    class PostgresTestConfig(Config):
        TESTING = True
        SECRET_KEY = "isolated-postgres-test-secret"
        SQLALCHEMY_DATABASE_URI = url
        UPLOAD_FOLDER = str(upload_dir)
        AVATAR_UPLOAD_FOLDER = str(avatar_dir)
        RATELIMIT_ENABLED = False
        WTF_CSRF_ENABLED = True
        SESSION_COOKIE_SECURE = False

    app = create_app(PostgresTestConfig)
    with app.app_context():
        if inspect(db.engine).get_table_names():
            pytest.fail("Refusing to migrate a non-empty PostgreSQL integration database.")
        upgrade(directory=MIGRATIONS, revision="0c49e46262ce")
        now = datetime.now(timezone.utc)
        from werkzeug.security import generate_password_hash
        user_id = db.session.execute(text("""
            INSERT INTO users (name, email, password_hash, created_at, updated_at, default_daily_hours, default_quiz_difficulty, external_ai_consent)
            VALUES (:name, :email, :password_hash, :now, :now, 3.0, 'medium', false)
            RETURNING id
        """), dict(name="Migration Student", email="migration@example.test", password_hash=generate_password_hash("Password123!"), now=now)).scalar_one()
        subject = Subject(user_id=user_id, name="Database systems")
        db.session.add(subject)
        db.session.flush()
        plan_id = db.session.execute(text("""
            INSERT INTO study_plans (user_id,title,exam_date,daily_hours,subject_ids,survival_mode,created_at)
            VALUES (:user_id,'Existing plan',:exam,1,CAST(:subjects AS json),false,:now)
            RETURNING id
        """), dict(user_id=user_id, exam=date.today(), subjects=f"[{subject.id}]", now=now)).scalar_one()
        db.session.execute(text("""
            INSERT INTO study_plan_tasks (plan_id,subject_id,topic_name,scheduled_date,duration_hours,
              priority_score,priority_reason,status)
            VALUES (:plan_id,:subject_id,'Existing task',:today,1,1,'Preservation','completed')
        """), dict(plan_id=plan_id, subject_id=subject.id, today=date.today()))
        db.session.commit()
        app.test_ids = (user_id, subject.id, plan_id)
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
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "b5e9a3d2c4f8"
        migrated_user = db.session.get(User, user_id)
        assert migrated_user is not None
        assert migrated_user.email_verified is False
        assert migrated_user.verification_required is False
        assert migrated_user.avatar_filename is None
        assert migrated_user.avatar_updated_at is None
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


def test_mistake_notebook_postgres_schema_and_reversible_migration(postgres_app):
    user_id, subject_id, plan_id = postgres_app.test_ids
    with postgres_app.app_context():
        insp = inspect(db.engine)
        tables = set(insp.get_table_names())
        for tbl in ("mistake_records", "mistake_occurrences", "mistake_retry_sessions"):
            assert tbl in tables

        mr_uqs = {uq["name"] for uq in insp.get_unique_constraints("mistake_records")}
        assert "uq_mistake_user_subject_fp" in mr_uqs
        mo_uqs = {uq["name"] for uq in insp.get_unique_constraints("mistake_occurrences")}
        assert "uq_mistake_occ_attempt_type" in mo_uqs

        mr_fks = {fk["referred_table"] for fk in insp.get_foreign_keys("mistake_records")}
        assert {"users", "subjects", "quiz_question_bank", "revision_cards"}.issubset(mr_fks)

        mr_idx = {idx["name"] for idx in insp.get_indexes("mistake_records")}
        assert "ix_mistake_records_user_id" in mr_idx
        assert "ix_mistake_records_subject_id" in mr_idx
        assert "ix_mistake_records_fingerprint" in mr_idx
        assert "ix_mistake_records_status" in mr_idx

        # Downgrade ONLY on the disposable study_pal_test_* database
        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="2b8e4c7a9103")
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "2b8e4c7a9103"
        tables_after_down = set(inspect(db.engine).get_table_names())
        assert "mistake_records" not in tables_after_down
        assert "mistake_occurrences" not in tables_after_down
        assert "mistake_retry_sessions" not in tables_after_down
        # Pre-existing unrelated data survives downgrade
        assert (
            db.session.execute(
                text("SELECT email FROM users WHERE id = :id"), {"id": user_id}
            ).scalar_one()
            == "migration@example.test"
        )
        assert db.session.get(StudyPlan, plan_id).tasks[0].status == "completed"

        # Upgrade back to head (includes Phase 8C adaptive + Phase 8H auth + Phase 8J guest columns)
        db.session.remove()
        upgrade(directory=MIGRATIONS)
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "b5e9a3d2c4f8"
        tables_after_up = set(inspect(db.engine).get_table_names())
        assert "mistake_records" in tables_after_up
        assert "adaptive_sessions" in tables_after_up
        assert "adaptive_session_items" in tables_after_up
        assert "auth_sessions" in tables_after_up


def test_mistake_notebook_postgres_concurrency_and_cascade(postgres_app):
    from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession
    from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
    from app.models.revision import RevisionCard
    from app.services.mistake_service import (
        RetryAlreadySubmittedError,
        convert_mistake_to_flashcard,
        record_quiz_attempt_mistakes,
        start_retry_session,
        submit_retry_session,
    )

    user_id, _, _ = postgres_app.test_ids
    with postgres_app.app_context():
        subj = Subject(user_id=user_id, name="PG Concurrency Subject")
        db.session.add(subj)
        db.session.flush()
        subj_id = subj.id

        q = QuizQuestionBank(
            user_id=user_id,
            subject_id=subj_id,
            topic_name="Transactions",
            difficulty="medium",
            question_text="Which isolation level prevents dirty reads in PostgreSQL?",
            options=["Read Uncommitted", "Read Committed", "No Isolation", "Auto Dirty"],
            correct_index=1,
            explanation="PostgreSQL Read Committed prevents dirty reads.",
        )
        db.session.add(q)
        db.session.flush()

        attempt = QuizAttempt(
            user_id=user_id,
            subject_id=subj_id,
            topic_name="Transactions",
            difficulty="medium",
            total_questions=1,
            correct_count=0,
            score_percent=0.0,
            status="submitted",
            submitted_at=datetime.now(timezone.utc),
        )
        db.session.add(attempt)
        db.session.flush()
        db.session.add(
            QuizResponse(
                attempt_id=attempt.id,
                question_id=q.id,
                selected_index=0,
                is_correct=False,
            )
        )
        db.session.commit()
        attempt_id = attempt.id

    # 1. Concurrent identical mistake creation & duplicate quiz submission
    barrier1 = threading.Barrier(2)

    def worker_record():
        with postgres_app.app_context():
            try:
                att = db.session.get(QuizAttempt, attempt_id)
                barrier1.wait(timeout=5)
                record_quiz_attempt_mistakes(att)
                db.session.commit()
                return "ok"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: worker_record(), range(2)))
    assert results == ["ok", "ok"]

    with postgres_app.app_context():
        records = MistakeRecord.query.filter_by(user_id=user_id, subject_id=subj_id).all()
        assert len(records) == 1
        mistake_id = records[0].id
        assert records[0].mistake_count == 1
        assert MistakeOccurrence.query.filter_by(mistake_id=mistake_id).count() == 1

        # Create 1 retry session for duplicate submit race
        s_dup = start_retry_session(records[0])
        correct_slot_dup = next(
            o["slot"] for o in s_dup.shuffled_options if o["original_index"] == 1
        )
        db.session.commit()
        s_dup_id = s_dup.id

    # 2. Duplicate concurrent retry submission -> exactly 1 succeeds, 1 raises 409 error
    barrier2 = threading.Barrier(2)

    def worker_dup_submit():
        with postgres_app.app_context():
            try:
                sess = db.session.get(MistakeRetrySession, s_dup_id)
                barrier2.wait(timeout=5)
                submit_retry_session(sess, correct_slot_dup)
                db.session.commit()
                return "submitted"
            except RetryAlreadySubmittedError:
                db.session.rollback()
                return "already_submitted"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        dup_results = sorted(pool.map(lambda _: worker_dup_submit(), range(2)))
    assert dup_results == ["already_submitted", "submitted"]

    # 3. Concurrent flashcard conversion -> exactly 1 RevisionCard linked
    barrier3 = threading.Barrier(2)

    def worker_flashcard():
        with postgres_app.app_context():
            try:
                rec = db.session.get(MistakeRecord, mistake_id)
                barrier3.wait(timeout=5)
                card, created = convert_mistake_to_flashcard(rec)
                db.session.commit()
                return (card.id, created)
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        fc_results = list(pool.map(lambda _: worker_flashcard(), range(2)))
    assert fc_results[0][0] == fc_results[1][0]
    assert sorted(r[1] for r in fc_results) == [False, True]

    # 4. Concurrent 2 distinct correct retries -> resolved with zero lost updates
    with postgres_app.app_context():
        rec = db.session.get(MistakeRecord, mistake_id)
        rec.consecutive_correct_retries = 0
        rec.status = "unresolved"
        s1 = start_retry_session(rec)
        s2 = start_retry_session(rec)
        slot1 = next(o["slot"] for o in s1.shuffled_options if o["original_index"] == 1)
        slot2 = next(o["slot"] for o in s2.shuffled_options if o["original_index"] == 1)
        db.session.commit()
        pair = [(s1.id, slot1), (s2.id, slot2)]

    barrier4 = threading.Barrier(2)

    def worker_correct(item):
        sid, slot = item
        with postgres_app.app_context():
            try:
                sess = db.session.get(MistakeRetrySession, sid)
                barrier4.wait(timeout=5)
                submit_retry_session(sess, slot)
                db.session.commit()
                return "ok"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(worker_correct, pair)) == ["ok", "ok"]

    with postgres_app.app_context():
        rec = db.session.get(MistakeRecord, mistake_id)
        assert rec.consecutive_correct_retries == 2
        assert rec.status == "resolved"
        assert RevisionCard.query.filter_by(user_id=user_id, subject_id=subj_id).count() == 1

        # 5. Subject deletion cascades cleanly on PostgreSQL with zero orphans
        db.session.delete(db.session.get(Subject, subj_id))
        db.session.commit()
        assert MistakeRecord.query.filter_by(subject_id=subj_id).count() == 0
        assert MistakeOccurrence.query.filter_by(mistake_id=mistake_id).count() == 0
        assert MistakeRetrySession.query.filter_by(mistake_id=mistake_id).count() == 0


def test_postgres_avatar_concurrency_and_failure_preservation(postgres_app, tmp_path, monkeypatch):
    from io import BytesIO
    from PIL import Image
    from sqlalchemy.exc import SQLAlchemyError

    user_id, _, _ = postgres_app.test_ids
    avatar_dir = tmp_path / "pg_avatars"
    avatar_dir.mkdir(parents=True, exist_ok=True)
    postgres_app.config["AVATAR_UPLOAD_FOLDER"] = str(avatar_dir)

    def _make_png(color):
        buf = BytesIO()
        Image.new("RGB", (48, 48), color=color).save(buf, format="PNG")
        return buf.getvalue()

    def _make_authed_client():
        c = postgres_app.test_client()
        csrf = c.get("/api/auth/csrf-token").get_json()["csrf_token"]
        res = c.post(
            "/api/auth/login",
            json={"email": "migration@example.test", "password": "Password123!"},
            headers={"X-CSRFToken": csrf},
        )
        assert res.status_code == 200
        return c

    # 1. Simultaneous upload + upload via independent authenticated clients
    c1 = _make_authed_client()
    c2 = _make_authed_client()
    barrier = threading.Barrier(2)

    def _upload(client_obj, color):
        csrf = client_obj.get("/api/auth/csrf-token").get_json()["csrf_token"]
        barrier.wait(timeout=5)
        return client_obj.post(
            "/api/auth/avatar",
            data={"avatar": (BytesIO(_make_png(color)), "avatar.png")},
            content_type="multipart/form-data",
            headers={"X-CSRFToken": csrf},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda args: _upload(*args), [(c1, (10, 80, 200)), (c2, (200, 80, 10))]))
    assert statuses == [200, 200]

    with postgres_app.app_context():
        db.session.expire_all()
        u = db.session.get(User, user_id)
        active_file = u.avatar_filename
        assert active_file is not None
        files_on_disk = [p.name for p in avatar_dir.glob("avatar_*.webp")]
        assert files_on_disk == [active_file]

    # 2. Failed image processing preserves existing avatar
    csrf1 = c1.get("/api/auth/csrf-token").get_json()["csrf_token"]
    bad_img = c1.post(
        "/api/auth/avatar",
        data={"avatar": (BytesIO(b"\x89PNG\r\n\x1a\ncorrupt"), "bad.png")},
        content_type="multipart/form-data",
        headers={"X-CSRFToken": csrf1},
    )
    assert bad_img.status_code == 400
    assert [p.name for p in avatar_dir.glob("avatar_*.webp")] == [active_file]

    # 3. DB commit failure preserves existing avatar & cleans up staged file
    orig_commit = db.session.commit

    def _failing_commit():
        raise SQLAlchemyError("simulated pg commit failure")

    monkeypatch.setattr(db.session, "commit", _failing_commit)
    fail_res = c1.post(
        "/api/auth/avatar",
        data={"avatar": (BytesIO(_make_png((50, 200, 50))), "ok.png")},
        content_type="multipart/form-data",
        headers={"X-CSRFToken": csrf1},
    )
    monkeypatch.setattr(db.session, "commit", orig_commit)
    assert fail_res.status_code == 500
    assert [p.name for p in avatar_dir.glob("avatar_*.webp")] == [active_file]

    # 4. Simultaneous upload + removal leaves DB and filesystem consistent
    barrier2 = threading.Barrier(2)

    def _upload_race():
        csrf = c1.get("/api/auth/csrf-token").get_json()["csrf_token"]
        barrier2.wait(timeout=5)
        return c1.post(
            "/api/auth/avatar",
            data={"avatar": (BytesIO(_make_png((90, 90, 240))), "race.png")},
            content_type="multipart/form-data",
            headers={"X-CSRFToken": csrf},
        ).status_code

    def _remove_race():
        csrf = c2.get("/api/auth/csrf-token").get_json()["csrf_token"]
        barrier2.wait(timeout=5)
        return c2.delete("/api/auth/avatar", headers={"X-CSRFToken": csrf}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_up = pool.submit(_upload_race)
        f_del = pool.submit(_remove_race)
        assert [f_up.result(), f_del.result()] == [200, 200]

    with postgres_app.app_context():
        db.session.expire_all()
        u = db.session.get(User, user_id)
        files_on_disk = [p.name for p in avatar_dir.glob("avatar_*.webp")]
        if u.avatar_filename is None:
            assert files_on_disk == []
        else:
            assert files_on_disk == [u.avatar_filename]


def test_postgres_session_concurrency_and_migration(postgres_app):
    """Verify concurrent session revocation on PostgreSQL and 9c5e2b7f31a8 <-> 8b4d1f6a20c9 roundtrip."""
    from flask_migrate import downgrade, upgrade
    from sqlalchemy import inspect, text
    from app.models.auth_security import AuthSession

    email = "pg_session@example.test"
    with postgres_app.app_context():
        u = User(
            name="PG Session User",
            email=email,
            email_verified=True,
            verification_required=True,
        )
        u.set_password("StrongPass123!")
        db.session.add(u)
        db.session.commit()
        user_id = u.id

    c1 = postgres_app.test_client()
    c2 = postgres_app.test_client()

    def _login(client):
        csrf = client.get("/api/auth/csrf-token").get_json()["csrf_token"]
        res = client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPass123!"},
            headers={"X-CSRFToken": csrf},
        )
        assert res.status_code == 200
        return client.get("/api/auth/csrf-token").get_json()["csrf_token"]

    csrf1 = _login(c1)
    _login(c2)

    sessions = c1.get("/api/auth/sessions").get_json()["sessions"]
    target_sid = next(s["id"] for s in sessions if not s["is_current"])

    def _revoke_worker():
        worker = postgres_app.test_client()
        with worker.session_transaction() as sess:
            with c1.session_transaction() as src_sess:
                for k, v in src_sess.items():
                    sess[k] = v
        csrf_w = worker.get("/api/auth/csrf-token").get_json()["csrf_token"]
        return worker.post(
            f"/api/auth/sessions/{target_sid}/revoke",
            headers={"X-CSRFToken": csrf_w},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_revoke_worker)
        f2 = pool.submit(_revoke_worker)
        assert sorted([f1.result(), f2.result()]) == [200, 200]

    assert c2.get("/api/auth/me").status_code == 401
    assert c1.get("/api/auth/me").status_code == 200

    with postgres_app.app_context():
        db.session.expire_all()
        row = AuthSession.query.filter_by(public_id=target_sid, user_id=user_id).first()
        assert row is not None and row.revoked_at is not None

        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="8b4d1f6a20c9")
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "8b4d1f6a20c9"
        assert "auth_sessions" not in set(inspect(db.engine).get_table_names())

        upgrade(directory=MIGRATIONS, revision="9c5e2b7f31a8")
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "9c5e2b7f31a8"
        assert "auth_sessions" in set(inspect(db.engine).get_table_names())
        upgrade(directory=MIGRATIONS)
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "b5e9a3d2c4f8"


def test_postgres_account_export_and_deletion_isolation(postgres_app):
    """Verify ZIP data export and permanent account deletion isolation on PostgreSQL 17."""
    import io
    import json
    import zipfile
    from app.models.document import StudyDocument

    def _seed_pg_user(email, name):
        with postgres_app.app_context():
            u = User(name=name, email=email, email_verified=True, verification_required=True)
            u.set_password("StrongPass123!")
            db.session.add(u)
            db.session.flush()
            s = Subject(user_id=u.id, name=f"{name} Course")
            db.session.add(s)
            db.session.commit()
            uid, sid = u.id, s.id

        c = postgres_app.test_client()
        csrf = c.get("/api/auth/csrf-token").get_json()["csrf_token"]
        assert c.post("/api/auth/login", json={"email": email, "password": "StrongPass123!"}, headers={"X-CSRFToken": csrf}).status_code == 200
        csrf2 = c.get("/api/auth/csrf-token").get_json()["csrf_token"]
        pdf_bytes = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        up = c.post(
            "/api/documents",
            data={"file": (io.BytesIO(pdf_bytes), f"{name.lower()}.pdf"), "subject_id": str(sid), "category": "notes"},
            content_type="multipart/form-data",
            headers={"X-CSRFToken": csrf2},
        )
        assert up.status_code == 201
        return uid, sid, c

    a_id, _, a_client = _seed_pg_user("pg_alice@example.test", "Alice")
    b_id, _, b_client = _seed_pg_user("pg_bob@example.test", "Bob")

    csrf_a = a_client.get("/api/auth/csrf-token").get_json()["csrf_token"]
    exp = a_client.post("/api/auth/account/export", json={"password": "StrongPass123!"}, headers={"X-CSRFToken": csrf_a})
    assert exp.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(exp.data))
    manifest = json.loads(zf.read("manifest.json"))
    assert manifest["user_id"] == a_id
    assert "bob" not in zf.read("subjects.json").decode("utf-8").lower()

    csrf_del = a_client.get("/api/auth/csrf-token").get_json()["csrf_token"]
    del_res = a_client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "DELETE", "password": "StrongPass123!"},
        headers={"X-CSRFToken": csrf_del},
    )
    assert del_res.status_code == 200
    assert a_client.get("/api/auth/me").status_code == 401
    assert b_client.get("/api/auth/me").status_code == 200

    with postgres_app.app_context():
        assert db.session.get(User, a_id) is None
        assert Subject.query.filter_by(user_id=a_id).count() == 0
        assert StudyDocument.query.filter_by(user_id=a_id).count() == 0
        assert db.session.get(User, b_id) is not None
        assert Subject.query.filter_by(user_id=b_id).count() == 1
        assert StudyDocument.query.filter_by(user_id=b_id).count() == 1


def test_postgres_guest_demo_migration_and_isolation(postgres_app):
    """Verify Phase 8J guest schema, reversible migration, seeding, and cleanup on PostgreSQL 17."""
    from app.models.document import StudyDocument
    from app.services.guest_cleanup_service import cleanup_guest_user

    user_id, _, _ = postgres_app.test_ids

    with postgres_app.app_context():
        insp = inspect(db.engine)
        cols = {c["name"] for c in insp.get_columns("users")}
        assert {"is_guest", "guest_expires_at"}.issubset(cols)
        idx_names = {idx["name"] for idx in insp.get_indexes("users")}
        assert "ix_users_is_guest" in idx_names
        assert "ix_users_guest_expires_at" in idx_names

        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="9c5e2b7f31a8")
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "9c5e2b7f31a8"
        cols_down = {c["name"] for c in inspect(db.engine).get_columns("users")}
        assert "is_guest" not in cols_down
        assert "guest_expires_at" not in cols_down

        upgrade(directory=MIGRATIONS)
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "b5e9a3d2c4f8"

    c_guest = postgres_app.test_client()
    csrf = c_guest.get("/api/auth/csrf-token").get_json()["csrf_token"]
    start_res = c_guest.post("/api/guest/start", headers={"X-CSRFToken": csrf})
    assert start_res.status_code == 201
    guest_id = start_res.get_json()["user"]["id"]
    assert guest_id != user_id
    assert len(c_guest.get("/api/subjects").get_json()["subjects"]) == 3

    with postgres_app.app_context():
        assert cleanup_guest_user(guest_id) is True
        assert db.session.get(User, guest_id) is None
        assert db.session.get(User, user_id) is not None
        assert StudyDocument.query.filter_by(user_id=guest_id).count() == 0


def test_postgres_email_budget_and_pending_registration_concurrency(postgres_app):
    """Verify Phase 8N.2 reversible migration, concurrent signup race, and atomic budget on PG17."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone
    from app.models.auth_security import EmailDailyBudget, PendingRegistration

    with postgres_app.app_context():
        insp = inspect(db.engine)
        assert "email_daily_budgets" in set(insp.get_table_names())
        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="a4d8f2c1b9e7")
        assert "email_daily_budgets" not in set(inspect(db.engine).get_table_names())
        upgrade(directory=MIGRATIONS)
        assert db.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "b5e9a3d2c4f8"

    def do_reg(_i):
        c = postgres_app.test_client()
        tok = c.get("/api/auth/csrf-token").get_json()["csrf_token"]
        return c.post(
            "/api/auth/register",
            json={"name": "PG Race", "email": "pg.race@example.com", "password": "StrongPass!2026"},
            headers={"X-CSRFToken": tok},
        ).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(do_reg, range(5)))

    assert all(s in {202, 429} for s in statuses), f"Unexpected PG17 statuses: {statuses}"
    with postgres_app.app_context():
        assert PendingRegistration.query.filter_by(email="pg.race@example.com").count() == 1
        row = EmailDailyBudget.query.filter_by(budget_date=datetime.now(timezone.utc).date()).first()
        assert row is not None
        assert row.signup_sent >= 1


