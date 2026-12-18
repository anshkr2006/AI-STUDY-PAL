"""Tests for Intelligent Quiz System APIs, answer hiding, grading, and isolation."""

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
        class QuizTestConfig(Config):
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            WTF_CSRF_ENABLED = True
            RATELIMIT_ENABLED = False
            UPLOAD_FOLDER = tmpdir

        app = create_app(QuizTestConfig)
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


def test_manual_and_grounded_quiz_flow_hides_answers_until_submit(client):
    """Correct answers must not be exposed before submission; grading and history persist."""
    _login(client, "alice@example.com")

    # Add manual MCQ
    q_res = client.post(
        "/api/quizzes/questions",
        json={
            "subject_id": client.subject_id,
            "topic_name": "Normalization",
            "difficulty": "easy",
            "question_text": "Which normal form eliminates all partial dependencies?",
            "options": ["1NF", "2NF", "3NF", "BCNF"],
            "correct_index": 1,
            "explanation": "Second Normal Form (2NF) removes partial dependencies on composite keys.",
        },
        headers=_csrf(client),
    )
    assert q_res.status_code == 201

    # Upload notes for grounded generation
    notes_pdf = _build_pdf(
        [
            "Normalization reduces redundancy and prevents insertion, update, and deletion anomalies in relational databases.",
        ]
    )
    client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(notes_pdf), "norm_notes.pdf"),
            "subject_id": str(client.subject_id),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    )

    # Start quiz
    start_res = client.post(
        "/api/quizzes/start",
        json={
            "subject_id": client.subject_id,
            "topic_name": "Normalization",
            "difficulty": "easy",
            "count": 2,
            "time_limit_seconds": 180,
        },
        headers=_csrf(client),
    )
    assert start_res.status_code == 201
    attempt = start_res.get_json()["attempt"]
    assert attempt["status"] == "in_progress"
    assert len(attempt["items"]) >= 1

    # Ensure correct_index and explanation are NOT exposed before submit
    for item in attempt["items"]:
        assert "correct_index" not in item["question"]
        assert "explanation" not in item["question"]
        assert item["is_correct"] is None

    # Submit answers
    first_q_id = attempt["items"][0]["question_id"]
    submit_res = client.post(
        f"/api/quizzes/attempts/{attempt['id']}/submit",
        json={"answers": {str(first_q_id): 1}, "duration_seconds": 45},
        headers=_csrf(client),
    )
    assert submit_res.status_code == 200
    graded = submit_res.get_json()["attempt"]
    assert graded["status"] == "submitted"
    assert "correct_index" in graded["items"][0]["question"]
    assert "explanation" in graded["items"][0]["question"]

    # History & topic accuracy
    hist_res = client.get("/api/quizzes/attempts")
    assert hist_res.status_code == 200
    assert len(hist_res.get_json()["attempts"]) == 1
    assert len(hist_res.get_json()["topic_accuracy"]) == 1

    # Isolation
    client.post("/api/auth/logout", headers=_csrf(client))
    _login(client, "bob@example.com")
    assert client.get(f"/api/quizzes/attempts/{attempt['id']}").status_code == 404
