"""Permanent backend regression tests for Phase 8E — Intelligent Mock Exam Simulator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeRecord
from app.models.mock_exam import MockExam, MockExamAttempt, MockExamResponse
from app.models.quiz import QuizQuestionBank
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.services.mock_exam_engine import (
    MockExamExpiredError,
    MockExamValidationError,
    check_and_finalize_if_expired,
    create_and_start_mock_exam,
    finalize_attempt,
    save_attempt_response,
    serialize_attempt_detail,
)


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-mock-exam-secret"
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


def _register_and_login(client, email, name="Exam User"):
    import re
    from app.services.email_service import get_memory_outbox

    assert client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "Password123!"},
        headers={"X-CSRFToken": _csrf(client)},
    ).status_code == 202
    with client.application.app_context():
        otp = re.search(r"\b(\d{6})\b", get_memory_outbox().get_messages(email)[-1].text_body).group(1)
    assert client.post(
        "/api/auth/verify-email",
        json={"email": email, "otp": otp},
        headers={"X-CSRFToken": _csrf(client)},
    ).status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
        headers={"X-CSRFToken": _csrf(client)},
    ).status_code == 200
    return _csrf(client)


def _seed_subject_with_notes(user_id: int, subject_name: str = "Digital Electronics"):
    s = Subject(user_id=user_id, name=subject_name)
    db.session.add(s)
    db.session.flush()

    syl = StudyDocument(
        user_id=user_id,
        subject_id=s.id,
        title="Syllabus",
        category="syllabus",
        original_filename="syl.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        file_size=512,
        page_count=1,
        extraction_status="completed",
    )
    notes = StudyDocument(
        user_id=user_id,
        subject_id=s.id,
        title="DECA Lecture Notes",
        category="notes",
        original_filename="notes.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        file_size=1024,
        page_count=1,
        extraction_status="completed",
    )
    db.session.add_all([syl, notes])
    db.session.flush()
    db.session.add(
        DocumentPage(
            document_id=notes.id,
            page_number=1,
            text_content=(
                "RAM - Static and Dynamic:\n"
                "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing.\n"
                "DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles to retain data.\n"
                "Refresh controllers periodically sense and recharge every capacitor row inside dynamic memory chips.\n"
                "SRAM provides faster access latency and higher cost per bit for processor cache memory.\n"
                "DRAM provides higher storage density and lower cost per bit for main system memory.\n"
            ),
        )
    )
    an = SyllabusAnalysis(
        user_id=user_id,
        subject_id=s.id,
        syllabus_document_id=syl.id,
        overall_coverage=80.0,
        total_topics=1,
        covered_count=1,
        partial_count=0,
        missing_count=0,
    )
    db.session.add(an)
    db.session.flush()
    db.session.add(
        SyllabusTopic(
            analysis_id=an.id,
            unit_name="Unit 2: Semiconductor Memories",
            topic_name="RAM - Static and Dynamic",
            coverage_score=0.80,
            status="covered",
        )
    )
    db.session.commit()
    return s


def test_validation_shortfall_confirmation_and_pdf_only_generation(app):
    with app.app_context():
        u = User(name="Alice", email="alice-me@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = _seed_subject_with_notes(u.id)

        # Invalid penalty > marks
        with pytest.raises(MockExamValidationError):
            create_and_start_mock_exam(u.id, s, {"mcq_count": 2, "mcq_marks": 1, "negative_marking_enabled": True, "negative_mark_penalty": 2})

        # Shortfall without confirm_adjusted MUST fail
        with pytest.raises(MockExamValidationError, match="SHORTFALL"):
            create_and_start_mock_exam(u.id, s, {"mcq_count": 20, "short_count": 1, "long_count": 0, "confirm_adjusted": False})

        # Explicit confirm_adjusted succeeds cleanly with PDF-only notes (zero manual bank!)
        exam, att = create_and_start_mock_exam(u.id, s, {"mcq_count": 2, "short_count": 1, "long_count": 0, "mcq_marks": 2, "short_marks": 4, "confirm_adjusted": True})
        assert len(exam.questions) >= 2
        assert exam.total_marks == round(sum(q.marks for q in exam.questions), 2)
        assert att.status == "in_progress"

        # Active serializer MUST NEVER expose correct_index / model_answer / explanation
        active_payload = serialize_attempt_detail(att)
        for q in active_payload["questions"]:
            assert "correct_index" not in q
            assert "model_answer" not in q
            assert "explanation" not in q
            assert "rubric" not in q
            assert "source_reference" not in q


def test_negative_marking_timer_expiry_out_of_order_autosave_and_idempotency(app):
    with app.app_context():
        u = User(name="Bob", email="bob-me@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = _seed_subject_with_notes(u.id)
        for i in range(2):
            db.session.add(QuizQuestionBank(
                user_id=u.id, subject_id=s.id, topic_name="RAM - Static and Dynamic", difficulty="medium",
                question_text=f"Bank Q{i}: Which memory needs periodic refresh?", options=["SRAM", "DRAM", "ROM", "Cache"], correct_index=1, explanation="DRAM uses leaking capacitors."
            ))
        db.session.commit()

        t0 = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
        exam, att = create_and_start_mock_exam(
            u.id, s,
            {"mcq_count": 2, "short_count": 1, "mcq_marks": 2, "short_marks": 4, "duration_minutes": 10, "negative_marking_enabled": True, "negative_mark_penalty": 0.5, "confirm_adjusted": True},
            now=t0,
        )
        mcqs = [q for q in exam.questions if q.question_type == "mcq"]
        desc_q = next(q for q in exam.questions if q.question_type == "short")

        # Out-of-order autosave protection: seq=2 accepted, stale seq=1 rejected
        r_ok, acc1 = save_attempt_response(att.id, u.id, mcqs[0].id, {"selected_index": 0, "revision_seq": 2, "marked_for_review": True}, now=t0 + timedelta(seconds=10))
        assert acc1 is True and r_ok.selected_index == 0 and r_ok.marked_for_review is True
        r_stale, acc2 = save_attempt_response(att.id, u.id, mcqs[0].id, {"selected_index": 1, "revision_seq": 1}, now=t0 + timedelta(seconds=15))
        assert acc2 is False and r_stale.selected_index == 0  # preserved!

        # Correct answer on second MCQ, paraphrased descriptive answer
        save_attempt_response(att.id, u.id, mcqs[1].id, {"selected_index": 1, "revision_seq": 1}, now=t0 + timedelta(seconds=20))
        save_attempt_response(att.id, u.id, desc_q.id, {"descriptive_text": "DRAM stores charge in capacitors that leak so it needs periodic refresh cycles, while SRAM uses flip-flop latches.", "revision_seq": 1}, now=t0 + timedelta(seconds=30))

        # Late save AFTER expiry MUST raise MockExamExpiredError & lazily finalize!
        with pytest.raises(MockExamExpiredError):
            save_attempt_response(att.id, u.id, mcqs[0].id, {"selected_index": 1, "revision_seq": 9}, now=t0 + timedelta(minutes=11))

        att_after = check_and_finalize_if_expired(att, now=t0 + timedelta(minutes=12))
        assert att_after.status == "expired"
        res = att_after.result_summary
        assert res["mcq_correct"] == 1
        assert res["negative_marks_deducted"] == 0.5
        assert res["estimated_descriptive_marks"] > 0

        # Idempotent duplicate submit MUST NOT duplicate Mistake Notebook entries
        mistake_count_1 = MistakeRecord.query.filter_by(user_id=u.id).count()
        finalize_attempt(att.id, u.id, reason="submitted", now=t0 + timedelta(minutes=15))
        mistake_count_2 = MistakeRecord.query.filter_by(user_id=u.id).count()
        assert mistake_count_1 == 1 and mistake_count_2 == 1

        # Subject deletion sets subject_id=NULL while preserving historical exam (with FK enforcement)
        db.session.execute(db.text("PRAGMA foreign_keys = ON"))
        db.session.delete(s)
        db.session.commit()
        db.session.expire_all()
        kept = db.session.get(MockExam, exam.id)
        assert kept is not None and kept.subject_id is None


def test_cross_user_isolation_and_api_flow(client, app):
    tok_a = _register_and_login(client, "usera-me@example.com", "User A")
    sid = client.post("/api/subjects", json={"name": "Operating Systems"}, headers={"X-CSRFToken": tok_a}).get_json()["subject"]["id"]
    with app.app_context():
        ua = User.query.filter_by(email="usera-me@example.com").first()
        db.session.add(QuizQuestionBank(
            user_id=ua.id, subject_id=sid, topic_name="Deadlocks", difficulty="medium",
            question_text="Which condition forms a closed chain of waiting processes?",
            options=["Mutual Exclusion", "Circular Wait", "Hold and Wait", "No Preemption"],
            correct_index=1, explanation="Circular wait."
        ))
        db.session.commit()

    start = client.post(
        "/api/mock-exams/start",
        json={"subject_id": sid, "mcq_count": 1, "short_count": 0, "long_count": 0, "duration_minutes": 15, "confirm_adjusted": True},
        headers={"X-CSRFToken": tok_a},
    )
    assert start.status_code == 201
    att_id = start.get_json()["attempt"]["id"]

    # User B MUST receive 404 on every endpoint for User A's resources
    tok_b = _register_and_login(client, "userb-me@example.com", "User B")
    assert client.get(f"/api/mock-exams/pattern?subject_id={sid}").status_code == 404
    assert client.post("/api/mock-exams/start", json={"subject_id": sid}, headers={"X-CSRFToken": tok_b}).status_code == 404
    assert client.get(f"/api/mock-exams/attempts/{att_id}").status_code == 404
    assert client.post(f"/api/mock-exams/attempts/{att_id}/submit", json={}, headers={"X-CSRFToken": tok_b}).status_code == 404
