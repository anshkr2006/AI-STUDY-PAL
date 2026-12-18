"""Tests for Previous Year Question Paper (PYQ) Analyzer APIs."""

import io
import tempfile
import pytest
import pymupdf

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User


def _build_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        p = doc.new_page()
        p.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.fixture()
def client():
    with tempfile.TemporaryDirectory() as tmpdir:
        class PyqTestConfig(Config):
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            WTF_CSRF_ENABLED = True
            RATELIMIT_ENABLED = False
            UPLOAD_FOLDER = tmpdir

        app = create_app(PyqTestConfig)
        with app.app_context():
            db.create_all()
            alice = User(name="Alice", email="alice@example.com", password="Password123!")
            bob = User(name="Bob", email="bob@example.com", password="Password123!")
            db.session.add_all([alice, bob])
            db.session.flush()
            subj = Subject(user_id=alice.id, name="DBMS", subject_code="CS401")
            db.session.add(subj)
            db.session.commit()
            with app.test_client() as test_client:
                test_client.subject_id = subj.id
                yield test_client
            db.session.remove()
            db.drop_all()


def _csrf(client):
    return {"X-CSRFToken": client.get("/api/auth/csrf-token").get_json()["csrf_token"]}


def _login(client, email):
    assert (
        client.post(
            "/api/auth/login",
            json={"email": email, "password": "Password123!"},
            headers=_csrf(client),
        ).status_code
        == 200
    )


def test_pyq_analysis_repetition_unknown_marks_and_correction(client):
    """Analyze two PYQ papers, detect repeats, treat missing marks as None, and allow edits."""
    _login(client, "alice@example.com")

    pyq_2023 = _build_pdf(
        [
            "DBMS End Semester Exam 2023\n1. Explain BCNF and Functional Dependency with examples. [10 marks]\n2. Define ACID properties in transactions.",
        ]
    )
    pyq_2024 = _build_pdf(
        [
            "DBMS End Semester Exam 2024\nQ1. Explain BCNF and Functional Dependency with suitable examples. (10M)\nQ2. Compare B+ Tree and Hash Indexing. [5 marks]",
        ]
    )

    doc_2023 = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(pyq_2023), "dbms_2023.pdf"),
            "subject_id": str(client.subject_id),
            "category": "pyq",
            "title": "DBMS PYQ 2023",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    ).get_json()["document"]

    doc_2024 = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(pyq_2024), "dbms_2024.pdf"),
            "subject_id": str(client.subject_id),
            "category": "pyq",
            "title": "DBMS PYQ 2024",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    ).get_json()["document"]

    res = client.post(
        "/api/pyq/analyze",
        json={
            "subject_id": client.subject_id,
            "document_ids": [doc_2023["id"], doc_2024["id"]],
        },
        headers=_csrf(client),
    )
    assert res.status_code == 201
    analysis = res.get_json()["analysis"]
    assert analysis["total_questions"] == 4
    assert analysis["repeated_groups_count"] >= 1

    acid_q = next(q for q in analysis["questions"] if "ACID" in q["question_text"])
    assert acid_q["marks"] is None
    assert acid_q["exam_year"] == 2023

    # Correct question marks and topic
    patch_res = client.patch(
        f"/api/pyq/questions/{acid_q['id']}",
        json={"marks": 8, "topic_name": "Transactions & ACID", "unit_name": "Unit 3"},
        headers=_csrf(client),
    )
    assert patch_res.status_code == 200
    assert patch_res.get_json()["question"]["marks"] == 8.0

    # Isolation check
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get(f"/api/pyq/analyses/{analysis['id']}").status_code == 404
    assert (
        client.patch(
            f"/api/pyq/questions/{acid_q['id']}",
            json={"marks": 99},
            headers=_csrf(client),
        ).status_code
        == 404
    )
