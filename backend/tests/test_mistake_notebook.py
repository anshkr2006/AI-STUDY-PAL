"""Comprehensive backend tests for Phase 8B Intelligent Mistake Notebook."""

from __future__ import annotations

import os
import tempfile

from flask_migrate import downgrade, upgrade
import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.mistake import MistakeOccurrence, MistakeRecord
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.user import User
from app.services.mistake_service import (
    backfill_historical_mistakes,
    compute_question_fingerprint,
)


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-mistake-notebook-secret"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


def _csrf(client):
    return client.get("/api/auth/csrf-token").get_json()["csrf_token"]


def _register_and_login(client, email, name="Student", password="Password123!"):
    token = _csrf(client)
    r = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 201
    token = _csrf(client)
    r = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 200
    return _csrf(client)


def _create_subject(client, token, name="Digital Electronics"):
    r = client.post(
        "/api/subjects",
        json={"name": name, "subject_code": "ECL-201"},
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 201
    return r.get_json()["subject"]["id"]


def _add_question(client, token, subject_id, topic="RAM", q_text="Which memory requires periodic refreshing?", options=None, correct_index=1, explanation="DRAM uses leaking capacitors."):
    opts = options or ["SRAM", "DRAM", "ROM", "Cache"]
    r = client.post(
        "/api/quizzes/questions",
        json={
            "subject_id": subject_id,
            "topic_name": topic,
            "difficulty": "medium",
            "question_text": q_text,
            "options": opts,
            "correct_index": correct_index,
            "explanation": explanation,
            "source_reference": {"document_title": "DECA Notes", "page_number": 1},
        },
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 201
    return r.get_json()["question"]["id"]


def _start_and_submit(client, token, subject_id, topic, answers_map, count=2):
    start = client.post(
        "/api/quizzes/start",
        json={"subject_id": subject_id, "topic_name": topic, "question_count": count},
        headers={"X-CSRFToken": token},
    )
    assert start.status_code == 201
    attempt_id = start.get_json()["attempt"]["id"]
    submit = client.post(
        f"/api/quizzes/attempts/{attempt_id}/submit",
        json={"answers": answers_map, "duration_seconds": 30},
        headers={"X-CSRFToken": token},
    )
    return attempt_id, submit


def test_fingerprint_preserves_negation_numbers_and_operators():
    fp_pos = compute_question_fingerprint(
        subject_id=1,
        canonical_topic="RAM",
        question_text="Which memory requires periodic refresh?",
        correct_answer_text="DRAM",
    )
    fp_neg = compute_question_fingerprint(
        subject_id=1,
        canonical_topic="RAM",
        question_text="Which memory does NOT require periodic refresh?",
        correct_answer_text="DRAM",
    )
    fp_ws = compute_question_fingerprint(
        subject_id=1,
        canonical_topic="ram",
        question_text="  which memory   requires periodic refresh  ",
        correct_answer_text="dram",
    )
    fp_math_a = compute_question_fingerprint(
        subject_id=1, canonical_topic="Adder", question_text="Compute 2 + 3 =", correct_answer_text="5"
    )
    fp_math_b = compute_question_fingerprint(
        subject_id=1, canonical_topic="Adder", question_text="Compute 2 * 3 =", correct_answer_text="6"
    )
    assert fp_pos == fp_ws
    assert fp_pos != fp_neg
    assert fp_math_a != fp_math_b


def test_mistake_extraction_idempotency_skipped_and_lifecycle(client, app):
    token = _register_and_login(client, "mistake1@example.com", "Aarav")
    subj_id = _create_subject(client, token)
    q1 = _add_question(client, token, subj_id, q_text="Which memory requires periodic refreshing?", correct_index=1)
    q2 = _add_question(client, token, subj_id, q_text="Which memory uses bistable flip-flops?", options=["DRAM", "SRAM", "EPROM", "Flash"], correct_index=1)

    # Attempt 1: q1 wrong (0), q2 correct (1) -> exactly 1 mistake recorded
    attempt_id, sub1 = _start_and_submit(client, token, subj_id, "RAM", {str(q1): 0, str(q2): 1})
    assert sub1.status_code == 200
    assert sub1.get_json()["mistake_summary"]["new_mistakes"] == 1
    assert sub1.get_json()["mistake_summary"]["total_mistakes_saved"] == 1

    # Duplicate submission must fail cleanly and NOT duplicate mistakes
    dup = client.post(
        f"/api/quizzes/attempts/{attempt_id}/submit",
        json={"answers": {str(q1): 0, str(q2): 1}},
        headers={"X-CSRFToken": token},
    )
    assert dup.status_code == 400

    listed = client.get("/api/mistakes").get_json()
    assert listed["total"] == 1
    m = listed["mistakes"][0]
    assert m["status"] == "unresolved"
    assert m["mistake_count"] == 1
    assert m["is_repeated"] is False
    mistake_id = m["id"]

    # Attempt 2: q1 wrong again, q2 skipped -> q1 increments to 2 (repeated), q2 created as quiz_skipped
    _, sub2 = _start_and_submit(client, token, subj_id, "RAM", {str(q1): 2})
    assert sub2.status_code == 200
    assert sub2.get_json()["mistake_summary"]["updated_mistakes"] == 1
    assert sub2.get_json()["mistake_summary"]["skipped_count"] == 1

    detail = client.get(f"/api/mistakes/{mistake_id}").get_json()["mistake"]
    assert detail["mistake_count"] == 2
    assert detail["is_repeated"] is True
    assert len(detail["occurrences"]) == 2

    # Retry 1: active payload MUST hide answer & explanation
    r_start1 = client.post(f"/api/mistakes/{mistake_id}/retry/start", headers={"X-CSRFToken": token})
    assert r_start1.status_code == 201
    retry1 = r_start1.get_json()["retry"]
    assert "correct_index" not in retry1
    assert "explanation" not in retry1
    assert "original_index" not in str(retry1)
    correct_slot_1 = retry1["options"].index("DRAM")

    r_sub1 = client.post(
        f"/api/mistakes/retry/{retry1['session_id']}/submit",
        json={"selected_slot": correct_slot_1},
        headers={"X-CSRFToken": token},
    )
    assert r_sub1.status_code == 200
    assert r_sub1.get_json()["result"]["is_correct"] is True
    assert r_sub1.get_json()["result"]["mistake"]["status"] == "improving"

    # Replaying same retry session MUST return 409 Conflict
    r_dup = client.post(
        f"/api/mistakes/retry/{retry1['session_id']}/submit",
        json={"selected_slot": correct_slot_1},
        headers={"X-CSRFToken": token},
    )
    assert r_dup.status_code == 409

    # Retry 2: second distinct correct retry -> RESOLVED
    r_start2 = client.post(f"/api/mistakes/{mistake_id}/retry/start", headers={"X-CSRFToken": token})
    retry2 = r_start2.get_json()["retry"]
    correct_slot_2 = retry2["options"].index("DRAM")
    r_sub2 = client.post(
        f"/api/mistakes/retry/{retry2['session_id']}/submit",
        json={"selected_slot": correct_slot_2},
        headers={"X-CSRFToken": token},
    )
    assert r_sub2.status_code == 200
    assert r_sub2.get_json()["result"]["mistake"]["status"] == "resolved"

    # Retry 3: incorrect retry -> reopens as UNRESOLVED and resets streak
    r_start3 = client.post(f"/api/mistakes/{mistake_id}/retry/start", headers={"X-CSRFToken": token})
    retry3 = r_start3.get_json()["retry"]
    wrong_slot = next(i for i, o in enumerate(retry3["options"]) if o != "DRAM")
    r_sub3 = client.post(
        f"/api/mistakes/retry/{retry3['session_id']}/submit",
        json={"selected_slot": wrong_slot},
        headers={"X-CSRFToken": token},
    )
    assert r_sub3.status_code == 200
    assert r_sub3.get_json()["result"]["mistake"]["status"] == "unresolved"
    assert r_sub3.get_json()["result"]["mistake"]["consecutive_correct_retries"] == 0

    # Flashcard conversion is duplicate-safe
    fc1 = client.post(f"/api/mistakes/{mistake_id}/flashcard", headers={"X-CSRFToken": token})
    assert fc1.status_code == 201
    assert fc1.get_json()["created"] is True
    fc2 = client.post(f"/api/mistakes/{mistake_id}/flashcard", headers={"X-CSRFToken": token})
    assert fc2.status_code == 200
    assert fc2.get_json()["created"] is False
    with app.app_context():
        assert RevisionCard.query.count() == 1

    # Dashboard overview exposes mistake_summary cleanly
    ov = client.get("/api/analytics/overview").get_json()
    assert ov["mistake_summary"]["unresolved_count"] == 2
    assert ov["mistake_summary"]["repeated_count"] == 1

    # Explicit reopen works
    ro = client.post(f"/api/mistakes/{mistake_id}/reopen", headers={"X-CSRFToken": token})
    assert ro.status_code == 200
    assert ro.get_json()["mistake"]["status"] == "unresolved"


def test_cross_user_isolation_and_subject_delete_cascade(client):
    t1 = _register_and_login(client, "owner@example.com")
    s1 = _create_subject(client, t1)
    q1 = _add_question(client, t1, s1)
    _start_and_submit(client, t1, s1, "RAM", {str(q1): 0}, count=1)
    m_id = client.get("/api/mistakes").get_json()["mistakes"][0]["id"]
    client.post("/api/auth/logout", headers={"X-CSRFToken": t1})

    t2 = _register_and_login(client, "other@example.com")
    assert client.get("/api/mistakes").get_json()["total"] == 0
    assert client.get(f"/api/mistakes/{m_id}").status_code == 404
    assert client.post(f"/api/mistakes/{m_id}/retry/start", headers={"X-CSRFToken": t2}).status_code == 404
    assert client.post(f"/api/mistakes/{m_id}/flashcard", headers={"X-CSRFToken": t2}).status_code == 404
    client.post("/api/auth/logout", headers={"X-CSRFToken": t2})

    # Re-login owner and confirm subject deletion cascades mistake records cleanly
    tok = _csrf(client)
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Password123!"}, headers={"X-CSRFToken": tok}).status_code == 200
    tok = _csrf(client)
    assert client.delete(f"/api/subjects/{s1}", headers={"X-CSRFToken": tok}).status_code == 200
    assert client.get("/api/mistakes").get_json()["total"] == 0


def test_historical_backfill_dry_run_and_idempotency(app):
    with app.app_context():
        u = User(name="Hist", email="hist@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="DBMS")
        db.session.add(s)
        db.session.flush()
        q = QuizQuestionBank(
            user_id=u.id, subject_id=s.id, topic_name="BCNF", difficulty="medium",
            question_text="What must every determinant be in BCNF?",
            options=["Foreign key", "Superkey", "Null", "Index"],
            correct_index=1, explanation="Every determinant must be a superkey.",
        )
        db.session.add(q)
        db.session.flush()
        att = QuizAttempt(
            user_id=u.id, subject_id=s.id, topic_name="BCNF",
            total_questions=1, correct_count=0, score_percent=0.0, status="submitted",
        )
        db.session.add(att)
        db.session.flush()
        db.session.add(QuizResponse(attempt_id=att.id, question_id=q.id, selected_index=0, is_correct=False))
        db.session.commit()

        dry = backfill_historical_mistakes(user_id=u.id, dry_run=True)
        assert dry["candidates"] == 1
        assert MistakeRecord.query.count() == 0

        real1 = backfill_historical_mistakes(user_id=u.id, dry_run=False)
        assert real1["created"] == 1
        assert MistakeRecord.query.count() == 1

        real2 = backfill_historical_mistakes(user_id=u.id, dry_run=False)
        assert real2["created"] == 0
        assert MistakeOccurrence.query.count() == 1


def test_alembic_upgrade_and_downgrade_on_isolated_sqlite():
    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{os.path.join(tmp, 'mig.sqlite').replace(os.sep, '/')}"

        class MigConfig(Config):
            TESTING = True
            SQLALCHEMY_DATABASE_URI = url
            SECRET_KEY = "mig-test-only"

        mig_app = create_app(MigConfig)
        mig_dir = os.path.join(os.path.dirname(__file__), "..", "migrations")
        with mig_app.app_context():
            upgrade(directory=mig_dir, revision="head")
            tables_up = set(db.inspect(db.engine).get_table_names())
            assert {"mistake_records", "mistake_occurrences", "mistake_retry_sessions"}.issubset(tables_up)
            downgrade(directory=mig_dir, revision="2b8e4c7a9103")
            tables_down = set(db.inspect(db.engine).get_table_names())
            assert "mistake_records" not in tables_down
            upgrade(directory=mig_dir, revision="head")
            assert "mistake_records" in set(db.inspect(db.engine).get_table_names())
            db.session.remove()
            db.engine.dispose()
