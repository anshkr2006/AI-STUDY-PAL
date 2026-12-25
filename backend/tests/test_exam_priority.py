"""Permanent backend regression tests & 6-subject benchmark for Phase 8C.2 + Phase 8D."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.document import StudyDocument
from app.models.planner import StudyPlan
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.services.exam_priority_engine import (
    aggregate_pyq_evidence,
    build_time_budget_preview,
    classify_exam_priority,
    compute_exam_priorities,
)
from app.services.nlp_service import extract_syllabus_units_and_topics


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-exam-priority-secret"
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
    import re
    from app.services.email_service import get_memory_outbox

    assert client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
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
        json={"email": email, "password": password},
        headers={"X-CSRFToken": _csrf(client)},
    ).status_code == 200
    return _csrf(client)


def test_syllabus_topic_segmentation_and_numeric_preservation():
    pages = [
        {
            "text_content": (
                "Unit 1: Digital Systems\n"
                "RAM - Static and Dynamic\n"
                "Gray Code Conversion\n"
                "8085 and 8086 Microprocessors\n"
                "2's Complement\n"
                "Excess-3 Code\n"
                "4-bit Parallel Adder\n"
                "Moore and Mealy Machines\n"
                "Unit 2: CS Core & Non-CS\n"
                "TCP and UDP\n"
                "BCNF and 3NF\n"
                "RAID 5\n"
                "IPv4 and IPv6\n"
                "Binary Search Tree\n"
                "Deadlock Prevention and Avoidance\n"
            )
        }
    ]
    units = extract_syllabus_units_and_topics(pages)
    assert len(units) == 2
    all_topics = [t for u in units for t in u["topics"]]
    assert "RAM - Static and Dynamic" in all_topics
    assert "Gray Code Conversion" in all_topics
    assert "RAM - Static and Dynamic Gray Code Conversion" not in all_topics
    for expected in (
        "8085 and 8086 Microprocessors",
        "2's Complement",
        "Excess-3 Code",
        "4-bit Parallel Adder",
        "Moore and Mealy Machines",
        "TCP and UDP",
        "BCNF and 3NF",
        "RAID 5",
        "IPv4 and IPv6",
        "Binary Search Tree",
        "Deadlock Prevention and Avoidance",
    ):
        assert expected in all_topics


def _make_doc(user_id, subject_id, title, category="syllabus"):
    import uuid
    d = StudyDocument(
        user_id=user_id,
        subject_id=subject_id,
        title=title,
        category=category,
        original_filename=f"{title}.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        file_size=1024,
        page_count=1,
        extraction_status="completed",
    )
    db.session.add(d)
    db.session.flush()
    return d


def test_pyq_deduplication_proportional_marks_and_either_or(app):
    with app.app_context():
        u = User(name="PYQ User", email="pyq@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="Digital Electronics")
        db.session.add(s)
        db.session.flush()
        d1 = _make_doc(u.id, s.id, "DECA 2024", "pyq")
        d2 = _make_doc(u.id, s.id, "DECA 2025", "pyq")

        an = PyqAnalysis(user_id=u.id, subject_id=s.id, document_ids=[d1.id, d2.id], total_questions=4, repeated_groups_count=1)
        db.session.add(an)
        db.session.flush()

        # Duplicate identical question inside same paper d1 -> counted ONCE
        db.session.add(PyqQuestion(analysis_id=an.id, document_id=d1.id, document_title="DECA 2024", exam_year=2024, page_number=1, question_text="Differentiate SRAM and DRAM.", topic_name="RAM - Static and Dynamic", marks=6.0, repeat_group_id=1))
        db.session.add(PyqQuestion(analysis_id=an.id, document_id=d1.id, document_title="DECA 2024", exam_year=2024, page_number=1, question_text="Differentiate SRAM and DRAM.", topic_name="RAM - Static and Dynamic", marks=6.0, repeat_group_id=1))
        # Second distinct paper question
        db.session.add(PyqQuestion(analysis_id=an.id, document_id=d2.id, document_title="DECA 2025", exam_year=2025, page_number=2, question_text="Explain DRAM capacitor refresh.", topic_name="RAM - Static and Dynamic", marks=5.0, repeat_group_id=1))
        # Either/or alternative question -> NOT summed as compulsory marks
        db.session.add(PyqQuestion(analysis_id=an.id, document_id=d2.id, document_title="DECA 2025", exam_year=2025, page_number=3, question_text="Explain Moore machine OR explain Mealy machine.", topic_name="Moore and Mealy Machines", marks=8.0))
        # Unknown marks stays None
        db.session.add(PyqQuestion(analysis_id=an.id, document_id=d2.id, document_title="DECA 2025", exam_year=2025, page_number=4, question_text="Define Excess-3 Code.", topic_name="Excess-3 Code", marks=None))
        db.session.commit()

        agg, total_papers = aggregate_pyq_evidence(u.id, s.id, ["RAM - Static and Dynamic", "Moore and Mealy Machines", "Excess-3 Code"])
        assert total_papers == 2
        assert agg["RAM - Static and Dynamic"]["distinct_papers_count"] == 2
        assert agg["RAM - Static and Dynamic"]["question_count"] == 2
        assert agg["RAM - Static and Dynamic"]["historical_marks"] == 11.0  # 6.0 + 5.0 (duplicate excluded!)
        assert agg["Moore and Mealy Machines"]["historical_marks"] is None
        assert agg["Excess-3 Code"]["historical_marks"] is None
        assert agg["Excess-3 Code"]["has_unknown_marks"] is True


def test_survival_mode_boundaries_exam_day_exclusion_preview_and_isolation(client, app):
    tok = _register_and_login(client, "exam@example.com", "Exam Student")
    s_res = client.post("/api/subjects", json={"name": "Database Systems", "subject_code": "CS-301"}, headers={"X-CSRFToken": tok})
    sid = s_res.get_json()["subject"]["id"]

    with app.app_context():
        u = User.query.filter_by(email="exam@example.com").first()
        syl_doc = _make_doc(u.id, sid, "DBMS Syllabus", "syllabus")
        an = SyllabusAnalysis(user_id=u.id, subject_id=sid, syllabus_document_id=syl_doc.id, overall_coverage=40.0, total_topics=2, covered_count=1, partial_count=0, missing_count=1)
        db.session.add(an)
        db.session.flush()
        db.session.add(SyllabusTopic(analysis_id=an.id, unit_name="Unit 1", topic_name="Normalization", coverage_score=0.25, status="partial"))
        db.session.add(SyllabusTopic(analysis_id=an.id, unit_name="Unit 2", topic_name="Transactions", coverage_score=0.80, status="covered"))
        # Strong quiz history for Transactions
        q_ids = []
        for i in range(3):
            q = QuizQuestionBank(user_id=u.id, subject_id=sid, topic_name="Transactions", difficulty="medium", question_text=f"Which ACID property ensures case {i + 1}?", options=["A", "B", "C", "D"], correct_index=1, explanation="ACID.")
            db.session.add(q)
            db.session.flush()
            q_ids.append(q.id)
        att = QuizAttempt(user_id=u.id, subject_id=sid, topic_name="Transactions", difficulty="medium", total_questions=3, correct_count=3, score_percent=100.0, status="submitted", submitted_at=datetime.now(timezone.utc))
        db.session.add(att)
        db.session.flush()
        for qid in q_ids:
            db.session.add(QuizResponse(attempt_id=att.id, question_id=qid, selected_index=1, is_correct=True))
        db.session.commit()

    today = datetime.now(timezone.utc).date()
    d7 = (today + timedelta(days=7)).isoformat()
    d8 = (today + timedelta(days=8)).isoformat()
    past = (today - timedelta(days=3)).isoformat()

    r7 = client.get(f"/api/exam-priority/overview?subject_id={sid}&exam_date={d7}&daily_hours=2.5").get_json()
    assert r7["exam_context"]["days_remaining"] == 7
    assert r7["exam_context"]["effective_survival_mode"] is True
    assert r7["exam_context"]["available_hours"] == 17.5  # 7 * 2.5 (exam day excluded!)

    r8 = client.get(f"/api/exam-priority/overview?subject_id={sid}&exam_date={d8}&daily_hours=2.5").get_json()
    assert r8["exam_context"]["days_remaining"] == 8
    assert r8["exam_context"]["effective_survival_mode"] is False

    rp = client.get(f"/api/exam-priority/overview?subject_id={sid}&exam_date={past}&daily_hours=3").get_json()
    assert rp["exam_context"]["is_past_exam"] is True
    assert rp["exam_context"]["days_remaining"] == 0
    assert rp["exam_context"]["available_hours"] == 0.0

    # Validation checks
    assert client.post("/api/exam-priority/preview", json={"total_marks": 50, "target_marks": 60}, headers={"X-CSRFToken": tok}).status_code == 400
    assert client.post("/api/exam-priority/preview", json={"daily_hours": -1}, headers={"X-CSRFToken": tok}).status_code == 400

    # Preview MUST NOT mutate StudyPlan table
    with app.app_context():
        plans_before = StudyPlan.query.count()
    prev = client.post(
        "/api/exam-priority/preview",
        json={"subject_id": sid, "exam_date": d7, "daily_hours": 1.0, "revision_reserve_hours": 0.5},
        headers={"X-CSRFToken": tok},
    )
    assert prev.status_code == 200
    assert prev.get_json()["preview"]["persisted"] is False
    with app.app_context():
        assert StudyPlan.query.count() == plans_before

    # Strong topic with no unresolved mistakes classified revision_ready
    by_topic = {t["canonical_topic"]: t for t in r7["topics"]}
    assert by_topic["Transactions"]["priority_tier"] == "revision_ready"

    # Cross-user isolation
    tok_b = _register_and_login(client, "other-exam@example.com", "Other Student")
    assert client.get(f"/api/exam-priority/overview?subject_id={sid}").status_code == 404
    assert client.post("/api/exam-priority/preview", json={"subject_id": sid}, headers={"X-CSRFToken": tok_b}).status_code == 404


def test_six_subject_including_non_cs_held_out_benchmark(app):
    """Benchmark DECA, DBMS, OS, CN, DSA, and held-out non-CS Thermodynamics."""
    with app.app_context():
        u = User(name="Bench8D", email="bench8d@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        for name in (
            "Digital Electronics",
            "Database Systems",
            "Operating Systems",
            "Computer Networks",
            "Data Structures",
            "Thermodynamics",  # held-out non-CS subject
        ):
            s = Subject(user_id=u.id, name=name)
            db.session.add(s)
            db.session.flush()
            syl_doc = _make_doc(u.id, s.id, f"{name} Syllabus", "syllabus")
            an = SyllabusAnalysis(user_id=u.id, subject_id=s.id, syllabus_document_id=syl_doc.id, overall_coverage=30.0, total_topics=1, covered_count=0, partial_count=1, missing_count=0)
            db.session.add(an)
            db.session.flush()
            topic_label = "Carnot Cycle and Entropy" if name == "Thermodynamics" else f"{name} Core Concept"
            db.session.add(SyllabusTopic(analysis_id=an.id, unit_name="Unit 1", topic_name=topic_label, coverage_score=0.3, status="partial"))
        db.session.commit()

        res = compute_exam_priorities(u.id)
        assert res["summary"]["total_topics"] == 6
        assert any(t["canonical_topic"] == "Carnot Cycle and Entropy" for t in res["topics"])
        for t in res["topics"]:
            assert 0.0 <= t["priority_score"] <= 1.0
            assert t["priority_tier"] in ("critical", "high", "medium", "low", "revision_ready")


def test_three_unit_valid_deca_syllabus_classification():
    """Verify exact separation and correct unit assignment for valid 3-unit DECA syllabus."""
    pages = [
        {
            "text_content": (
                "Unit 1: Number Systems and Codes\n"
                "Gray Code Conversion\n"
                "BCD\n"
                "Excess-3\n"
                "Unit 2: Semiconductor Memories\n"
                "RAM - Static and Dynamic\n"
                "ROM\n"
                "EPROM\n"
                "Unit 3: Sequential Circuits and FSM\n"
                "Moore and Mealy Machines\n"
                "Flip-Flops\n"
                "Counters\n"
            )
        }
    ]
    units = extract_syllabus_units_and_topics(pages)
    assert len(units) == 3
    by_unit = {u["unit_name"]: u["topics"] for u in units}
    assert by_unit["Unit 1: Number Systems and Codes"] == ["Gray Code Conversion", "BCD", "Excess-3"]
    assert by_unit["Unit 2: Semiconductor Memories"] == ["RAM - Static and Dynamic", "ROM", "EPROM"]
    assert by_unit["Unit 3: Sequential Circuits and FSM"] == ["Moore and Mealy Machines", "Flip-Flops", "Counters"]


def test_independent_priority_formula_audit_and_missing_pyq_fairness(app):
    """Audit priority formula invariants: no double-count, combined accuracy, missing PYQ re-weighting, tie order."""
    from app.models.mistake import MistakeRecord
    from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem

    with app.app_context():
        u = User(name="Formula Audit", email="formula@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()

        # Subject A: NO PYQs analyzed (missing PYQ must NOT suppress priority)
        s_nopyq = Subject(user_id=u.id, name="Operating Systems")
        db.session.add(s_nopyq)
        db.session.flush()
        d_os = _make_doc(u.id, s_nopyq.id, "OS Syl", "syllabus")
        an_os = SyllabusAnalysis(user_id=u.id, subject_id=s_nopyq.id, syllabus_document_id=d_os.id, overall_coverage=50.0, total_topics=2, covered_count=1, partial_count=0, missing_count=1)
        db.session.add(an_os)
        db.session.flush()
        db.session.add(SyllabusTopic(analysis_id=an_os.id, unit_name="Unit 1", topic_name="Deadlocks", coverage_score=0.10, status="missing"))
        db.session.add(SyllabusTopic(analysis_id=an_os.id, unit_name="Unit 1", topic_name="Paging", coverage_score=0.90, status="covered"))

        # Single wrong quiz answer on Deadlocks -> creates 1 MistakeRecord
        q1 = QuizQuestionBank(user_id=u.id, subject_id=s_nopyq.id, topic_name="Deadlocks", difficulty="medium", question_text="What causes deadlock?", options=["A", "B", "C", "D"], correct_index=0, explanation="Coffman.")
        db.session.add(q1)
        db.session.flush()
        att_one = QuizAttempt(user_id=u.id, subject_id=s_nopyq.id, topic_name="Deadlocks", difficulty="medium", total_questions=1, correct_count=0, score_percent=0.0, status="submitted", submitted_at=datetime.now(timezone.utc))
        db.session.add(att_one)
        db.session.flush()
        db.session.add(QuizResponse(attempt_id=att_one.id, question_id=q1.id, selected_index=1, is_correct=False))
        db.session.add(MistakeRecord(user_id=u.id, subject_id=s_nopyq.id, canonical_topic="Deadlocks", fingerprint="fp-deadlock-1", question_text="What causes deadlock?", options=["A", "B", "C", "D"], correct_index=0, correct_answer_text="A", mistake_count=1, status="unresolved"))

        # 20 independent wrong/mixed attempts on Paging (complete notes, poor performance)
        p_att = QuizAttempt(user_id=u.id, subject_id=s_nopyq.id, topic_name="Paging", difficulty="medium", total_questions=20, correct_count=4, score_percent=20.0, status="submitted", submitted_at=datetime.now(timezone.utc))
        db.session.add(p_att)
        db.session.flush()
        for i in range(20):
            qp = QuizQuestionBank(user_id=u.id, subject_id=s_nopyq.id, topic_name="Paging", difficulty="medium", question_text=f"Paging Q{i}?", options=["A", "B", "C", "D"], correct_index=0, explanation="Paging.")
            db.session.add(qp)
            db.session.flush()
            db.session.add(QuizResponse(attempt_id=p_att.id, question_id=qp.id, selected_index=(0 if i < 4 else 1), is_correct=(i < 4)))

        db.session.commit()

        before = compute_exam_priorities(u.id, subject_id=s_nopyq.id)
        by_t = {t["canonical_topic"]: t for t in before["topics"]}

        # Missing PYQs are honestly flagged and do NOT suppress learning_gap
        assert by_t["Deadlocks"]["pyq_evidence"]["pyq_available"] is False
        assert by_t["Deadlocks"]["score_breakdown"]["pyq_available"] is False
        # Single wrong answer is dampened: weakness = 1.0 * (1/3) = 0.333 (NOT 0.533 double-count!)
        assert abs(by_t["Deadlocks"]["score_breakdown"]["learning_gap"] - 0.333) <= 0.01
        # 20 independent attempts at 20% acc has full confidence: learning_gap = 0.80
        assert abs(by_t["Paging"]["score_breakdown"]["learning_gap"] - 0.80) <= 0.01
        assert by_t["Paging"]["priority_score"] > by_t["Deadlocks"]["priority_score"]

        # Connected lifecycle: add 3 independent CORRECT adaptive answers on Deadlocks
        sess = AdaptiveSession(user_id=u.id, subject_id=s_nopyq.id, focus_topic="Deadlocks", selected_difficulty="medium", requested_count=3, actual_count=3, status="completed", completed_at=datetime.now(timezone.utc))
        db.session.add(sess)
        db.session.flush()
        for i in range(3):
            db.session.add(AdaptiveSessionItem(
                session_id=sess.id,
                order_index=i + 1,
                subject_id=s_nopyq.id,
                canonical_topic="Deadlocks",
                question_text=f"Deadlock transfer Q{i}?",
                fingerprint=f"fp-dl-adp-{i}",
                options=["A", "B", "C", "D"],
                correct_index=0,
                selected_index=0,
                is_correct=True,
                is_identical_retry=False,
                submitted_at=datetime.now(timezone.utc),
            ))
        db.session.commit()

        after = compute_exam_priorities(u.id, subject_id=s_nopyq.id)
        dl_after = {t["canonical_topic"]: t for t in after["topics"]}["Deadlocks"]
        # Combined independent accuracy: 3 correct / 4 total = 75.0% (NOT stuck at 0%!)
        assert dl_after["independent_attempts_total"] == 4
        assert dl_after["effective_accuracy"] == 75.0
        assert dl_after["priority_score"] < by_t["Deadlocks"]["priority_score"]

