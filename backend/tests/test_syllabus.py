"""Tests for Syllabus vs Notes Gap Analyzer APIs and user isolation."""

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
        class SyllabusTestConfig(Config):
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            WTF_CSRF_ENABLED = True
            RATELIMIT_ENABLED = False
            UPLOAD_FOLDER = tmpdir

        app = create_app(SyllabusTestConfig)
        with app.app_context():
            db.create_all()
            alice = User(name="Alice", email="alice@example.com", password="Password123!")
            bob = User(name="Bob", email="bob@example.com", password="Password123!")
            db.session.add_all([alice, bob])
            db.session.flush()
            subj = Subject(user_id=alice.id, name="Database Systems", subject_code="CS401")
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
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
        headers=_csrf(client),
    )
    assert res.status_code == 200


def test_syllabus_extract_analyze_and_isolation(client):
    """Extract topics, run gap analysis with page refs, persist, and enforce isolation."""
    _login(client, "alice@example.com")

    syllabus_pdf = _build_pdf(
        [
            "Unit 1: Relational Model\nRelational Algebra, Tuple Calculus\nUnit 2: Normalization\nFunctional Dependency, BCNF, Quantum Computing",
        ]
    )
    notes_pdf = _build_pdf(
        [
            "Relational Algebra and Tuple Calculus form the foundation of SQL queries.",
            "Functional Dependency and BCNF eliminate update anomalies in database tables.",
        ]
    )

    syl_doc = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(syllabus_pdf), "dbms_syllabus.pdf"),
            "subject_id": str(client.subject_id),
            "category": "syllabus",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    ).get_json()["document"]

    notes_doc = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(notes_pdf), "dbms_notes.pdf"),
            "subject_id": str(client.subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    ).get_json()["document"]

    # Extract editable topics
    extract_res = client.post(
        "/api/syllabus/extract",
        json={"syllabus_document_id": syl_doc["id"]},
        headers=_csrf(client),
    )
    assert extract_res.status_code == 200
    units = extract_res.get_json()["units"]
    assert len(units) >= 2

    # Run gap analysis
    analyze_res = client.post(
        "/api/syllabus/analyze",
        json={
            "subject_id": client.subject_id,
            "syllabus_document_id": syl_doc["id"],
            "note_document_ids": [notes_doc["id"]],
            "units": units,
        },
        headers=_csrf(client),
    )
    assert analyze_res.status_code == 201
    analysis = analyze_res.get_json()["analysis"]
    assert analysis["total_topics"] >= 4
    assert analysis["covered_count"] >= 1
    assert analysis["missing_count"] >= 1

    # Verify Quantum Computing is missing with no fabricated references
    qc_topic = next(
        t for t in analysis["topics"] if "Quantum Computing" in t["topic_name"]
    )
    assert qc_topic["status"] == "missing"

    # Verify BCNF has a page 2 reference
    bcnf_topic = next(t for t in analysis["topics"] if "BCNF" in t["topic_name"])
    assert bcnf_topic["status"] in ("covered", "partial")
    assert bcnf_topic["matched_references"][0]["page_number"] == 2

    # List & get saved analyses
    assert len(client.get("/api/syllabus/analyses").get_json()["analyses"]) == 1
    assert client.get(f"/api/syllabus/analyses/{analysis['id']}").status_code == 200

    # Bob cannot access Alice's analysis
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get(f"/api/syllabus/analyses/{analysis['id']}").status_code == 404
    assert client.get("/api/syllabus/analyses").get_json()["analyses"] == []
