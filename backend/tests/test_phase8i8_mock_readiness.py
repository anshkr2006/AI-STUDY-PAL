"""Phase 8I.8 — Permanent regression tests for Mock Exam Pattern/Marking & Exam Readiness Consistency."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.document import StudyDocument
from app.models.mock_exam import MockExam, MockExamAttempt, MockExamQuestion, MockExamResponse, MockExamSection
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.services.mock_exam_engine import analyze_university_pattern, check_and_finalize_if_expired
from app.services.readiness_engine import compute_subject_readiness


FIXED_NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-phase8i8-secret"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_university_pattern_dedup_and_or_exclusion(app):
    with app.app_context():
        u = User(name="Pat", email="pat_8i8@example.test")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="OS")
        db.session.add(s)
        db.session.flush()

        pa = PyqAnalysis(user_id=u.id, subject_id=s.id, document_ids=[1, 2, 3], total_questions=3)
        db.session.add(pa)
        db.session.flush()
        db.session.add_all([
            PyqQuestion(analysis_id=pa.id, document_id=1, document_title="P1.pdf", page_number=1, exam_year=2024,
                        topic_name="Deadlocks", unit_name="U1", question_text="Explain Coffman conditions.", marks=5.0),
            # Duplicate upload with different document_id & title
            PyqQuestion(analysis_id=pa.id, document_id=2, document_title="P1_copy.pdf", page_number=1, exam_year=2024,
                        topic_name="Deadlocks", unit_name="U1", question_text="Explain Coffman conditions.", marks=5.0),
            # Distinct paper with OR alternative
            PyqQuestion(analysis_id=pa.id, document_id=3, document_title="P2.pdf", page_number=1, exam_year=2024,
                        topic_name="Memory", unit_name="U2", question_text="Explain SRAM OR Explain DRAM.", marks=8.0),
        ])
        db.session.commit()

        pat = analyze_university_pattern(u.id, s.id)
        assert pat["papers_count"] == 2
        assert pat["or_alternative_count"] == 1
        assert "8" not in pat["marks_distribution"]


def test_mock_exam_gradable_max_excludes_pending_review_on_expiry(app):
    with app.app_context():
        u = User(name="Mark", email="mark_8i8@example.test")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="OS")
        db.session.add(s)
        db.session.flush()

        me = MockExam(user_id=u.id, subject_id=s.id, subject_name_snapshot="OS", title="Mock",
                      mode="custom", total_marks=6.0, duration_minutes=20)
        db.session.add(me)
        db.session.flush()
        sec = MockExamSection(exam_id=me.id, order_index=0, name="Sec A", question_type="short", marks_per_question=3.0, total_marks=6.0)
        db.session.add(sec)
        db.session.flush()
        q1 = MockExamQuestion(exam_id=me.id, section_id=sec.id, order_index=0, question_type="short", canonical_topic="Deadlocks",
                              marks=3.0, question_text="Explain deadlocks.",
                              model_answer="Deadlock occurs when processes wait indefinitely for held resources.", fingerprint="f1")
        q2 = MockExamQuestion(exam_id=me.id, section_id=sec.id, order_index=1, question_type="short", canonical_topic="Thrashing",
                              marks=3.0, question_text="Explain thrashing.", model_answer="", fingerprint="f2")
        db.session.add_all([q1, q2])
        db.session.flush()

        ma = MockExamAttempt(exam_id=me.id, user_id=u.id, status="in_progress",
                             started_at=FIXED_NOW - timedelta(minutes=30), expires_at=FIXED_NOW - timedelta(minutes=5))
        db.session.add(ma)
        db.session.flush()
        db.session.add_all([
            MockExamResponse(attempt_id=ma.id, question_id=q1.id,
                             descriptive_text="Deadlock occurs when processes wait indefinitely for held resources."),
            MockExamResponse(attempt_id=ma.id, question_id=q2.id, descriptive_text="Thrashing is excessive paging."),
        ])
        db.session.commit()

        fin = check_and_finalize_if_expired(ma, now=FIXED_NOW)
        rs = fin.result_summary
        assert fin.status == "expired"
        assert rs["pending_review_marks"] == 3.0
        assert rs["gradable_max_marks"] == 3.0
        assert rs["marks_percent"] >= 85.0


def test_readiness_anti_inflation_retention_and_mock_gap_insight(app):
    with app.app_context():
        u = User(name="Ready", email="ready_8i8@example.test")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="OS")
        db.session.add(s)
        db.session.flush()
        sdoc = StudyDocument(user_id=u.id, subject_id=s.id, title="Syl.pdf", category="syllabus",
                             original_filename="s.pdf", stored_filename="s_8i8.pdf", file_size=50, page_count=1, extraction_status="completed")
        db.session.add(sdoc)
        db.session.flush()
        sa = SyllabusAnalysis(user_id=u.id, subject_id=s.id, syllabus_document_id=sdoc.id, total_topics=2)
        db.session.add(sa)
        db.session.flush()
        db.session.add_all([
            SyllabusTopic(analysis_id=sa.id, unit_name="U1", topic_name="Deadlocks", coverage_score=0.8, status="covered"),
            SyllabusTopic(analysis_id=sa.id, unit_name="U1", topic_name="Paging", coverage_score=0.8, status="covered"),
        ])

        # Deadlocks: 5x repeated same question -> NOT strong in readiness
        q_rep = QuizQuestionBank(user_id=u.id, subject_id=s.id, topic_name="Deadlocks", difficulty="medium",
                                 question_text="Repeated Deadlock Q", options=["A", "B", "C", "D"], correct_index=0, explanation="E")
        db.session.add(q_rep)
        db.session.flush()
        for d in range(5):
            att = QuizAttempt(user_id=u.id, subject_id=s.id, topic_name="Deadlocks", difficulty="medium", total_questions=1,
                              correct_count=1, score_percent=100.0, status="submitted", submitted_at=FIXED_NOW - timedelta(days=d + 1))
            db.session.add(att)
            db.session.flush()
            db.session.add(QuizResponse(attempt_id=att.id, question_id=q_rep.id, selected_index=0, is_correct=True))

        # Paging: 3 distinct 25 days ago + recent RevisionCard -> strong & NOT stale
        for i in range(3):
            qp = QuizQuestionBank(user_id=u.id, subject_id=s.id, topic_name="Paging", difficulty="medium",
                                  question_text=f"Paging distinct Q{i}", options=["A", "B", "C", "D"], correct_index=0, explanation="E")
            db.session.add(qp)
            db.session.flush()
            att = QuizAttempt(user_id=u.id, subject_id=s.id, topic_name="Paging", difficulty="medium", total_questions=1,
                              correct_count=1, score_percent=100.0, status="submitted", submitted_at=FIXED_NOW - timedelta(days=25))
            db.session.add(att)
            db.session.flush()
            db.session.add(QuizResponse(attempt_id=att.id, question_id=qp.id, selected_index=0, is_correct=True))
        db.session.add(RevisionCard(user_id=u.id, subject_id=s.id, topic_name="Paging", front_prompt="Q", back_answer="A",
                                    repetitions=2, interval_days=6, ease_factor=2.5, next_review_date=(FIXED_NOW + timedelta(days=4)).date(),
                                    last_reviewed_at=FIXED_NOW - timedelta(days=2)))

        # Weak mock exam (25%) despite high quiz accuracy (100%)
        mex = MockExam(user_id=u.id, subject_id=s.id, subject_name_snapshot="OS", title="Mock Gap", mode="custom", total_marks=4.0, duration_minutes=20)
        db.session.add(mex)
        db.session.flush()
        db.session.add(MockExamAttempt(exam_id=mex.id, user_id=u.id, status="submitted", started_at=FIXED_NOW - timedelta(hours=2),
                                       expires_at=FIXED_NOW - timedelta(hours=1), submitted_at=FIXED_NOW - timedelta(hours=1),
                                       result_summary={"total_earned_marks": 1.0, "maximum_marks": 4.0, "marks_percent": 25.0, "mcq_total": 4, "mcq_attempted": 4, "mcq_correct": 1}))
        db.session.commit()

        rd = compute_subject_readiness(u.id, s.id, now=FIXED_NOW)
        assert rd["topic_mastery"]["strong"] == 1
        assert rd["topic_mastery"]["developing"] == 1
        assert rd["topic_mastery"]["stale_topics_count"] == 0
        assert "mock_exam_gap" in [i["id"] for i in rd["learning_insights"]]
