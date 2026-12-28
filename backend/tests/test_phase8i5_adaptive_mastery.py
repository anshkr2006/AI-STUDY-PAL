"""Phase 8I.5 — Permanent regression tests for Adaptive Mastery, Trajectory & Readiness Integrity."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.mistake import MistakeRecord
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.user import User
from app.services import adaptive_learning
from app.services.adaptive_learning import (
    build_topic_learning_profiles,
    detect_learning_trajectory,
)
from app.services.readiness_engine import compute_subject_readiness
from app.services.weakness_engine import classify_mastery_status


FIXED_NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-phase8i5-secret"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def _seed_user_subject():
    u = User(name="Student", email="p8i5@example.test")
    u.set_password("Password123!")
    db.session.add(u)
    db.session.flush()
    s = Subject(user_id=u.id, name="Operating Systems", subject_code="CS301")
    db.session.add(s)
    db.session.flush()
    return u, s


def _add_quiz(user_id: int, subject_id: int, topic: str, difficulty: str, pairs: list[tuple[QuizQuestionBank, bool]], dt: datetime):
    correct = sum(1 for _, ok in pairs if ok)
    att = QuizAttempt(
        user_id=user_id,
        subject_id=subject_id,
        topic_name=topic,
        difficulty=difficulty,
        total_questions=len(pairs),
        correct_count=correct,
        score_percent=round((correct / len(pairs)) * 100.0, 1),
        status="submitted",
        created_at=dt - timedelta(minutes=2),
        submitted_at=dt,
    )
    db.session.add(att)
    db.session.flush()
    for q, ok in pairs:
        db.session.add(QuizResponse(attempt_id=att.id, question_id=q.id, selected_index=0 if ok else 1, is_correct=ok))
    db.session.flush()


def test_trajectory_detection_sequences():
    base = FIXED_NOW - timedelta(days=5)
    assert detect_learning_trajectory([(base, True), (base + timedelta(hours=1), True)])["status"] == "insufficient_evidence"
    assert detect_learning_trajectory([(base + timedelta(days=i), ok) for i, ok in enumerate([False, False, True, True])])["status"] == "improving"
    assert detect_learning_trajectory([(base + timedelta(days=i), ok) for i, ok in enumerate([True, True, False, False])])["status"] == "declining"
    assert detect_learning_trajectory([(base + timedelta(days=i), ok) for i, ok in enumerate([True, False, True, False])])["status"] == "inconsistent"
    assert detect_learning_trajectory([(base + timedelta(days=i), ok) for i, ok in enumerate([True, True, True, True])])["status"] == "stable"
    # Single late slip after strong streak must not overreact to declining
    assert detect_learning_trajectory([(base + timedelta(days=i), ok) for i, ok in enumerate([True, True, True, True, False])])["status"] == "stable"


def test_repeated_identical_and_numerical_variants_prevent_mastery_inflation(app):
    with app.app_context():
        u, s = _seed_user_subject()
        q_rep = QuizQuestionBank(
            user_id=u.id, subject_id=s.id, topic_name="Deadlocks", difficulty="medium",
            question_text="Which Coffman condition prevents forcible preemption?",
            options=["No preemption", "Hold and wait", "Circular wait", "Mutual exclusion"],
            correct_index=0, explanation="No preemption.",
        )
        db.session.add(q_rep)
        db.session.flush()
        for i in range(10):
            _add_quiz(u.id, s.id, "Deadlocks", "medium", [(q_rep, True)], FIXED_NOW - timedelta(days=10 - i))

        for i, (tot, alloc) in enumerate([(10, 6), (14, 9), (20, 12)]):
            qv = QuizQuestionBank(
                user_id=u.id, subject_id=s.id, topic_name="Banker's Algorithm", difficulty="medium",
                question_text=f"Calculate available resources if total is {tot} and allocated is {alloc}.",
                options=["4", "5", "8", "1"], correct_index=0, explanation="Subtract allocated from total.",
            )
            db.session.add(qv)
            db.session.flush()
            _add_quiz(u.id, s.id, "Banker's Algorithm", "medium", [(qv, True)], FIXED_NOW - timedelta(days=3 - i))
        db.session.commit()

        with patch.object(adaptive_learning, "_now_utc", return_value=FIXED_NOW):
            profs = {p["canonical_topic"]: p for p in build_topic_learning_profiles(u.id, subject_id=s.id)["profiles"]}

        dl = profs["Deadlocks"]
        assert dl["independent_questions"] == 1
        assert dl["repeated_exposures"] == 9
        assert dl["mastery_status"] == "developing"
        assert dl["recommended_difficulty"] != "hard"

        ba = profs["Banker's Algorithm"]
        assert ba["independent_questions"] == 1
        assert ba["mastery_status"] == "developing"
        assert ba["recommended_difficulty"] != "hard"
        assert classify_mastery_status(100.0, 10, distinct_questions=1) == "developing"


def test_easy_farming_weak_application_revision_and_recovered_mistakes(app):
    with app.app_context():
        u, s = _seed_user_subject()
        # Easy farming: 5 distinct easy questions, 0 medium/hard
        for i in range(5):
            qe = QuizQuestionBank(
                user_id=u.id, subject_id=s.id, topic_name="Paging", difficulty="easy",
                question_text=f"Define paging concept {i} in virtual memory.",
                options=["A", "B", "C", "D"], correct_index=0, explanation="Paging.",
            )
            db.session.add(qe)
            db.session.flush()
            _add_quiz(u.id, s.id, "Paging", "easy", [(qe, True)], FIXED_NOW - timedelta(days=5 - i))

        # Strong theory (3 easy/medium) + weak application (2 hard wrong)
        for i, (diff, ok) in enumerate([("easy", True), ("medium", True), ("easy", True), ("hard", False), ("hard", False)]):
            qt = QuizQuestionBank(
                user_id=u.id, subject_id=s.id, topic_name="Segmentation", difficulty=diff,
                question_text=f"Segmentation distinct {diff} question {i}.",
                options=["A", "B", "C", "D"], correct_index=0, explanation="Seg.",
            )
            db.session.add(qt)
            db.session.flush()
            _add_quiz(u.id, s.id, "Segmentation", diff, [(qt, ok)], FIXED_NOW - timedelta(days=5 - i))

        # Stale strong topic rescued by recent RevisionCard + old resolved mistake
        for i in range(3):
            qr = QuizQuestionBank(
                user_id=u.id, subject_id=s.id, topic_name="Thrashing", difficulty="medium" if i < 2 else "hard",
                question_text=f"Thrashing distinct question {i}.",
                options=["A", "B", "C", "D"], correct_index=0, explanation="Thrashing.",
            )
            db.session.add(qr)
            db.session.flush()
            _add_quiz(u.id, s.id, "Thrashing", qr.difficulty, [(qr, True)], FIXED_NOW - timedelta(days=25 - i))
        db.session.add(RevisionCard(
            user_id=u.id, subject_id=s.id, topic_name="Thrashing",
            front_prompt="What causes thrashing?", back_answer="Excessive paging due to insufficient frames.",
            repetitions=2, interval_days=6, ease_factor=2.5,
            next_review_date=(FIXED_NOW + timedelta(days=4)).date(),
            last_reviewed_at=FIXED_NOW - timedelta(days=2),
        ))
        db.session.add(MistakeRecord(
            user_id=u.id, subject_id=s.id, canonical_topic="Thrashing", fingerprint="thr_old",
            question_text="Old mistake", options=["A", "B", "C", "D"], correct_index=0,
            correct_answer_text="A", mistake_count=1, retry_count=2, successful_retry_count=2,
            consecutive_correct_retries=2, status="resolved", resolved_at=FIXED_NOW - timedelta(days=5),
        ))
        db.session.commit()

        with patch.object(adaptive_learning, "_now_utc", return_value=FIXED_NOW):
            profs = {p["canonical_topic"]: p for p in build_topic_learning_profiles(u.id, subject_id=s.id)["profiles"]}
            readiness = compute_subject_readiness(u.id, s.id, now=FIXED_NOW)

        assert profs["Paging"]["recommended_difficulty"] == "medium"
        assert profs["Segmentation"]["mastery_status"] == "developing"
        assert profs["Thrashing"]["mastery_status"] == "strong"
        assert profs["Thrashing"]["evidence_status"] != "stale_evidence"
        assert "readiness_score" not in readiness
        assert readiness["preparation_summary"] is not None
