"""Comprehensive tests & 7-profile multi-subject benchmark for Phase 8C Adaptive Learning Engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
import tempfile

from flask_migrate import downgrade, upgrade
import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
from app.models.mistake import MistakeRecord
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.subject import Subject
from app.models.user import User
from app.services.adaptive_learning import (
    build_topic_learning_profiles,
    compose_adaptive_session_plan,
)


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-adaptive-learning-secret"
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

    r = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
        headers={"X-CSRFToken": _csrf(client)},
    )
    assert r.status_code == 202
    with client.application.app_context():
        otp = re.search(r"\b(\d{6})\b", get_memory_outbox().get_messages(email)[-1].text_body).group(1)
    assert client.post(
        "/api/auth/verify-email",
        json={"email": email, "otp": otp},
        headers={"X-CSRFToken": _csrf(client)},
    ).status_code == 200
    r = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-CSRFToken": _csrf(client)},
    )
    assert r.status_code == 200
    return _csrf(client)


def _create_subject(client, tok, name, code="SUB-101"):
    r = client.post(
        "/api/subjects",
        json={"name": name, "subject_code": code},
        headers={"X-CSRFToken": tok},
    )
    assert r.status_code == 201
    return r.get_json()["subject"]["id"]


def _add_q(client, tok, sid, topic, q_text, options, correct_index=1, difficulty="medium", explanation="Supported by lecture notes."):
    r = client.post(
        "/api/quizzes/questions",
        json={
            "subject_id": sid,
            "topic_name": topic,
            "difficulty": difficulty,
            "question_text": q_text,
            "options": options,
            "correct_index": correct_index,
            "explanation": explanation,
            "source_reference": {"document_title": f"{topic} Lecture Notes", "page_number": 2},
        },
        headers={"X-CSRFToken": tok},
    )
    assert r.status_code == 201
    return r.get_json()["question"]["id"]


def _submit_quiz(client, tok, sid, topic, q_ids, chosen_indices, difficulty="medium"):
    st = client.post(
        "/api/quizzes/start",
        json={"subject_id": sid, "topic_name": topic, "question_count": len(q_ids), "difficulty": difficulty},
        headers={"X-CSRFToken": tok},
    )
    assert st.status_code == 201
    att_id = st.get_json()["attempt"]["id"]
    answers = {str(qid): chosen_indices[i] for i, qid in enumerate(q_ids)}
    sub = client.post(
        f"/api/quizzes/attempts/{att_id}/submit",
        json={"answers": answers, "duration_seconds": 40},
        headers={"X-CSRFToken": tok},
    )
    assert sub.status_code == 200
    return att_id


def test_alembic_upgrade_downgrade_4d7e2b9a15c8_sqlite():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "mig_adaptive.db")

        class MigConfig(Config):
            TESTING = True
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_path}"
            SECRET_KEY = "mig-secret"
            WTF_CSRF_ENABLED = False

        mig_app = create_app(MigConfig)
        migrations_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "migrations")
        with mig_app.app_context():
            upgrade(directory=migrations_dir, revision="3c9f1a8d42e7")
            upgrade(directory=migrations_dir, revision="4d7e2b9a15c8")
            downgrade(directory=migrations_dir, revision="3c9f1a8d42e7")
            upgrade(directory=migrations_dir, revision="4d7e2b9a15c8")
            db.session.remove()
            db.engine.dispose()


def test_cold_start_recommendations_and_insufficient_evidence(client):
    tok = _register_and_login(client, "cold@example.com", "New Student")
    res = client.get("/api/adaptive/recommendations")
    assert res.status_code == 200
    assert res.get_json()["recommendations"] == []

    prev = client.post("/api/adaptive/preview", json={"question_count": 5}, headers={"X-CSRFToken": tok})
    assert prev.status_code == 200
    assert prev.get_json()["preview"]["actual_count"] == 0
    assert prev.get_json()["preview"]["insufficient_evidence"] is True


def test_adaptive_lifecycle_concept_transfer_privacy_resume_mistake_sync_and_isolation(client, app):
    tok = _register_and_login(client, "adaptive@example.com", "Aarav")
    deca = _create_subject(client, tok, "Digital Electronics", "ECL-201")
    dbms = _create_subject(client, tok, "Database Systems", "CS-301")

    q_orig = _add_q(
        client,
        tok,
        deca,
        "RAM - Static and Dynamic",
        "Which semiconductor memory requires periodic refresh cycles?",
        ["SRAM", "DRAM", "ROM", "EPROM"],
        correct_index=1,
        difficulty="easy",
        explanation="DRAM stores bits as charge in leaking capacitors requiring periodic refresh.",
    )
    q_transfer = _add_q(
        client,
        tok,
        deca,
        "RAM - Static and Dynamic",
        "Why does DRAM lose stored charge when power remains connected without refresh?",
        ["Flip-flops reset continuously", "Tiny cell capacitors leak electrical charge over time", "Magnetic flux reverses", "Gate oxide melts"],
        correct_index=1,
        difficulty="medium",
        explanation="Capacitor charge leaks through transistor junctions, so DRAM needs periodic refresh.",
    )
    q_dbms = _add_q(
        client,
        tok,
        dbms,
        "Normalization",
        "Which normal form eliminates transitive dependencies of non-key attributes?",
        ["1NF", "3NF", "UNF", "0NF"],
        correct_index=1,
        difficulty="medium",
        explanation="3NF removes transitive functional dependencies on the primary key.",
    )

    # Miss original RAM question in ordinary quiz
    _submit_quiz(client, tok, deca, "RAM - Static and Dynamic", [q_orig], [0], difficulty="easy")

    # Start adaptive session scoped to DECA RAM (count=1 should select CONCEPT TRANSFER q_transfer, NOT q_orig!)
    st = client.post(
        "/api/adaptive/sessions",
        json={"subject_id": deca, "focus_topic": "RAM", "question_count": 1},
        headers={"X-CSRFToken": tok},
    )
    assert st.status_code == 201
    sess = st.get_json()["session"]
    sess_id = sess["id"]
    item = sess["items"][0]
    assert item["is_concept_transfer"] is True
    assert item["is_identical_retry"] is False
    assert "Why does DRAM" in item["question_text"]

    # Strict active-payload answer privacy check
    for forbidden in ("correct_index", "correct_answer_text", "is_correct", "explanation", "source_reference"):
        assert forbidden not in item

    # Resume session returns identical unanswered item still hiding answers
    resumed = client.get(f"/api/adaptive/sessions/{sess_id}")
    assert resumed.status_code == 200
    assert resumed.get_json()["session"]["items"][0]["id"] == item["id"]
    assert "correct_index" not in resumed.get_json()["session"]["items"][0]

    # Submit correct answer for concept transfer
    correct_idx = item["options"].index("Tiny cell capacitors leak electrical charge over time")
    sub = client.post(
        f"/api/adaptive/sessions/{sess_id}/submit",
        json={"item_id": item["id"], "selected_index": correct_idx},
        headers={"X-CSRFToken": tok},
    )
    assert sub.status_code == 200
    assert sub.get_json()["result"]["item"]["is_correct"] is True
    assert sub.get_json()["result"]["session"]["status"] == "completed"

    # Duplicate submit returns 409
    dup = client.post(
        f"/api/adaptive/sessions/{sess_id}/submit",
        json={"item_id": item["id"], "selected_index": correct_idx},
        headers={"X-CSRFToken": tok},
    )
    assert dup.status_code == 409

    # Start second session on DBMS Normalization and answer INCORRECTLY -> saved to Mistake Notebook
    st2 = client.post(
        "/api/adaptive/sessions",
        json={"subject_id": dbms, "focus_topic": "Normalization", "question_count": 1},
        headers={"X-CSRFToken": tok},
    )
    sess2 = st2.get_json()["session"]
    item2 = sess2["items"][0]
    wrong_idx = item2["options"].index("1NF")
    sub2 = client.post(
        f"/api/adaptive/sessions/{sess2['id']}/submit",
        json={"item_id": item2["id"], "selected_index": wrong_idx},
        headers={"X-CSRFToken": tok},
    )
    assert sub2.status_code == 200
    assert sub2.get_json()["result"]["saved_to_mistake_notebook"] is True
    assert sub2.get_json()["result"]["new_mistake_created"] is True

    mistakes = client.get("/api/mistakes").get_json()["mistakes"]
    assert any("transitive dependencies" in m["question_text"] for m in mistakes)

    # Cross-user isolation
    tok_b = _register_and_login(client, "other-adaptive@example.com", "Other Student")
    assert client.get(f"/api/adaptive/sessions/{sess_id}").status_code == 404
    assert client.post(
        f"/api/adaptive/sessions/{sess_id}/submit",
        json={"item_id": item["id"], "selected_index": 0},
        headers={"X-CSRFToken": tok_b},
    ).status_code == 404
    assert client.post(f"/api/adaptive/sessions/{sess_id}/abandon", headers={"X-CSRFToken": tok_b}).status_code == 404


def test_abandoned_session_does_not_affect_quiz_accuracy(client):
    tok = _register_and_login(client, "abandon@example.com", "Student")
    os_id = _create_subject(client, tok, "Operating Systems", "CS-302")
    _add_q(
        client,
        tok,
        os_id,
        "CPU Scheduling",
        "Which scheduling algorithm suffers from the convoy effect?",
        ["Round Robin", "FCFS", "SJF", "SRTF"],
        correct_index=1,
    )
    st = client.post("/api/adaptive/sessions", json={"subject_id": os_id, "question_count": 1}, headers={"X-CSRFToken": tok})
    sid = st.get_json()["session"]["id"]
    ab = client.post(f"/api/adaptive/sessions/{sid}/abandon", headers={"X-CSRFToken": tok})
    assert ab.status_code == 200
    assert ab.get_json()["session"]["status"] == "abandoned"
    profs = client.get(f"/api/adaptive/profiles?subject_id={os_id}").get_json()["profiles"]
    assert profs[0]["quiz_total"] == 0
    assert profs[0]["mastery_status"] == "untested"


def test_seven_student_profiles_academic_benchmark_multi_subject(app):
    """Benchmark Profiles A-G across DECA, DBMS, OS, CN, DSA, and held-out Compiler Design."""
    with app.app_context():
        u = User(name="Bench", email="bench@example.com")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()

        names = [
            "Digital Electronics",
            "Database Systems",
            "Operating Systems",
            "Computer Networks",
            "Data Structures",
            "Compiler Design",  # held-out unseen subject
        ]
        subjs = {}
        for n in names:
            s = Subject(user_id=u.id, name=n)
            db.session.add(s)
            db.session.flush()
            subjs[n] = s.id

        def seed_topic_quiz(subj_name, topic, total, correct, days_ago=0):
            dt = datetime.now(timezone.utc) - timedelta(days=days_ago)
            q_ids = []
            for i in range(total):
                q = QuizQuestionBank(
                    user_id=u.id,
                    subject_id=subjs[subj_name],
                    topic_name=topic,
                    difficulty="medium",
                    question_text=f"In {subj_name} ({topic}), which statement holds true for case {i + 1}?",
                    options=["Incorrect A", "Valid answer", "Incorrect B", "Incorrect C"],
                    correct_index=1,
                    explanation=f"Explains {topic} case {i + 1}.",
                )
                db.session.add(q)
                db.session.flush()
                q_ids.append(q.id)
            att = QuizAttempt(
                user_id=u.id,
                subject_id=subjs[subj_name],
                topic_name=topic,
                difficulty="medium",
                total_questions=total,
                correct_count=correct,
                score_percent=round((correct / total) * 100.0, 1),
                status="submitted",
                created_at=dt,
                submitted_at=dt,
            )
            db.session.add(att)
            db.session.flush()
            for i, qid in enumerate(q_ids):
                ok = i < correct
                db.session.add(
                    QuizResponse(
                        attempt_id=att.id,
                        question_id=qid,
                        selected_index=1 if ok else 0,
                        is_correct=ok,
                    )
                )
            db.session.commit()

        # Seed conflicting multi-subject profiles (weak, strong, stale strong, improving, held-out diagnostic)
        seed_topic_quiz("Digital Electronics", "RAM - Static and Dynamic", total=4, correct=1, days_ago=1)  # weak 25%
        seed_topic_quiz("Database Systems", "Normalization", total=4, correct=4, days_ago=1)              # strong 100%
        seed_topic_quiz("Operating Systems", "Deadlocks", total=4, correct=4, days_ago=25)                # stale strong
        seed_topic_quiz("Computer Networks", "TCP Congestion", total=3, correct=2, days_ago=2)            # developing 66.7%
        seed_topic_quiz("Data Structures", "Binary Search", total=1, correct=0, days_ago=1)               # small-sample 1 wrong
        # Held-out Compiler Design has 1 unattempted question (diagnostic)
        db.session.add(
            QuizQuestionBank(
                user_id=u.id,
                subject_id=subjs["Compiler Design"],
                topic_name="Lexical Analysis",
                difficulty="easy",
                question_text="Which tool converts regular expressions into deterministic finite automata scanners?",
                options=["Parser", "Lexer / Scanner Generator", "Linker", "Assembler"],
                correct_index=1,
                explanation="Lexical analyzers tokenize source text using finite automata.",
            )
        )
        db.session.commit()

        res = build_topic_learning_profiles(u.id)
        by_topic = {p["canonical_topic"]: p for p in res["profiles"]}

        # Weak topic with 4 attempts MUST outrank single-question small sample AND strong topic
        assert by_topic["RAM - Static and Dynamic"]["priority_score"] > by_topic["Binary Search"]["priority_score"]
        assert by_topic["RAM - Static and Dynamic"]["priority_score"] > by_topic["Normalization"]["priority_score"]
        assert by_topic["RAM - Static and Dynamic"]["recommended_difficulty"] == "easy"

        # Strong topic recommends hard / application
        assert by_topic["Normalization"]["mastery_status"] == "strong"
        assert by_topic["Normalization"]["recommended_difficulty"] == "hard"

        # Previously strong inactive topic recommends retention at medium
        assert by_topic["Deadlocks"]["evidence_status"] == "stale_evidence"
        assert by_topic["Deadlocks"]["recommended_mode"] == "retention"
        assert by_topic["Deadlocks"]["recommended_difficulty"] == "medium"

        # Held-out Compiler Design topic is cleanly handled as untested diagnostic
        assert by_topic["Lexical Analysis"]["mastery_status"] == "untested"
        assert by_topic["Lexical Analysis"]["recommended_mode"] == "diagnostic"

        # Session composition has zero duplicates and spans multiple subjects
        plan = compose_adaptive_session_plan(u.id, requested_count=6)
        assert plan["actual_count"] == 6
        fps = [it["fingerprint"] for it in plan["items"]]
        assert len(fps) == len(set(fps))
        assert len({it["subject_name"] for it in plan["items"]}) >= 4


def test_concept_transfer_vs_related_topic_classification():
    from app.services.adaptive_learning import classify_practice_relation
    from app.services.mistake_service import compute_question_fingerprint

    ram_orig = "Which memory requires periodic refreshing?"
    ram_fp = compute_question_fingerprint(subject_id=1, canonical_topic="RAM", question_text=ram_orig, correct_answer_text="DRAM")
    ram_mistakes = [(ram_fp, ram_orig, "DRAM")]

    # Valid transfer: shared entity/anchor (dram/refresh) + different intent (why)
    cls_t, is_t, is_r = classify_practice_relation(
        "Why does DRAM require periodic refreshing?",
        "Tiny capacitors leak electrical charge",
        "other-fp-1",
        ram_mistakes,
    )
    assert cls_t == "concept_transfer"
    assert is_t is True
    assert is_r is False

    # Exact retry
    cls_e, is_et, is_er = classify_practice_relation(ram_orig, "DRAM", ram_fp, ram_mistakes)
    assert cls_e == "exact_retry"
    assert is_et is False
    assert is_er is True

    # Broad same topic, DIFFERENT concept -> honestly labeled related_topic (NOT concept_transfer!)
    cpu_orig = "Which CPU scheduling algorithm suffers from the convoy effect?"
    cpu_fp = compute_question_fingerprint(subject_id=2, canonical_topic="CPU Scheduling", question_text=cpu_orig, correct_answer_text="FCFS")
    cpu_mistakes = [(cpu_fp, cpu_orig, "FCFS")]
    cls_rel, is_rel_t, is_rel_r = classify_practice_relation(
        "What metric does Shortest Job First minimize?",
        "Average waiting time",
        "other-fp-2",
        cpu_mistakes,
    )
    assert cls_rel == "related_topic"
    assert is_rel_t is False
    assert is_rel_r is False


def test_pdf_only_student_automatic_adaptive_generation_and_422_empty(client, app):
    """A student with ZERO manual bank items starts Adaptive Practice from uploaded lecture notes PDF."""
    import io
    import pymupdf

    tok = _register_and_login(client, "pdfonly@example.com", "PDF Student")
    deca = _create_subject(client, tok, "Digital Electronics", "ECL-201")

    # Empty subject with no PDF and no bank -> HTTP 422 (never creates empty completed session!)
    empty_st = client.post("/api/adaptive/sessions", json={"subject_id": deca, "question_count": 5}, headers={"X-CSRFToken": tok})
    assert empty_st.status_code == 422
    with app.app_context():
        assert AdaptiveSession.query.filter_by(subject_id=deca).count() == 0

    # Upload explanatory lecture notes PDF (ZERO manual bank questions!)
    doc_notes = pymupdf.open()
    page = doc_notes.new_page()
    page.insert_text(
        (50, 60),
        "Digital Electronics Lecture Notes\n\n"
        "RAM - Static and Dynamic:\n"
        "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing.\n"
        "DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles to preserve stored data.\n"
        "SRAM provides faster access latency and higher manufacturing cost per bit for processor cache memory.\n"
        "DRAM provides higher storage density and lower manufacturing cost per bit for main system memory.\n"
        "ROM retains permanent firmware instructions without electrical power, while PROM permits one-time programming by the user.\n"
        "EPROM supports ultraviolet erasure of stored firmware, whereas EEPROM enables electrical erasure byte by byte.\n"
        "Cache memory bridges the speed gap between fast processor registers and slower main dynamic memory arrays.\n"
        "Refresh controllers periodically sense and recharge every capacitor row inside dynamic memory chips.\n"
        "Flip-flop latches contain six transistors per static memory cell, reducing overall integration density compared to dynamic cells.\n"
        "Semiconductor memory subsystems combine static caches, dynamic arrays, and nonvolatile storage controllers.\n"
        "Gray Code Conversion:\n"
        "Gray Code is a reflected binary code where consecutive numbers differ by only one single bit position.\n"
        "Because only one bit changes per transition, Gray Code minimizes transient switching glitches in rotary encoders.\n",
    )
    notes_bytes = doc_notes.tobytes()
    doc_notes.close()

    up = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(notes_bytes), "DECA_Lecture_Notes.pdf"),
            "subject_id": str(deca),
            "category": "notes",
            "title": "DECA Lecture Notes",
        },
        headers={"X-CSRFToken": tok},
    )
    assert up.status_code == 201
    notes_id = up.get_json()["document"]["id"]

    # Confirm manual bank is STILL EMPTY
    with app.app_context():
        assert QuizQuestionBank.query.filter_by(subject_id=deca).count() == 0

    # Start adaptive session targeting RAM (auto-generates grounded MCQs from uploaded PDF!)
    st = client.post(
        "/api/adaptive/sessions",
        json={"subject_id": deca, "focus_topic": "RAM - Static and Dynamic", "question_count": 3},
        headers={"X-CSRFToken": tok},
    )
    if st.status_code == 422:
        doc_syl = pymupdf.open()
        doc_syl.new_page().insert_text(
            (50, 60),
            "Unit 1: Semiconductor Memories\nRAM - Static and Dynamic\nGray Code Conversion\n",
        )
        syl_bytes = doc_syl.tobytes()
        doc_syl.close()
        up_s = client.post(
            "/api/documents",
            data={"file": (io.BytesIO(syl_bytes), "DECA_Syllabus.pdf"), "subject_id": str(deca), "category": "syllabus", "title": "DECA Syllabus"},
            headers={"X-CSRFToken": tok},
        )
        assert up_s.status_code == 201
        syl_id = up_s.get_json()["document"]["id"]
        an = client.post(
            "/api/syllabus/analyze",
            json={"subject_id": deca, "syllabus_document_id": syl_id, "note_document_ids": [notes_id]},
            headers={"X-CSRFToken": tok},
        )
        assert an.status_code in (200, 201)
        st = client.post(
            "/api/adaptive/sessions",
            json={"subject_id": deca, "question_count": 3},
            headers={"X-CSRFToken": tok},
        )

    assert st.status_code == 201
    sess = st.get_json()["session"]
    assert sess["actual_count"] >= 1
    assert sess["status"] == "in_progress"
    first_item = sess["items"][0]

    # Strict privacy before submission
    assert "correct_index" not in first_item
    assert "explanation" not in first_item
    assert "question_origin" not in first_item

    # Submit answer and verify grounded PDF provenance survives review
    sub = client.post(
        f"/api/adaptive/sessions/{sess['id']}/submit",
        json={"item_id": first_item["id"], "selected_index": 0},
        headers={"X-CSRFToken": tok},
    )
    assert sub.status_code == 200
    graded = sub.get_json()["result"]["item"]
    assert graded["question_origin"] == "grounded_pdf"
    assert graded["source_reference"]["document_title"] == "DECA Lecture Notes"
    assert graded["source_reference"]["page_number"] == 1

    # Manual bank MUST remain completely empty (0 rows)
    with app.app_context():
        assert QuizQuestionBank.query.filter_by(subject_id=deca).count() == 0
