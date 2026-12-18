"""Tests for Study Material Management APIs, PyMuPDF extraction, security, and isolation."""

import io
import os
import tempfile
import pytest
import pymupdf

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User


def _build_pdf_bytes(pages_text: list[str]) -> bytes:
    """Create a real in-memory PDF with the given per-page text."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def client():
    """Create an isolated app with temp upload folder and two seeded users + subjects."""
    with tempfile.TemporaryDirectory() as tmp_upload_dir:
        class DocumentsTestConfig(Config):
            TESTING = True
            SECRET_KEY = "test-secret-key"
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            WTF_CSRF_ENABLED = True
            RATELIMIT_ENABLED = False
            UPLOAD_FOLDER = tmp_upload_dir
            MAX_CONTENT_LENGTH = 2 * 1024 * 1024

        app = create_app(DocumentsTestConfig)
        with app.app_context():
            db.create_all()
            alice = User(name="Alice", email="alice@example.com", password="Password123!")
            bob = User(name="Bob", email="bob@example.com", password="Password123!")
            db.session.add_all([alice, bob])
            db.session.flush()

            alice_subj = Subject(user_id=alice.id, name="DBMS", subject_code="CS401")
            bob_subj = Subject(user_id=bob.id, name="Physics", subject_code="PH101")
            db.session.add_all([alice_subj, bob_subj])
            db.session.commit()

            with app.test_client() as test_client:
                test_client.alice_subject_id = alice_subj.id
                test_client.bob_subject_id = bob_subj.id
                test_client.upload_dir = tmp_upload_dir
                yield test_client

            db.session.remove()
            db.drop_all()


def _csrf_headers(client) -> dict[str, str]:
    res = client.get("/api/auth/csrf-token")
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _login_as(client, email: str) -> None:
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200


def test_documents_require_auth(client):
    """Unauthenticated requests to /api/documents must return 401."""
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents/1").status_code == 401
    assert client.get("/api/documents/1/download").status_code == 401
    assert client.get("/api/documents/1/preview").status_code == 401


def test_upload_extracts_pages_and_supports_preview_download_delete(client):
    """Uploading a valid PDF extracts page-numbered text and supports preview/download/delete."""
    _login_as(client, "alice@example.com")
    pdf_bytes = _build_pdf_bytes(
        ["Unit 1: Relational Model and SQL", "Unit 2: Normalization and BCNF"]
    )

    upload_res = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(pdf_bytes), "../../evil_name_dbms_syllabus.pdf"),
            "subject_id": str(client.alice_subject_id),
            "category": "syllabus",
            "title": "DBMS Official Syllabus",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )

    assert upload_res.status_code == 201
    doc = upload_res.get_json()["document"]
    assert doc["title"] == "DBMS Official Syllabus"
    assert doc["category"] == "syllabus"
    assert doc["page_count"] == 2
    assert doc["extraction_status"] == "completed"
    assert doc["original_filename"] == "evil_name_dbms_syllabus.pdf"
    assert len(doc["pages"]) == 2
    assert doc["pages"][0]["page_number"] == 1
    assert "Relational Model" in doc["pages"][0]["text_content"]
    assert doc["pages"][1]["page_number"] == 2
    assert "BCNF" in doc["pages"][1]["text_content"]

    # List & filter
    list_res = client.get("/api/documents?category=syllabus&search=DBMS")
    assert list_res.status_code == 200
    assert list_res.get_json()["total"] == 1
    assert len(list_res.get_json()["documents"]) == 1

    # Preview & download
    preview_res = client.get(f"/api/documents/{doc['id']}/preview")
    assert preview_res.status_code == 200
    assert preview_res.mimetype == "application/pdf"

    download_res = client.get(f"/api/documents/{doc['id']}/download")
    assert download_res.status_code == 200
    assert "attachment" in download_res.headers.get("Content-Disposition", "")

    # Delete removes DB row and disk file
    del_res = client.delete(
        f"/api/documents/{doc['id']}", headers=_csrf_headers(client)
    )
    assert del_res.status_code == 200
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404


def test_scanned_empty_pdf_reports_partial_status(client):
    """PDFs without selectable text should report partial status and clear explanation."""
    _login_as(client, "alice@example.com")
    scanned_like_pdf = _build_pdf_bytes([""])

    res = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(scanned_like_pdf), "scanned_notes.pdf"),
            "subject_id": str(client.alice_subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )

    assert res.status_code == 201
    doc = res.get_json()["document"]
    assert doc["extraction_status"] == "partial"
    assert doc["extraction_error"] is not None


def test_rejects_malicious_or_non_pdf_uploads(client):
    """Non-PDF extensions and fake .pdf files without %PDF- signature must be rejected."""
    _login_as(client, "alice@example.com")

    exe_res = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(b"MZfakeexe"), "malware.exe"),
            "subject_id": str(client.alice_subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert exe_res.status_code == 400

    spoofed_pdf = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(b"not-a-real-pdf"), "spoofed.pdf"),
            "subject_id": str(client.alice_subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert spoofed_pdf.status_code == 400


def test_document_user_isolation(client):
    """User B cannot access, preview, download, or delete User A's document."""
    _login_as(client, "alice@example.com")
    pdf_bytes = _build_pdf_bytes(["Private Alice Notes"])
    doc = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(pdf_bytes), "alice_notes.pdf"),
            "subject_id": str(client.alice_subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    ).get_json()["document"]

    client.post("/api/auth/logout", headers=_csrf_headers(client))
    _login_as(client, "bob@example.com")

    assert client.get("/api/documents").get_json()["documents"] == []
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404
    assert client.get(f"/api/documents/{doc['id']}/preview").status_code == 404
    assert client.get(f"/api/documents/{doc['id']}/download").status_code == 404
    assert (
        client.delete(
            f"/api/documents/{doc['id']}", headers=_csrf_headers(client)
        ).status_code
        == 404
    )
