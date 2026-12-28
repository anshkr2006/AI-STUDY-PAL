"""Phase 8I.6 — Permanent regression tests for Syllabus Coverage Depth, PYQ Classification, Repeat Clustering & Deduplication."""

from __future__ import annotations

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.document import StudyDocument
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.subject import Subject
from app.models.user import User
from app.services.exam_priority_engine import aggregate_pyq_evidence
from app.services.pyq_analyzer import _classify_question_kind, analyze_pyq_questions
from app.services.syllabus_analyzer import analyze_topics_against_notes


@pytest.fixture()
def app():
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SECRET_KEY = "test-phase8i6-secret"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_syllabus_stub_and_incomplete_subtopics_not_false_covered():
    units = [
        {
            "unit_name": "Unit 1",
            "unit_order": 1,
            "topics": [
                "Query Optimization",
                "Normalization (1NF, 2NF, 3NF, BCNF)",
                "Rank and Nullity",
            ],
        }
    ]
    notes = [
        {
            "document_id": 1,
            "document_title": "DBMS Notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": "Query Optimization selects an efficient execution plan.",
        },
        {
            "document_id": 2,
            "document_title": "DBMS Notes.pdf",
            "category": "notes",
            "page_number": 2,
            "text_content": "First Normal Form (1NF) requires atomic attributes. Second Normal Form (2NF) removes partial dependencies.",
        },
        {
            "document_id": 3,
            "document_title": "Math Notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": "By the Rank-Nullity theorem, for an m x n matrix A, rank(A) + nullity(A) = n, where rank is the dimension of the column space and nullity is the dimension of the kernel.",
        },
    ]
    res = analyze_topics_against_notes(units, notes)
    by_t = {t["topic_name"]: t for t in res["topics"]}

    assert by_t["Query Optimization"]["status"] == "partial"
    assert by_t["Query Optimization"]["coverage_type"] == "brief_stub"
    assert by_t["Normalization (1NF, 2NF, 3NF, BCNF)"]["status"] == "partial"
    assert by_t["Normalization (1NF, 2NF, 3NF, BCNF)"]["coverage_type"] == "incomplete_subtopics"
    assert by_t["Rank and Nullity"]["status"] == "covered", by_t["Rank and Nullity"]


def test_pyq_question_classification_distinguishes_conceptual_vs_numerical():
    assert _classify_question_kind("Explain eigenvalues and eigenvectors of a square matrix.") == "conceptual"
    assert _classify_question_kind("Find the eigenvalues of the given matrix A = [[4, 1], [2, 3]].") == "numerical"
    assert _classify_question_kind("Explain the three cases of the Master Theorem for divide-and-conquer recurrences.") == "conceptual"
    assert _classify_question_kind("Solve the recurrence T(n) = 4*T(n/2) + n^2 using the Master Theorem.") == "numerical"


def test_repeat_clustering_separates_tlb_and_thrashing_while_grouping_real_repeats():
    syl = [
        {"unit_name": "VM", "topic_name": "Translation Lookaside Buffer (TLB)"},
        {"unit_name": "VM", "topic_name": "Thrashing"},
        {"unit_name": "DL", "topic_name": "Deadlocks and Coffman Conditions"},
    ]
    qs = [
        {"document_id": 1, "document_title": "P1", "page_number": 1, "exam_year": 2022, "marks": 5.0,
         "question_text": "Explain how a Translation Lookaside Buffer (TLB) speeds up virtual memory address translation."},
        {"document_id": 2, "document_title": "P2", "page_number": 1, "exam_year": 2024, "marks": 5.0,
         "question_text": "Explain Thrashing in virtual memory and how the working-set model prevents it."},
        {"document_id": 1, "document_title": "P1", "page_number": 2, "exam_year": 2022, "marks": 5.0,
         "question_text": "Explain the four Coffman conditions required for deadlock."},
        {"document_id": 2, "document_title": "P2", "page_number": 2, "exam_year": 2024, "marks": 5.0,
         "question_text": "State and explain the four Coffman conditions for deadlock."},
    ]
    analyzed, rg_cnt = analyze_pyq_questions(qs, syl)
    assert analyzed[0]["repeat_group_id"] is None
    assert analyzed[1]["repeat_group_id"] is None
    assert analyzed[2]["repeat_group_id"] is not None
    assert analyzed[2]["repeat_group_id"] == analyzed[3]["repeat_group_id"]
    assert rg_cnt == 1


def test_duplicate_paper_uploads_not_double_counted_in_exam_priority(app):
    with app.app_context():
        u = User(name="Student", email="dup@example.test")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="OS", subject_code="CS301")
        db.session.add(s)
        db.session.flush()

        d1 = StudyDocument(user_id=u.id, subject_id=s.id, title="OS End Sem 2024.pdf", category="pyq",
                           original_filename="os2024.pdf", stored_filename="os2024_1.pdf", file_size=100, page_count=1, extraction_status="completed")
        d2 = StudyDocument(user_id=u.id, subject_id=s.id, title="OS End Sem 2024.pdf", category="pyq",
                           original_filename="os2024.pdf", stored_filename="os2024_2.pdf", file_size=100, page_count=1, extraction_status="completed")
        db.session.add_all([d1, d2])
        db.session.flush()

        pa = PyqAnalysis(user_id=u.id, subject_id=s.id, document_ids=[d1.id, d2.id], total_questions=2)
        db.session.add(pa)
        db.session.flush()

        for d in (d1, d2):
            db.session.add(PyqQuestion(
                analysis_id=pa.id, document_id=d.id, document_title=d.title, page_number=1,
                exam_year=2024, topic_name="Deadlocks", unit_name="Unit 1",
                question_text="Explain the four Coffman conditions for deadlock.", marks=5.0,
            ))
        db.session.commit()

        ev, total_papers = aggregate_pyq_evidence(u.id, s.id, ["Deadlocks"])
        assert total_papers == 1
        assert ev["Deadlocks"]["distinct_papers_count"] == 1
        assert ev["Deadlocks"]["question_count"] == 1
        assert ev["Deadlocks"]["historical_marks"] == 5.0


def test_distinct_papers_sharing_title_and_year_are_not_deduplicated(app):
    with app.app_context():
        u = User(name="Student", email="same_title@example.test")
        u.set_password("Password123!")
        db.session.add(u)
        db.session.flush()
        s = Subject(user_id=u.id, name="OS", subject_code="CS301")
        db.session.add(s)
        db.session.flush()

        d1 = StudyDocument(user_id=u.id, subject_id=s.id, title="OS End Sem 2024.pdf", category="pyq",
                           original_filename="morning.pdf", stored_filename="m_1.pdf", file_size=100, page_count=1, extraction_status="completed")
        d2 = StudyDocument(user_id=u.id, subject_id=s.id, title="OS End Sem 2024.pdf", category="pyq",
                           original_filename="evening.pdf", stored_filename="e_2.pdf", file_size=100, page_count=1, extraction_status="completed")
        db.session.add_all([d1, d2])
        db.session.flush()

        pa = PyqAnalysis(user_id=u.id, subject_id=s.id, document_ids=[d1.id, d2.id], total_questions=2)
        db.session.add(pa)
        db.session.flush()

        db.session.add(PyqQuestion(
            analysis_id=pa.id, document_id=d1.id, document_title=d1.title, page_number=1,
            exam_year=2024, topic_name="Deadlocks", unit_name="Unit 1",
            question_text="Explain the four Coffman conditions for deadlock.", marks=5.0,
        ))
        db.session.add(PyqQuestion(
            analysis_id=pa.id, document_id=d2.id, document_title=d2.title, page_number=1,
            exam_year=2024, topic_name="Deadlocks", unit_name="Unit 1",
            question_text="Explain Banker's algorithm for deadlock avoidance.", marks=6.0,
        ))
        db.session.commit()

        ev, total_papers = aggregate_pyq_evidence(u.id, s.id, ["Deadlocks"])
        assert total_papers == 2
        assert ev["Deadlocks"]["distinct_papers_count"] == 2
        assert ev["Deadlocks"]["question_count"] == 2
        assert ev["Deadlocks"]["historical_marks"] == 11.0


def test_phase8i6a_missing_topics_pyq_mapping_and_classification():
    units = [{"unit_name": "Core", "unit_order": 1, "topics": ["Disk Scheduling", "Serializability", "Fourier Series"]}]
    notes = [
        {"document_id": 1, "document_title": "OS.pdf", "category": "notes", "page_number": 1,
         "text_content": "Round Robin scheduling assigns a fixed time quantum to each ready process."},
        {"document_id": 2, "document_title": "DBMS.pdf", "category": "notes", "page_number": 1,
         "text_content": "Two-Phase Locking (2PL) ensures serializability by dividing lock management into growing and shrinking phases."},
        {"document_id": 3, "document_title": "Math.pdf", "category": "notes", "page_number": 1,
         "text_content": "Taylor series expands a smooth function around point a."},
    ]
    cov = {t["topic_name"]: t["status"] for t in analyze_topics_against_notes(units, notes)["topics"]}
    assert cov["Disk Scheduling"] == "missing"
    assert cov["Serializability"] == "missing"
    assert cov["Fourier Series"] == "missing"

    assert _classify_question_kind("Explain how eigenvalues relate to matrix trace and determinant.") == "conceptual"
    assert _classify_question_kind("Design and explain a Full Adder circuit with Sum and Carry expressions.") == "conceptual"
    assert _classify_question_kind("Insert keys 12, 22, 32 into a hash table of size 10 using linear probing.") == "numerical"
    assert _classify_question_kind("Insert keys 10, 20, 30, 15 into an initially empty AVL tree showing rotations.") == "numerical"

    syl = [
        {"unit_name": "Core", "topic_name": "Rank and Nullity"},
        {"unit_name": "Core", "topic_name": "Cayley-Hamilton Theorem"},
        {"unit_name": "Core", "topic_name": "Serializability"},
    ]
    qs = [
        {"document_id": 1, "document_title": "P1", "page_number": 1, "exam_year": 2024, "marks": 5.0,
         "question_text": "State the Rank-Nullity theorem and its geometric interpretation."},
        {"document_id": 2, "document_title": "P2", "page_number": 1, "exam_year": 2024, "marks": 8.0,
         "question_text": "Check whether the schedule R1(X), W2(X), W1(X) is conflict serializable."},
    ]
    analyzed, _ = analyze_pyq_questions(qs, syl)
    assert analyzed[0]["topic_name"] == "Rank and Nullity"
    assert analyzed[1]["topic_name"] == "Serializability"
