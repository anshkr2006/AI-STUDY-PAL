"""Dedicated isolated PostgreSQL 17 concurrency test for Phase 8E.2 Mock Exams.

Tests real simultaneous transactions against a disposable PostgreSQL 17 database
(STUDY_PAL_TEST_POSTGRES_URL) using independent threads & SQLAlchemy sessions.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.mistake import MistakeOccurrence, MistakeRecord
from app.models.mock_exam import MockExam, MockExamAttempt
from app.models.quiz import QuizQuestionBank
from app.models.subject import Subject
from app.models.user import User
from app.services.mock_exam_engine import (
    create_and_start_mock_exam,
    finalize_attempt,
    save_attempt_response,
)

PG_URL = os.getenv("STUDY_PAL_TEST_POSTGRES_URL")


@pytest.mark.skipif(not PG_URL or "study_pal_test_" not in PG_URL, reason="Requires isolated STUDY_PAL_TEST_POSTGRES_URL")
def test_postgres_mock_exam_concurrent_submissions_and_autosave():
    class PgConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = PG_URL
        SECRET_KEY = "test-pg-mock-conc"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False

    app = create_app(PgConfig)
    with app.app_context():
        db.create_all()
        u = User(name="ConcUser", email=f"conc-{int(datetime.now(timezone.utc).timestamp())}@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="Concurrent OS")
        db.session.add(s)
        db.session.flush()
        db.session.add(QuizQuestionBank(
            user_id=u.id, subject_id=s.id, topic_name="Deadlocks", difficulty="medium",
            question_text="Which condition creates a closed chain of waiting processes?",
            options=["Mutual Exclusion", "Circular Wait", "Hold and Wait", "No Preemption"],
            correct_index=1, explanation="Circular wait."
        ))
        db.session.commit()

        t0 = datetime.now(timezone.utc)
        exam, att = create_and_start_mock_exam(
            u.id, s,
            {"mcq_count": 1, "short_count": 0, "long_count": 0, "mcq_marks": 2, "duration_minutes": 10, "negative_marking_enabled": True, "negative_mark_penalty": 0.5, "confirm_adjusted": True},
            now=t0,
        )
        qid = exam.questions[0].id
        # Save wrong answer so Mistake Notebook sync must run EXACTLY ONCE
        save_attempt_response(att.id, u.id, qid, {"selected_index": 0, "revision_seq": 1}, now=t0 + timedelta(seconds=5))
        uid, att_id, exam_id = u.id, att.id, exam.id

    def _submit_worker(_idx: int):
        with app.app_context():
            res = finalize_attempt(att_id, uid, reason="submitted", now=t0 + timedelta(seconds=30))
            return (res.status, res.result_summary["total_earned_marks"], res.result_summary["negative_marks_deducted"])

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_submit_worker, [1, 2]))

    # Both concurrent submissions MUST return identical finalized results
    assert outcomes[0] == outcomes[1]
    assert outcomes[0][0] == "submitted"
    assert outcomes[0][2] == 0.5

    with app.app_context():
        assert MistakeRecord.query.filter_by(user_id=uid).count() == 1
        assert MistakeOccurrence.query.filter_by(user_id=uid).count() == 1
        # Cleanup test rows so disposable DB stays tidy
        db.session.delete(db.session.get(MockExam, exam_id))
        db.session.delete(db.session.get(User, uid))
        db.session.commit()
