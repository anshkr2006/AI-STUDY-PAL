"""Backend unit and API integration tests for Phase 8F.1 — Read-Only Exam Readiness Evidence."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy import event

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession
from app.models.mock_exam import (
    MockExam,
    MockExamAttempt,
    MockExamQuestion,
    MockExamResponse,
    MockExamSection,
)
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard, RevisionLog
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.services.mistake_service import (
    compute_question_fingerprint,
    record_quiz_attempt_mistakes,
)
from app.services.readiness_engine import compute_subject_readiness


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-readiness-secret-key"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _create_user(email: str, name: str = "Student") -> User:
    u = User(name=name, email=email)
    u.set_password("StrongPass123!")
    db.session.add(u)
    db.session.flush()
    return u


def _login(client, email: str, password: str = "StrongPass123!"):
    csrf_resp = client.get("/api/auth/csrf-token")
    token = csrf_resp.get_json()["csrf_token"]
    resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-CSRFToken": token},
    )
    assert resp.status_code == 200


def _create_subject(user_id: int, name: str = "Digital Electronics", code: str = "EC201") -> Subject:
    s = Subject(user_id=user_id, name=name, subject_code=code, semester="Sem 3")
    db.session.add(s)
    db.session.flush()
    return s


def _add_syllabus(user_id: int, subject_id: int, topics: list[tuple[str, str, float | None]]) -> SyllabusAnalysis:
    doc = StudyDocument(
        user_id=user_id,
        subject_id=subject_id,
        title="Syllabus PDF",
        category="syllabus",
        original_filename="syllabus.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_size=100,
        page_count=1,
        extraction_status="completed",
    )
    db.session.add(doc)
    db.session.flush()
    scores = [sc for _, _, sc in topics if sc is not None]
    overall = round((sum(scores) / len(scores)) * 100.0, 1) if scores else 0.0
    an = SyllabusAnalysis(
        user_id=user_id,
        subject_id=subject_id,
        syllabus_document_id=doc.id,
        note_document_ids=[],
        overall_coverage=overall,
        covered_count=sum(1 for _, st, _ in topics if st == "covered"),
        partial_count=sum(1 for _, st, _ in topics if st == "partial"),
        missing_count=sum(1 for _, st, _ in topics if st == "missing"),
        total_topics=len(topics),
        method_used="tfidf",
    )
    db.session.add(an)
    db.session.flush()
    for idx, (t_name, status, cov) in enumerate(topics, 1):
        db.session.add(
            SyllabusTopic(
                analysis_id=an.id,
                unit_name="Unit 1",
                unit_order=1,
                topic_name=t_name,
                status=status,
                coverage_score=cov,
            )
        )
    db.session.flush()
    return an


def _add_question(user_id: int, subject_id: int, topic: str, text: str, correct_idx: int = 0) -> QuizQuestionBank:
    q = QuizQuestionBank(
        user_id=user_id,
        subject_id=subject_id,
        topic_name=topic,
        difficulty="medium",
        question_text=text,
        options=["AnsA", "AnsB", "AnsC", "AnsD"],
        correct_index=correct_idx,
        explanation="Grounded explanation.",
        source_reference="Notes p.1",
    )
    db.session.add(q)
    db.session.flush()
    return q


def _add_quiz_attempt(
    user_id: int,
    subject_id: int,
    topic: str,
    responses_spec: list[tuple[QuizQuestionBank, int | None, bool | None]],
    *,
    status: str = "submitted",
    submitted_at: datetime | None = None,
) -> QuizAttempt:
    correct_cnt = sum(1 for _, _, ok in responses_spec if ok is True)
    total_cnt = len(responses_spec)
    att = QuizAttempt(
        user_id=user_id,
        subject_id=subject_id,
        topic_name=topic,
        difficulty="medium",
        total_questions=total_cnt,
        correct_count=correct_cnt,
        score_percent=round((correct_cnt / total_cnt) * 100.0, 1) if total_cnt else 0.0,
        status=status,
        submitted_at=submitted_at or datetime.now(timezone.utc),
    )
    db.session.add(att)
    db.session.flush()
    for qb, sel_idx, is_ok in responses_spec:
        db.session.add(
            QuizResponse(
                attempt_id=att.id,
                question_id=qb.id,
                selected_index=sel_idx,
                is_correct=is_ok,
            )
        )
    db.session.flush()
    return att


def _recursive_strings(obj) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k))
            out.extend(_recursive_strings(v))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_recursive_strings(item))
    elif isinstance(obj, str):
        out.append(obj)
    return out


# =========================================================================
# 01-08: AUTHORIZATION & SCOPING
# =========================================================================

def test_authorization_and_scoping(app, client):
    with app.app_context():
        u1 = _create_user("u1@test.edu", "User 1")
        u2 = _create_user("u2@test.edu", "User 2")
        s1a = _create_subject(u1.id, "DBMS", "CS301")
        s1b = _create_subject(u1.id, "OS", "CS302")
        s2 = _create_subject(u2.id, "DBMS", "CS301")
        _add_syllabus(u1.id, s1a.id, [("Normalization", "covered", 0.9)])
        _add_syllabus(u2.id, s2.id, [("Indexing", "missing", 0.0)])
        db.session.commit()
        s1a_id, s1b_id, s2_id = s1a.id, s1b.id, s2.id

    # 01 Unauthenticated -> 401
    r = client.get(f"/api/readiness/overview?subject_id={s1a_id}")
    assert r.status_code == 401

    _login(client, "u1@test.edu")
    # 02 Missing subject_id -> 400
    assert client.get("/api/readiness/overview").status_code == 400
    assert client.get("/api/readiness/overview?subject_id=").status_code == 400
    # 03 Invalid / zero / negative -> 400
    for bad in ("abc", "0", "-5", "1.5"):
        assert client.get(f"/api/readiness/overview?subject_id={bad}").status_code == 400
    # 04 Duplicate subject_id -> 400
    assert client.get(f"/api/readiness/overview?subject_id={s1a_id}&subject_id={s1b_id}").status_code == 400
    # 05 Unknown subject -> 404
    assert client.get("/api/readiness/overview?subject_id=999999").status_code == 404
    # 06 Another user's subject -> 404 (even with identical name)
    assert client.get(f"/api/readiness/overview?subject_id={s2_id}").status_code == 404

    # 07 & 08 Strict isolation between users and between same user's subjects
    d1a = client.get(f"/api/readiness/overview?subject_id={s1a_id}").get_json()
    d1b = client.get(f"/api/readiness/overview?subject_id={s1b_id}").get_json()
    assert d1a["subject"]["name"] == "DBMS"
    assert d1a["syllabus_coverage"]["analyzed"] is True
    assert d1b["subject"]["name"] == "OS"
    assert d1b["syllabus_coverage"]["analyzed"] is False


# =========================================================================
# 09-17: COVERAGE & ASSESSMENT BREADTH
# =========================================================================

def test_coverage_and_breadth_invariants(app, client):
    with app.app_context():
        u = _create_user("breadth@test.edu")
        s_empty = _create_subject(u.id, "Empty")
        s_full_no_prac = _create_subject(u.id, "CoveredOnly")
        _add_syllabus(u.id, s_full_no_prac.id, [("T1", "covered", 1.0), ("T2", "covered", 1.0)])

        s_no_notes = _create_subject(u.id, "NoNotesStrong")
        q1 = _add_question(u.id, s_no_notes.id, "Logic Gates", "Q1?")
        q2 = _add_question(u.id, s_no_notes.id, "Logic Gates", "Q2?")
        q3 = _add_question(u.id, s_no_notes.id, "Logic Gates", "Q3?")
        _add_quiz_attempt(u.id, s_no_notes.id, "Logic Gates", [(q1, 0, True), (q2, 0, True), (q3, 0, True)])

        # Continuous mean check: (0.90 + 0.50 + 0.10) / 3 = 0.50 -> 50.0% (NOT 1/3 = 33.3%)
        s_cont = _create_subject(u.id, "Continuous")
        _add_syllabus(
            u.id,
            s_cont.id,
            [("RAM - Static and Dynamic", "covered", 0.90), ("Gray Code Conversion", "partial", 0.50), ("K-Maps", "missing", 0.10)],
        )

        # 20 syllabus topics, 1 topic with 3/3 distinct Qs, plus out-of-syllabus topic & alias
        s_20 = _create_subject(u.id, "TwentyTopics")
        topics_20 = [(f"Topic {i}", "covered", 0.8) for i in range(1, 20)] + [("RAM - Static and Dynamic", "covered", 0.9)]
        _add_syllabus(u.id, s_20.id, topics_20)
        qa = _add_question(u.id, s_20.id, "RAM - Static and Dynamic", "RAM Q1?")
        qb = _add_question(u.id, s_20.id, "RAM - Static and Dynamic", "RAM Q2?")
        qc = _add_question(u.id, s_20.id, "sram vs ram", "RAM Q3?")  # alias -> should resolve to RAM - Static and Dynamic
        q_out = _add_question(u.id, s_20.id, "Quantum Computing Extra", "Out of syllabus?")
        _add_quiz_attempt(u.id, s_20.id, "RAM - Static and Dynamic", [(qa, 0, True), (qb, 0, True)])
        _add_quiz_attempt(u.id, s_20.id, "sram vs ram", [(qc, 0, True)])
        _add_quiz_attempt(u.id, s_20.id, "Quantum Computing Extra", [(q_out, 0, True)])
        db.session.commit()

        ids = (s_empty.id, s_full_no_prac.id, s_no_notes.id, s_cont.id, s_20.id)

    _login(client, "breadth@test.edu")
    # 09 Empty subject
    d_empty = client.get(f"/api/readiness/overview?subject_id={ids[0]}").get_json()
    assert d_empty["syllabus_coverage"]["analyzed"] is False
    assert d_empty["syllabus_coverage"]["overall_percent"] is None
    assert d_empty["practice_evidence"]["accuracy_percent"] is None
    assert d_empty["assessment_breadth"]["assessed_percent"] is None
    assert d_empty["topic_mastery"]["weak"] == 0

    # 10 Full notes, zero practice
    d_cov = client.get(f"/api/readiness/overview?subject_id={ids[1]}").get_json()
    assert d_cov["syllabus_coverage"]["overall_percent"] == 100.0
    assert d_cov["practice_evidence"]["qualifying_questions"] == 0
    assert d_cov["practice_evidence"]["accuracy_percent"] is None
    assert d_cov["topic_mastery"]["weak"] == 0

    # 11 & 14 No syllabus denominator -> null breadth, valid practice preserved
    d_no = client.get(f"/api/readiness/overview?subject_id={ids[2]}").get_json()
    assert d_no["assessment_breadth"]["assessed_percent"] is None
    assert d_no["practice_evidence"]["accuracy_percent"] == 100.0
    assert d_no["topic_mastery"]["strong"] == 1

    # 12 & 17 Continuous coverage & RAM vs Gray Code distinct
    d_cont = client.get(f"/api/readiness/overview?subject_id={ids[3]}").get_json()
    assert d_cont["syllabus_coverage"]["overall_percent"] == 50.0
    names = [t["canonical_topic"] for t in d_cont["topic_mastery"]["topics"]]
    assert "RAM - Static and Dynamic" in names and "Gray Code Conversion" in names

    # 13, 15, 16: 1/20 = 5.0%, out-of-syllabus excluded from breadth, alias merged
    d_20 = client.get(f"/api/readiness/overview?subject_id={ids[4]}").get_json()
    b = d_20["assessment_breadth"]
    assert b["total_syllabus_topics"] == 20
    assert b["assessed_syllabus_topics"] == 1
    assert b["unassessed_syllabus_topics"] == 19
    assert b["sufficiently_assessed_topics"] == 1
    assert b["assessed_percent"] == 5.0
    assert b["sufficiently_assessed_percent"] == 5.0
    assert 0 <= b["sufficiently_assessed_topics"] <= b["assessed_syllabus_topics"] <= b["total_syllabus_topics"]
    assert b["assessed_syllabus_topics"] + b["unassessed_syllabus_topics"] == b["total_syllabus_topics"]


# =========================================================================
# 18-31: PRACTICE, MASTERY, RETRIES, REPEATED EXPOSURE & STALENESS
# =========================================================================

@pytest.mark.parametrize(
    "outcomes,expected_status,expected_acc",
    [
        ([True], "developing", 100.0),               # 18: 1/1 -> developing
        ([True, True], "developing", 100.0),         # 19: 2/2 -> developing
        ([True, True, True], "strong", 100.0),       # 20: 3/3 -> strong
        ([True, True, True, True, False], "strong", 80.0),  # 21: 4/5 -> 80% strong
        ([True, False], "weak", 50.0),               # 22: 1/2 -> 50% (<60 weak)
        ([False, True, True, True], "developing", 75.0),    # 23: 3/4 -> 75% developing
    ],
)
def test_mastery_thresholds_parameterized(app, outcomes, expected_status, expected_acc):
    with app.app_context():
        u = _create_user(f"m_{len(outcomes)}_{expected_status}@test.edu")
        s = _create_subject(u.id)
        _add_syllabus(u.id, s.id, [("Flip-Flops", "covered", 0.8)])
        spec = []
        for idx, ok in enumerate(outcomes):
            q = _add_question(u.id, s.id, "Flip-Flops", f"Unique Q{idx}?")
            spec.append((q, 0 if ok else 1, ok))
        _add_quiz_attempt(u.id, s.id, "Flip-Flops", spec)
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id)
        t = res["topic_mastery"]["topics"][0]
        assert t["mastery_status"] == expected_status
        assert t["accuracy_percent"] == expected_acc
        assert t["distinct_question_count"] == len(outcomes)


def test_retries_repeated_exposures_unsubmitted_unanswered_and_staleness(app):
    with app.app_context():
        u = _create_user("indep@test.edu")
        s = _create_subject(u.id)
        _add_syllabus(u.id, s.id, [("Mux", "covered", 0.9), ("OldTopic", "covered", 0.9)])

        # 26 & 27: Same question answered 5 times (same ID + duplicate content under new ID)
        q_orig = _add_question(u.id, s.id, "Mux", "What is a Multiplexer?")
        q_dup_content = _add_question(u.id, s.id, "Mux", "What is a Multiplexer?")
        for _ in range(4):
            _add_quiz_attempt(u.id, s.id, "Mux", [(q_orig, 0, True)])
        _add_quiz_attempt(u.id, s.id, "Mux", [(q_dup_content, 0, True)])

        # 24 & 28: Adaptive identical retry & unsubmitted quiz attempt excluded
        adp = AdaptiveSession(user_id=u.id, subject_id=s.id, focus_topic="Mux", requested_count=2, actual_count=2, status="completed")
        db.session.add(adp)
        db.session.flush()
        db.session.add(
            AdaptiveSessionItem(
                session_id=adp.id,
                order_index=0,
                subject_id=s.id,
                canonical_topic="Mux",
                question_text="Identical retry Q?",
                options=["A", "B"],
                correct_index=0,
                is_identical_retry=True,
                fingerprint="fp_retry",
                selected_index=0,
                is_correct=True,
                submitted_at=datetime.now(timezone.utc),
            )
        )
        # Unsubmitted quiz attempt should be excluded
        q_unsub = _add_question(u.id, s.id, "Mux", "Unsubmitted Q?")
        _add_quiz_attempt(u.id, s.id, "Mux", [(q_unsub, 0, True)], status="in_progress")

        # 29: Unanswered ordinary quiz question counted in denominator & flagged in unanswered_count
        q_blank = _add_question(u.id, s.id, "Mux", "Skipped Q?")
        _add_quiz_attempt(u.id, s.id, "Mux", [(q_blank, None, None)])

        # 31: Stale strong topic (>14 days ago)
        eval_now = datetime.now(timezone.utc)
        old_dt = eval_now - timedelta(days=20)
        o1 = _add_question(u.id, s.id, "OldTopic", "Old Q1?")
        o2 = _add_question(u.id, s.id, "OldTopic", "Old Q2?")
        o3 = _add_question(u.id, s.id, "OldTopic", "Old Q3?")
        _add_quiz_attempt(u.id, s.id, "OldTopic", [(o1, 0, True), (o2, 0, True), (o3, 0, True)], submitted_at=old_dt)
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=eval_now)
        pe = res["practice_evidence"]
        assert pe["excluded_identical_retries"] == 1
        assert pe["unanswered_count"] == 1
        assert pe["distinct_question_count"] == 5  # 1 Mux + 1 blank + 3 OldTopic
        assert pe["independence_verification_status"] == "repeated_exposures_detected"

        mux = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "Mux")
        assert mux["distinct_question_count"] == 2  # q_orig & q_dup_content merged by fingerprint + q_blank
        assert mux["distinct_answered_question_count"] == 1  # q_blank is NOT answered!
        assert mux["evidence_sufficiency"] == "repeated_only"
        assert mux["mastery_supported_by_distinct_evidence"] is False
        assert res["assessment_breadth"]["sufficiently_assessed_topics"] == 1  # Only OldTopic has >=3 distinct answered!

        old_t = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "OldTopic")
        assert old_t["mastery_status"] == "strong"
        assert old_t["stale_evidence"] is True
        assert res["topic_mastery"]["stale_topics_count"] == 1


# =========================================================================
# 32-35: MISTAKES & REVISION
# =========================================================================

def test_mistakes_and_revision_boundaries(app):
    with app.app_context():
        u = _create_user("rev@test.edu")
        s = _create_subject(u.id)
        _add_syllabus(u.id, s.id, [("K-Map", "covered", 0.9)])
        q = _add_question(u.id, s.id, "K-Map", "K-Map wrong Q?")
        att = _add_quiz_attempt(u.id, s.id, "K-Map", [(q, 1, False)])
        record_quiz_attempt_mistakes(att)

        eval_now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
        today = eval_now.date()
        c_over = RevisionCard(user_id=u.id, subject_id=s.id, topic_name="K-Map", front_prompt="F1", back_answer="B1", next_review_date=today - timedelta(days=2), last_reviewed_at=eval_now - timedelta(days=5))
        c_today = RevisionCard(user_id=u.id, subject_id=s.id, topic_name="K-Map", front_prompt="F2", back_answer="B2", next_review_date=today)
        c_future = RevisionCard(user_id=u.id, subject_id=s.id, topic_name="K-Map", front_prompt="F3", back_answer="B3", next_review_date=today + timedelta(days=3))
        db.session.add_all([c_over, c_today, c_future])
        db.session.flush()
        db.session.add(RevisionLog(card_id=c_over.id, user_id=u.id, quality=4, new_interval_days=3))
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=eval_now)
        assert res["mistakes_summary"]["unresolved"] == 1
        assert res["mistakes_summary"]["reopened_count"] is None
        assert res["practice_evidence"]["qualifying_questions"] == 1  # mistake & revision do NOT inflate
        assert res["revision_summary"]["total_cards"] == 3
        assert res["revision_summary"]["overdue_cards"] == 1
        assert res["revision_summary"]["due_today_cards"] == 1
        assert res["revision_summary"]["due_cards"] == 2
        assert res["revision_summary"]["review_count"] == 1


# =========================================================================
# 36-47 & 51-53: MOCK EXAMS, PRIVACY, NON-MUTATION & DELETED SUBJECTS
# =========================================================================

def test_mock_exams_privacy_and_strict_read_only(app, client):
    with app.app_context():
        u = _create_user("mock@test.edu")
        s = _create_subject(u.id, "Computer Networks", "CS401")
        s_del = _create_subject(u.id, "Computer Networks", "CS401-OLD")

        # Finalized 7-mark mock exam (1 wrong MCQ -0.25, 2 blanks, 1 est desc 2.72/4 -> 2.47/7 = 35.3%)
        exam = MockExam(
            user_id=u.id,
            subject_id=s.id,
            subject_name_snapshot=s.name,
            title="CN Mock",
            mode="custom",
            difficulty="medium",
            duration_minutes=30,
            total_marks=7.0,
            negative_marking_enabled=True,
            negative_mark_penalty=0.25,
            score_floor_zero=True,
        )
        db.session.add(exam)
        db.session.flush()
        att = MockExamAttempt(
            exam_id=exam.id,
            user_id=u.id,
            status="submitted",
            started_at=datetime.now(timezone.utc) - timedelta(minutes=20),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            submitted_at=datetime.now(timezone.utc),
            result_summary={
                "total_earned_marks": 2.47,
                "maximum_marks": 7.0,
                "marks_percent": 35.3,
                "negative_marks_deducted": 0.25,
                "total_questions": 4,
                "attempted_questions": 2,
                "attempt_rate_percent": 50.0,
                "mcq_total": 3,
                "mcq_attempted": 1,
                "mcq_correct": 0,
                "objective_accuracy_percent": 0.0,
                "estimated_descriptive_marks": 2.72,
                "descriptive_max_marks": 4.0,
                "pending_review_marks": 0.0,
            },
        )
        db.session.add(att)

        # Active exam + past-deadline unfinalized exam with SECRET sentinels
        active_exam = MockExam(user_id=u.id, subject_id=s.id, subject_name_snapshot=s.name, title="Active Secret", mode="custom", difficulty="medium", duration_minutes=30, total_marks=5.0)
        db.session.add(active_exam)
        db.session.flush()
        sec = MockExamSection(exam_id=active_exam.id, order_index=0, name="Sec A", question_type="mcq", marks_per_question=1.0, total_marks=5.0)
        db.session.add(sec)
        db.session.flush()
        mq = MockExamQuestion(
            exam_id=active_exam.id,
            section_id=sec.id,
            order_index=0,
            question_type="mcq",
            canonical_topic="TCP",
            marks=1.0,
            question_text="SENTINEL_QUESTION_TEXT",
            options=["SENTINEL_OPT_0", "SENTINEL_OPT_1"],
            correct_index=1,
            model_answer="SENTINEL_MODEL_ANSWER",
            explanation="SENTINEL_EXPLANATION",
            rubric_json={"secret": "SENTINEL_RUBRIC"},
            source_reference="SENTINEL_SOURCE_EXCERPT",
            fingerprint="sentinel-fp-001",
        )
        db.session.add(mq)
        db.session.flush()
        active_att = MockExamAttempt(
            exam_id=active_exam.id,
            user_id=u.id,
            status="in_progress",
            started_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=25),
        )
        db.session.add(active_att)
        db.session.flush()
        db.session.add(MockExamResponse(attempt_id=active_att.id, question_id=mq.id, selected_index=0, descriptive_text="SENTINEL_STUDENT_TEXT"))

        # Past-deadline unfinalized attempt (must NOT be finalized by readiness GET!)
        expired_unfinal = MockExamAttempt(
            exam_id=active_exam.id,
            user_id=u.id,
            status="in_progress",
            started_at=datetime.now(timezone.utc) - timedelta(hours=2),
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.session.add(expired_unfinal)

        # Abandoned attempt (excluded)
        db.session.add(MockExamAttempt(exam_id=active_exam.id, user_id=u.id, status="abandoned", started_at=datetime.now(timezone.utc), expires_at=datetime.now(timezone.utc)))

        # Deleted subject mock exam (subject_id -> None) must NEVER leak into s
        del_exam = MockExam(user_id=u.id, subject_id=None, subject_name_snapshot="Computer Networks", title="Deleted Subj Exam", mode="custom", difficulty="medium", duration_minutes=30, total_marks=10.0)
        db.session.add(del_exam)
        db.session.flush()
        db.session.add(MockExamAttempt(exam_id=del_exam.id, user_id=u.id, status="submitted", started_at=datetime.now(timezone.utc), expires_at=datetime.now(timezone.utc), submitted_at=datetime.now(timezone.utc) + timedelta(seconds=10), result_summary={"total_earned_marks": 10.0, "maximum_marks": 10.0, "marks_percent": 100.0}))
        db.session.delete(s_del)
        db.session.commit()

        sid = s.id
        exp_id = expired_unfinal.id

    _login(client, "mock@test.edu")

    # Instrument SQLAlchemy to forbid any INSERT / UPDATE / DELETE during readiness GET
    writes: list[str] = []

    def _on_sql(_conn, _cursor, statement, _params, _ctx, _many):
        head = statement.lstrip().split(" ", 1)[0].upper()
        if head in ("INSERT", "UPDATE", "DELETE", "REPLACE"):
            writes.append(statement)

    with app.app_context():
        event.listen(db.engine, "before_cursor_execute", _on_sql)
        try:
            r1 = client.get(f"/api/readiness/overview?subject_id={sid}")
            r2 = client.get(f"/api/readiness/overview?subject_id={sid}")
        finally:
            event.remove(db.engine, "before_cursor_execute", _on_sql)

        assert r1.status_code == 200
        assert r1.get_json() == r2.get_json()
        assert writes == [], f"Unexpected DB writes during read-only endpoint: {writes}"

        # Past-deadline unfinalized attempt remains untouched
        assert db.session.get(MockExamAttempt, exp_id).status == "in_progress"

    data = r1.get_json()
    ms = data["mock_exams_summary"]
    assert ms["finalized_attempts"] == 1
    assert ms["active_attempts"] == 1
    assert ms["expired_pending_finalization_count"] == 1
    assert ms["latest_total_earned_marks"] == 2.47
    assert ms["latest_maximum_marks"] == 7.0
    assert ms["latest_marks_percent"] == 35.3
    assert ms["latest_objective_accuracy_percent"] == 0.0
    assert ms["latest_negative_deducted"] == 0.25
    assert ms["latest_blank_objective"] == 2
    assert ms["latest_estimated_descriptive_marks"] == 2.72
    assert ms["descriptive_is_estimated"] is True
    assert data["practice_evidence"]["qualifying_questions"] == 0  # Mock-only keeps practice null

    # 52: Recursive sentinel check
    joined = " ".join(_recursive_strings(data))
    for sentinel in (
        "SENTINEL_QUESTION_TEXT",
        "SENTINEL_OPT_0",
        "SENTINEL_MODEL_ANSWER",
        "SENTINEL_EXPLANATION",
        "SENTINEL_RUBRIC",
        "SENTINEL_SOURCE_EXCERPT",
        "SENTINEL_STUDENT_TEXT",
    ):
        assert sentinel not in joined


# =========================================================================
# 48-50 & 55: PYQ CONTEXT AND QUERY GROWTH SCALING
# =========================================================================

def test_pyq_dedup_and_query_count_scaling(app):
    with app.app_context():
        u = _create_user("scale@test.edu")
        s_small = _create_subject(u.id, "Small")
        s_large = _create_subject(u.id, "Large")

        # Repeated analysis of same document_id + unknown marks + OR option
        doc = StudyDocument(user_id=u.id, subject_id=s_small.id, title="PYQ 2024", category="pyq", original_filename="p.pdf", stored_filename=f"{uuid.uuid4().hex}.pdf", mime_type="application/pdf", file_size=50, page_count=1, extraction_status="completed")
        db.session.add(doc)
        db.session.flush()
        pa = PyqAnalysis(user_id=u.id, subject_id=s_small.id, document_ids=[doc.id], total_questions=2, repeated_groups_count=0)
        db.session.add(pa)
        db.session.flush()
        db.session.add(PyqQuestion(analysis_id=pa.id, document_id=doc.id, document_title="PYQ 2024", question_text="Explain SRAM or explain DRAM.", marks=None, topic_name="RAM"))
        db.session.add(PyqQuestion(analysis_id=pa.id, document_id=doc.id, document_title="PYQ 2024", question_text="Define Gray Code.", marks=4.0, topic_name="Gray"))

        # Large subject: 25 topics, 10 quiz attempts (30 responses)
        _add_syllabus(u.id, s_large.id, [(f"UnitTopic {i}", "covered", 0.8) for i in range(1, 26)])
        for i in range(1, 11):
            qs = [_add_question(u.id, s_large.id, f"UnitTopic {i}", f"LQ {i}_{j}?") for j in range(3)]
            _add_quiz_attempt(u.id, s_large.id, f"UnitTopic {i}", [(q, 0, True) for q in qs])
        db.session.commit()

        def count_queries(fn):
            cnt = 0
            def _cb(*_args):
                nonlocal cnt
                cnt += 1
            event.listen(db.engine, "before_cursor_execute", _cb)
            try:
                res = fn()
            finally:
                event.remove(db.engine, "before_cursor_execute", _cb)
            return cnt, res

        q_small, res_small = count_queries(lambda: compute_subject_readiness(u.id, s_small.id))
        q_large, res_large = count_queries(lambda: compute_subject_readiness(u.id, s_large.id))

        assert res_small["pyq_context"]["analyzed_papers"] == 1
        assert res_small["pyq_context"]["has_unknown_marks"] is True
        assert res_small["pyq_context"]["has_optional_choices"] is True
        assert res_large["assessment_breadth"]["total_syllabus_topics"] == 25
        assert res_large["assessment_breadth"]["assessed_syllabus_topics"] == 10
        # Bulk queries keep query count bounded (O(1) with respect to topic/question count)
        assert q_small <= 30 and q_large <= 35, f"Unexpected query growth: small={q_small}, large={q_large}"


# =========================================================================
# PHASE 8F.1A: DIAGNOSTIC INTEGRITY, FINGERPRINTS, TIME & N+1 REGRESSION
# =========================================================================

def test_repeated_masking_weakness_first_response_and_corroboration(app):
    """8x repeated Q_A correct + 2x distinct Q_B, Q_C wrong -> 80.0% historical, 33.3% first-response, NOT corroborated."""
    with app.app_context():
        u = _create_user("mask@test.edu")
        s = _create_subject(u.id, "OS")
        _add_syllabus(u.id, s.id, [("Scheduling", "covered", 0.9)])
        qa = _add_question(u.id, s.id, "Scheduling", "What is FCFS?")
        qb = _add_question(u.id, s.id, "Scheduling", "What is SJF?")
        qc = _add_question(u.id, s.id, "Scheduling", "What is Round Robin?")
        t0 = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        for i in range(8):
            _add_quiz_attempt(u.id, s.id, "Scheduling", [(qa, 0, True)], submitted_at=t0 + timedelta(minutes=i))
        _add_quiz_attempt(u.id, s.id, "Scheduling", [(qb, 1, False), (qc, 1, False)], submitted_at=t0 + timedelta(minutes=20))
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=t0 + timedelta(hours=1))
        pe = res["practice_evidence"]
        assert pe["qualifying_questions"] == 10
        assert pe["answered_count"] == 10
        assert pe["correct_count"] == 8
        assert pe["incorrect_count"] == 2
        assert pe["accuracy_percent"] == 80.0
        assert pe["answered_accuracy_percent"] == 80.0
        assert pe["distinct_answered_question_count"] == 3
        assert pe["repeated_answered_exposure_count"] == 7
        assert pe["first_response_correct_count"] == 1
        assert pe["verified_first_response_count"] == 3
        assert pe["first_response_accuracy_percent"] == 33.3

        t = res["topic_mastery"]["topics"][0]
        assert t["mastery_status"] == "strong"
        assert t["mastery_supported_by_distinct_evidence"] is False


def test_blank_only_mixed_blanks_and_blank_then_answered(app):
    with app.app_context():
        u = _create_user("blanks@test.edu")
        s = _create_subject(u.id, "DECA")
        _add_syllabus(u.id, s.id, [("AllBlank", "covered", 0.8), ("Mixed", "covered", 0.8), ("BlankThenAns", "covered", 0.8)])

        # 3 distinct blank questions -> NOT assessed in breadth, answered_accuracy=None
        for i in range(3):
            q = _add_question(u.id, s.id, "AllBlank", f"Blank Q{i}?")
            _add_quiz_attempt(u.id, s.id, "AllBlank", [(q, None, None)])

        # 2 answered correct + 3 blanks -> qualifying=5, answered=2, unanswered=3, acc=40.0%, ans_acc=100.0%
        m_spec = [(_add_question(u.id, s.id, "Mixed", f"MA{i}?"), 0, True) for i in range(2)]
        m_spec += [(_add_question(u.id, s.id, "Mixed", f"MB{i}?"), None, None) for i in range(3)]
        _add_quiz_attempt(u.id, s.id, "Mixed", m_spec)

        # Blank presentation followed by first real wrong answer to same Q
        t0 = datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)
        qb = _add_question(u.id, s.id, "BlankThenAns", "First blank then wrong?")
        _add_quiz_attempt(u.id, s.id, "BlankThenAns", [(qb, None, None)], submitted_at=t0)
        _add_quiz_attempt(u.id, s.id, "BlankThenAns", [(qb, 1, False)], submitted_at=t0 + timedelta(minutes=5))
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=t0 + timedelta(hours=1))
        b = res["assessment_breadth"]
        assert b["topics_with_exposure"] == 3
        assert b["assessed_syllabus_topics"] == 2  # AllBlank excluded!
        assert b["unassessed_syllabus_topics"] == 1

        all_b = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "AllBlank")
        assert all_b["answered_count"] == 0
        assert all_b["unanswered_count"] == 3
        assert all_b["answered_accuracy_percent"] is None
        assert all_b["distinct_answered_question_count"] == 0
        assert all_b["evidence_sufficiency"] == "none"

        mixed = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "Mixed")
        assert mixed["qualifying_questions"] == 5
        assert mixed["answered_count"] == 2
        assert mixed["unanswered_count"] == 3
        assert mixed["accuracy_percent"] == 40.0
        assert mixed["answered_accuracy_percent"] == 100.0

        bta = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "BlankThenAns")
        assert bta["verified_first_response_count"] == 1
        assert bta["first_response_correct_count"] == 0
        assert bta["first_response_accuracy_percent"] == 0.0


def test_cross_module_fingerprint_reordered_options_unverifiable_and_ambiguous(app):
    with app.app_context():
        u = _create_user("fp@test.edu")
        s = _create_subject(u.id, "Networks")
        _add_syllabus(u.id, s.id, [("TCP", "covered", 0.9), ("UDP", "covered", 0.9), ("Legacy", "covered", 0.9)])

        # Same question in Quiz (options=[AnsA, AnsB], idx=0) & Adaptive (reordered options=[AnsB, AnsA], idx=1)
        t0 = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        q_tcp = _add_question(u.id, s.id, "TCP", "What is Three-Way Handshake?", correct_idx=0)
        _add_quiz_attempt(u.id, s.id, "TCP", [(q_tcp, 1, False)], submitted_at=t0)  # wrong first

        adp = AdaptiveSession(user_id=u.id, subject_id=s.id, focus_topic="TCP", requested_count=1, actual_count=1, status="completed")
        db.session.add(adp)
        db.session.flush()
        db.session.add(
            AdaptiveSessionItem(
                session_id=adp.id, order_index=0, subject_id=s.id, canonical_topic="TCP",
                question_text="  what is three-way handshake? ",
                options=["AnsB", "AnsA", "AnsC", "AnsD"], correct_index=1,  # same correct answer "AnsA"!
                is_identical_retry=False, fingerprint="different_raw_fp",
                selected_index=1, is_correct=True, submitted_at=t0 + timedelta(minutes=10),
            )
        )

        # Equally timed conflicting observations -> ambiguous first response
        q_udp = _add_question(u.id, s.id, "UDP", "What is UDP?")
        _add_quiz_attempt(u.id, s.id, "UDP", [(q_udp, 0, True)], submitted_at=t0)
        _add_quiz_attempt(u.id, s.id, "UDP", [(q_udp, 1, False)], submitted_at=t0)

        # Historical aggregate-only QuizAttempt without QuizResponse rows
        db.session.add(
            QuizAttempt(
                user_id=u.id, subject_id=s.id, topic_name="Legacy", difficulty="medium",
                total_questions=3, correct_count=3, score_percent=100.0, status="submitted",
                submitted_at=t0,
            )
        )
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=t0 + timedelta(hours=1))
        tcp = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "TCP")
        assert tcp["qualifying_questions"] == 2
        assert tcp["distinct_answered_question_count"] == 1  # Quiz + Adaptive reordered merged!
        assert tcp["first_response_correct_count"] == 0
        assert tcp["first_response_accuracy_percent"] == 0.0

        udp = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "UDP")
        assert udp["first_response_ambiguous_count"] == 1
        assert udp["verified_first_response_count"] == 0
        assert udp["first_response_accuracy_percent"] is None

        leg = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "Legacy")
        assert leg["answered_count"] is None
        assert leg["answered_accuracy_percent"] is None
        assert leg["aggregate_only_presented_count"] == 3
        assert leg["unverifiable_answered_count"] == 0
        assert leg["distinct_answered_question_count"] == 0
        assert leg["evidence_sufficiency"] == "unverifiable"
        assert leg["mastery_supported_by_distinct_evidence"] is None
        assert any(lim["code"] == "aggregate_only_quiz_history" for lim in res["data_limitations"])


def test_time_boundaries_staleness_revision_and_mock_expiry(app):
    with app.app_context():
        u = _create_user("time@test.edu")
        s = _create_subject(u.id, "TimeSubj")
        _add_syllabus(u.id, s.id, [("T14", "covered", 0.9), ("T15", "covered", 0.9)])
        eval_now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
        today = eval_now.date()

        q14 = _add_question(u.id, s.id, "T14", "Q14?")
        q15 = _add_question(u.id, s.id, "T15", "Q15?")
        _add_quiz_attempt(u.id, s.id, "T14", [(q14, 0, True)], submitted_at=eval_now - timedelta(days=14))
        _add_quiz_attempt(u.id, s.id, "T15", [(q15, 0, True)], submitted_at=eval_now - timedelta(days=15))

        db.session.add_all([
            RevisionCard(user_id=u.id, subject_id=s.id, topic_name="T14", front_prompt="F1", back_answer="B1", next_review_date=today - timedelta(days=1)),
            RevisionCard(user_id=u.id, subject_id=s.id, topic_name="T14", front_prompt="F2", back_answer="B2", next_review_date=today),
            RevisionCard(user_id=u.id, subject_id=s.id, topic_name="T14", front_prompt="F3", back_answer="B3", next_review_date=today + timedelta(days=1)),
        ])

        ex = MockExam(user_id=u.id, subject_id=s.id, subject_name_snapshot=s.name, title="M", mode="custom", difficulty="medium", duration_minutes=30, total_marks=5.0)
        db.session.add(ex)
        db.session.flush()
        db.session.add_all([
            MockExamAttempt(exam_id=ex.id, user_id=u.id, status="in_progress", started_at=eval_now - timedelta(minutes=29), expires_at=eval_now + timedelta(seconds=1)),
            MockExamAttempt(exam_id=ex.id, user_id=u.id, status="in_progress", started_at=eval_now - timedelta(minutes=30), expires_at=eval_now),
            MockExamAttempt(exam_id=ex.id, user_id=u.id, status="in_progress", started_at=eval_now - timedelta(minutes=31), expires_at=eval_now - timedelta(seconds=1)),
        ])
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=eval_now)
        t14 = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "T14")
        t15 = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "T15")
        assert t14["stale_evidence"] is False
        assert t15["stale_evidence"] is True
        assert res["mock_exams_summary"]["active_attempts"] == 1
        assert res["mock_exams_summary"]["expired_pending_finalization_count"] == 2


def test_controlled_query_scaling_no_n_plus_one(app):
    """Verify O(1) query count across 5 vs 50 quiz attempts in fresh SQLAlchemy sessions."""
    def measure_for(n_attempts: int) -> int:
        with app.app_context():
            db.drop_all()
            db.create_all()
            u = _create_user(f"qscale_{n_attempts}@test.edu")
            s = _create_subject(u.id, "Scale")
            _add_syllabus(u.id, s.id, [(f"T{i}", "covered", 0.8) for i in range(5)])
            qs = [_add_question(u.id, s.id, "T0", f"SQ{i}?") for i in range(3)]
            for idx in range(n_attempts):
                _add_quiz_attempt(u.id, s.id, f"T{idx % 5}", [(q, 0, True) for q in qs])
            db.session.commit()
            uid, sid = u.id, s.id
            db.session.remove()

            cnt = 0
            def _cb(*_args):
                nonlocal cnt
                cnt += 1
            event.listen(db.engine, "before_cursor_execute", _cb)
            try:
                compute_subject_readiness(uid, sid)
            finally:
                event.remove(db.engine, "before_cursor_execute", _cb)
            return cnt

    q_5 = measure_for(5)
    q_50 = measure_for(50)
    assert q_5 == q_50, f"N+1 regression detected: 5 attempts={q_5} queries, 50 attempts={q_50} queries"


# =========================================================================
# PHASE 8F.2: PERSONALIZED LEARNING INSIGHTS, TRENDS & RECOMMENDATIONS
# =========================================================================

def test_part_a_mixed_history_and_repeated_recovery_without_transfer(app):
    with app.app_context():
        u = _create_user("p8f2_mix@test.edu")
        s = _create_subject(u.id, "MixedSubj")
        _add_syllabus(u.id, s.id, [("RecoveryTopic", "covered", 0.9), ("AggTopic", "covered", 0.8)])
        t0 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)

        # 3 distinct questions initially wrong, then repeated until all 3 are right
        qs = [_add_question(u.id, s.id, "RecoveryTopic", f"RQ{i}?") for i in range(3)]
        _add_quiz_attempt(u.id, s.id, "RecoveryTopic", [(q, 1, False) for q in qs], submitted_at=t0)
        for rep in range(1, 5):
            _add_quiz_attempt(u.id, s.id, "RecoveryTopic", [(q, 0, True) for q in qs], submitted_at=t0 + timedelta(minutes=rep * 5))

        # Aggregate-only attempt on AggTopic (must NOT erase RecoveryTopic's verified evidence!)
        db.session.add(
            QuizAttempt(
                user_id=u.id, subject_id=s.id, topic_name="AggTopic", difficulty="medium",
                total_questions=4, correct_count=2, score_percent=50.0, status="submitted",
                submitted_at=t0,
            )
        )
        db.session.commit()

        res = compute_subject_readiness(u.id, s.id, now=t0 + timedelta(hours=1))
        rec = next(t for t in res["topic_mastery"]["topics"] if t["canonical_topic"] == "RecoveryTopic")
        assert rec["answered_count"] == 15
        assert rec["distinct_answered_question_count"] == 3
        assert rec["first_response_accuracy_percent"] == 0.0
        assert rec["repeated_recovery_only"] is True
        assert rec["mastery_supported_by_distinct_evidence"] is False

        pe = res["practice_evidence"]
        assert pe["answered_count"] is None
        assert pe["aggregate_only_presented_count"] == 4
        assert pe["verified_answered_count"] == 15
        assert pe["verified_answered_accuracy_percent"] == 80.0
        assert any(i["id"] == "repeated_recovery_without_transfer" for i in res["learning_insights"])


def test_learning_trends_comparable_vs_incompatible(app):
    with app.app_context():
        u = _create_user("trends@test.edu")
        s_imp = _create_subject(u.id, "TrendImp")
        s_inc = _create_subject(u.id, "TrendIncompat")
        _add_syllabus(u.id, s_imp.id, [("SQL", "covered", 0.9)])
        _add_syllabus(u.id, s_inc.id, [("T1", "covered", 0.9), ("T2", "covered", 0.9)])
        t0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)

        # Comparable improving: 2 medium batches (1/3 = 33.3% -> 3/3 = 100.0%)
        _add_quiz_attempt(
            u.id, s_imp.id, "SQL",
            [(_add_question(u.id, s_imp.id, "SQL", f"E{i}?"), 0 if i == 0 else 1, i == 0) for i in range(3)],
            submitted_at=t0,
        )
        _add_quiz_attempt(
            u.id, s_imp.id, "SQL",
            [(_add_question(u.id, s_imp.id, "SQL", f"R{i}?"), 0, True) for i in range(3)],
            submitted_at=t0 + timedelta(days=2),
        )

        # Incompatible: 1 batch on T1 (easy) and 1 batch on T2 (hard) -> insufficient_data
        a1 = QuizAttempt(user_id=u.id, subject_id=s_inc.id, topic_name="T1", difficulty="easy", total_questions=2, correct_count=0, score_percent=0.0, status="submitted", submitted_at=t0)
        a2 = QuizAttempt(user_id=u.id, subject_id=s_inc.id, topic_name="T2", difficulty="hard", total_questions=2, correct_count=2, score_percent=100.0, status="submitted", submitted_at=t0 + timedelta(days=1))
        db.session.add_all([a1, a2])
        db.session.flush()
        for i in range(2):
            db.session.add(QuizResponse(attempt_id=a1.id, question_id=_add_question(u.id, s_inc.id, "T1", f"T1Q{i}?").id, selected_index=1, is_correct=False))
            db.session.add(QuizResponse(attempt_id=a2.id, question_id=_add_question(u.id, s_inc.id, "T2", f"T2Q{i}?").id, selected_index=0, is_correct=True))
        db.session.commit()

        res_imp = compute_subject_readiness(u.id, s_imp.id, now=t0 + timedelta(days=3))
        assert res_imp["learning_trends"]["overall_status"] == "improving"
        assert res_imp["learning_trends"]["topic_trends"][0]["delta_percent"] == 66.7

        res_inc = compute_subject_readiness(u.id, s_inc.id, now=t0 + timedelta(days=3))
        assert res_inc["learning_trends"]["overall_status"] == "insufficient_data"


def test_recommendations_safe_encoding_and_insights_bounds(app):
    with app.app_context():
        u = _create_user("rec@test.edu")
        s_empty = _create_subject(u.id, "EmptyRec")
        s_mist = _create_subject(u.id, "MistakeRec")
        _add_syllabus(u.id, s_mist.id, [("Gray Code & Logic", "covered", 0.9)])
        q = _add_question(u.id, s_mist.id, "Gray Code & Logic", "Wrong Q?")
        att = _add_quiz_attempt(u.id, s_mist.id, "Gray Code & Logic", [(q, 1, False)])
        record_quiz_attempt_mistakes(att)
        db.session.commit()

        r_emp = compute_subject_readiness(u.id, s_empty.id)
        assert r_emp["recommended_action"]["type"] == "upload_materials"
        assert r_emp["recommended_action"]["route"] == f"/dashboard/materials?subject_id={s_empty.id}"
        assert r_emp["learning_insights"][0]["id"] == "no_academic_activity"

        r_mist = compute_subject_readiness(u.id, s_mist.id)
        act = r_mist["recommended_action"]
        assert act["type"] == "review_mistakes"
        assert "Gray+Code+%26+Logic" in act["route"]
        assert act["reason"] == "You have 1 unresolved mistake in this topic."
        assert len(r_mist["learning_insights"]) <= 5
        ids = [i["id"] for i in r_mist["learning_insights"]]
        assert len(ids) == len(set(ids))


def test_phase8f4a_topic_scoped_next_action_trend_wording_and_cross_subject_isolation(app):
    """Verify topic-level Next Action mistake counts, Observed trend wording, 15-topic DECA math, and identical-topic cross-subject isolation."""
    with app.app_context():
        u = _create_user("p8f4a@test.edu")
        deca = _create_subject(u.id, "Digital Electronics and Computer Architecture")
        other = _create_subject(u.id, "Computer Organization")

        topics15 = [
            "Number Systems", "Boolean Algebra", "Logic Gates", "Karnaugh Maps",
            "Combinational Circuits", "Multiplexers", "Decoders", "Flip-Flops",
            "Registers", "Counters", "RAM - Static and Dynamic", "ROM",
            "Gray Code Conversion", "Instruction Sets", "CPU Architecture",
        ]
        _add_syllabus(u.id, deca.id, [(t, "covered", 0.9) for t in topics15])
        _add_syllabus(u.id, other.id, [("CPU Architecture", "covered", 0.9)])
        t0 = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)

        def run_q(subj_id, topic, total, correct, diff="medium", dt=t0):
            pairs = []
            for i in range(total):
                q = _add_question(u.id, subj_id, topic, f"{subj_id}:{topic}:{diff}:{i}?")
                ok = i < correct
                pairs.append((q, 0 if ok else 1, ok))
            att = _add_quiz_attempt(u.id, subj_id, topic, pairs, submitted_at=dt)
            att.difficulty = diff
            record_quiz_attempt_mistakes(att)

        # 4 Strong (13/14)
        run_q(deca.id, "Number Systems", 3, 3)
        run_q(deca.id, "Boolean Algebra", 3, 3)
        run_q(deca.id, "Logic Gates", 3, 3)
        run_q(deca.id, "RAM - Static and Dynamic", 2, 1, diff="easy", dt=t0)
        run_q(deca.id, "RAM - Static and Dynamic", 2, 2, diff="easy", dt=t0 + timedelta(minutes=10))
        # 3 Developing (7/9)
        run_q(deca.id, "Multiplexers", 4, 3)
        run_q(deca.id, "Decoders", 3, 2)
        run_q(deca.id, "Flip-Flops", 2, 2)
        # 2 Weak (2/7) + RAM 3/3 medium => 24/32 = 75.0% and 8 mistakes!
        run_q(deca.id, "RAM - Static and Dynamic", 3, 3, diff="medium", dt=t0 + timedelta(minutes=20))
        run_q(deca.id, "Karnaugh Maps", 4, 1)
        run_q(deca.id, "Gray Code Conversion", 3, 1)

        # Identical topic in other subject must NOT bleed into DECA
        run_q(other.id, "CPU Architecture", 3, 3)
        db.session.commit()

        r_deca = compute_subject_readiness(u.id, deca.id, now=t0 + timedelta(hours=1))
        assert r_deca["assessment_breadth"]["assessed_syllabus_topics"] == 9
        assert r_deca["assessment_breadth"]["total_syllabus_topics"] == 15
        assert r_deca["assessment_breadth"]["assessed_percent"] == 60.0
        assert r_deca["practice_evidence"]["correct_count"] == 24
        assert r_deca["practice_evidence"]["answered_count"] == 32
        assert r_deca["practice_evidence"]["answered_accuracy_percent"] == 75.0
        assert r_deca["mistakes_summary"]["unresolved"] == 8

        cpu_deca = next(t for t in r_deca["topic_mastery"]["topics"] if t["canonical_topic"] == "CPU Architecture")
        assert cpu_deca["answered_count"] == 0
        assert cpu_deca["mastery_status"] == "untested"

        # Next Action recommends Karnaugh Maps with topic-level 3 AND subject-wide 8
        act = r_deca["recommended_action"]
        assert act["topic"] == "Karnaugh Maps"
        assert act["reason"] == "You have 3 unresolved mistakes in this topic (8 across this subject)."
        assert act["evidence"]["topic_unresolved"] == 3
        assert act["evidence"]["subject_unresolved"] == 8

        # Observed (not Verified) improvement wording
        trend_insight = next(i for i in r_deca["learning_insights"] if i["id"] == "verified_learning_improvement")
        assert trend_insight["title"] == "Observed improvement in RAM - Static and Dynamic"


def test_analytics_overview_canonicalizes_topic_aliases_preserving_quiz_only_scope(app, client):
    """Verify Dashboard analytics merges supported aliases/case/whitespace via topic_matcher without merging unrelated topics or leaking adaptive scores."""
    with app.app_context():
        u = _create_user("alias_dash@test.edu")
        s = _create_subject(u.id, "DECA")
        s2 = _create_subject(u.id, "Digital Logic")
        _add_syllabus(u.id, s.id, [("Karnaugh Maps", "covered", 0.9), ("Multiplexers", "covered", 0.8)])
        _add_syllabus(u.id, s2.id, [("Karnaugh Map", "covered", 0.9)])

        q1 = _add_question(u.id, s.id, "Karnaugh Maps", "Q1?")
        q2 = _add_question(u.id, s.id, "karnaugh   maps", "Q2?")
        _add_quiz_attempt(u.id, s.id, "Karnaugh Maps", [(q1, 1, False)])
        _add_quiz_attempt(u.id, s.id, "karnaugh   maps", [(q2, 0, True)])

        # Singular "Karnaugh Map" + "K-Map" alias in s2
        qk1 = _add_question(u.id, s2.id, "Karnaugh Map", "QK1?")
        qk2 = _add_question(u.id, s2.id, "K-Map", "QK2?")
        _add_quiz_attempt(u.id, s2.id, "Karnaugh Map", [(qk1, 1, False)])
        _add_quiz_attempt(u.id, s2.id, "K-Map", [(qk2, 1, False)])

        # Unrelated topic must stay separate
        qm = _add_question(u.id, s.id, "Multiplexers", "QM?")
        _add_quiz_attempt(u.id, s.id, "Multiplexers", [(qm, 0, True)])

        # Non-retry adaptive session (100%) must NOT inflate Dashboard quiz_accuracy
        sess = AdaptiveSession(
            user_id=u.id, subject_id=s.id, focus_topic="Multiplexers",
            requested_count=1, actual_count=1, status="completed",
        )
        db.session.add(sess)
        db.session.flush()
        db.session.add(AdaptiveSessionItem(
            session_id=sess.id, subject_id=s.id, canonical_topic="Multiplexers",
            order_index=0, question_text="QAd?", options=["A", "B"], correct_index=0,
            selected_index=0, is_correct=True, is_identical_retry=False,
            fingerprint="fp_ad_mux", submitted_at=datetime.now(timezone.utc),
        ))
        db.session.commit()
        sid = s.id

    _login(client, "alias_dash@test.edu")
    resp = client.get("/api/analytics/overview")
    assert resp.status_code == 200
    data = resp.get_json()

    # Case/whitespace variants merged into 1 canonical "Karnaugh Maps" weak concept (1/2 = 50.0%)
    kmap_s1 = [c for c in data["weak_concepts"] if c["subject_id"] == sid and "karnaugh" in c["topic_name"].lower()]
    assert len(kmap_s1) == 1
    assert kmap_s1[0]["topic_name"] == "Karnaugh Maps"
    assert kmap_s1[0]["total_questions"] == 2
    assert kmap_s1[0]["accuracy_percent"] == 50.0

    # K-Map scores 0.717 (< 0.72 auto_threshold) against "Karnaugh Map" so it is not silently auto-merged
    kmap_s2 = [c for c in data["weak_concepts"] if c["subject_id"] != sid]
    assert {c["topic_name"] for c in kmap_s2} == {"Karnaugh Map", "K-Map"}

    # Quiz-only accuracy on DECA: 2/3 = 66.7% (excludes adaptive 1/1)
    subj_row = next(r for r in data["subject_progress"] if r["id"] == sid)
    assert subj_row["quiz_accuracy"] == 66.7


def test_adaptive_evidence_scenarios_a_through_f(app):
    """Exact numerator/denominator verification for adaptive Scenarios A-F."""
    with app.app_context():
        u = _create_user("adp_scenarios@test.edu")
        now = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)

        # Scenario A: 3 genuine qualifying non-retry adaptive answers (2/3 = 66.7%)
        s_a = _create_subject(u.id, "SubjA")
        _add_syllabus(u.id, s_a.id, [("TopicA", "covered", 0.9)])
        sess_a = AdaptiveSession(user_id=u.id, subject_id=s_a.id, focus_topic="TopicA", requested_count=3, actual_count=3, status="completed")
        db.session.add(sess_a)
        db.session.flush()
        for i in range(3):
            db.session.add(AdaptiveSessionItem(
                session_id=sess_a.id, subject_id=s_a.id, canonical_topic="TopicA",
                order_index=i, question_text=f"AQ {i}?", options=["Yes", "No"], correct_index=0,
                selected_index=0 if i < 2 else 1, is_correct=(i < 2), is_identical_retry=False,
                fingerprint=f"fp_a_{i}", submitted_at=now + timedelta(minutes=i),
            ))

        # Scenario B & C: Mixed retry (2 retries, both correct) + 1 non-retry (incorrect)
        s_b = _create_subject(u.id, "SubjB")
        _add_syllabus(u.id, s_b.id, [("TopicB", "covered", 0.9)])
        sess_b = AdaptiveSession(user_id=u.id, subject_id=s_b.id, focus_topic="TopicB", requested_count=3, actual_count=3, status="completed")
        db.session.add(sess_b)
        db.session.flush()
        for i in range(2):
            db.session.add(AdaptiveSessionItem(
                session_id=sess_b.id, subject_id=s_b.id, canonical_topic="TopicB",
                order_index=i, question_text=f"Retry {i}?", options=["Yes", "No"], correct_index=0,
                selected_index=0, is_correct=True, is_identical_retry=True,
                fingerprint=f"fp_b_ret_{i}", submitted_at=now + timedelta(minutes=i),
            ))
        db.session.add(AdaptiveSessionItem(
            session_id=sess_b.id, subject_id=s_b.id, canonical_topic="TopicB",
            order_index=2, question_text="New NonRetry?", options=["Yes", "No"], correct_index=0,
            selected_index=1, is_correct=False, is_identical_retry=False,
            fingerprint="fp_b_new", submitted_at=now + timedelta(minutes=2),
        ))

        # Scenario D & E: Repeated non-retry adaptive exposure (3x same fp), 1 unsubmitted adaptive item, + 1 unanswered QuizResponse
        s_d = _create_subject(u.id, "SubjD")
        _add_syllabus(u.id, s_d.id, [("SharedTopic", "covered", 0.9)])
        sess_d = AdaptiveSession(user_id=u.id, subject_id=s_d.id, focus_topic="SharedTopic", requested_count=4, actual_count=4, status="completed")
        db.session.add(sess_d)
        db.session.flush()
        for i in range(3):
            db.session.add(AdaptiveSessionItem(
                session_id=sess_d.id, subject_id=s_d.id, canonical_topic="SharedTopic",
                order_index=i, question_text="Same Q?", options=["Yes", "No"], correct_index=0,
                selected_index=0, is_correct=True, is_identical_retry=False,
                fingerprint="fp_same", submitted_at=now + timedelta(minutes=i),
            ))
        db.session.add(AdaptiveSessionItem(
            session_id=sess_d.id, subject_id=s_d.id, canonical_topic="SharedTopic",
            order_index=3, question_text="Unsubmitted Adp Q?", options=["Yes", "No"], correct_index=0,
            selected_index=None, is_correct=None, is_identical_retry=False,
            fingerprint="fp_unsubmitted", submitted_at=None,
        ))
        q_skip = _add_question(u.id, s_d.id, "SharedTopic", "Skipped Quiz Q?")
        _add_quiz_attempt(u.id, s_d.id, "SharedTopic", [(q_skip, None, False)], submitted_at=now + timedelta(minutes=4))

        # Scenario F: Identical topic name in another subject stays isolated
        s_f = _create_subject(u.id, "SubjF")
        _add_syllabus(u.id, s_f.id, [("SharedTopic", "covered", 0.9)])
        db.session.commit()

        r_a = compute_subject_readiness(u.id, s_a.id, now=now + timedelta(hours=1))
        assert r_a["practice_evidence"]["qualifying_questions"] == 3
        assert r_a["practice_evidence"]["answered_count"] == 3
        assert r_a["practice_evidence"]["correct_count"] == 2
        assert r_a["practice_evidence"]["answered_accuracy_percent"] == 66.7
        assert r_a["practice_evidence"]["distinct_answered_question_count"] == 3

        r_b = compute_subject_readiness(u.id, s_b.id, now=now + timedelta(hours=1))
        assert r_b["practice_evidence"]["excluded_identical_retries"] == 2
        assert r_b["practice_evidence"]["qualifying_questions"] == 1
        assert r_b["practice_evidence"]["answered_count"] == 1
        assert r_b["practice_evidence"]["correct_count"] == 0
        assert r_b["practice_evidence"]["answered_accuracy_percent"] == 0.0

        r_d = compute_subject_readiness(u.id, s_d.id, now=now + timedelta(hours=1))
        assert r_d["practice_evidence"]["qualifying_questions"] == 4
        assert r_d["practice_evidence"]["answered_count"] == 3
        assert r_d["practice_evidence"]["unanswered_count"] == 1
        assert r_d["practice_evidence"]["distinct_answered_question_count"] == 1
        assert r_d["practice_evidence"]["repeated_answered_exposure_count"] == 2

        r_f = compute_subject_readiness(u.id, s_f.id, now=now + timedelta(hours=1))
        assert r_f["practice_evidence"]["qualifying_questions"] == 0
        assert r_f["assessment_breadth"]["assessed_syllabus_topics"] == 0





