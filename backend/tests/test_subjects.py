"""Tests for protected Subject CRUD endpoints, validation, CSRF, and user isolation."""

from unittest.mock import patch
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.user import User


class SubjectsTestConfig(Config):
    """Isolated test configuration with CSRF enabled and in-memory SQLite."""

    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = False


@pytest.fixture()
def client():
    """Create a Flask test client with two seeded users."""
    app = create_app(SubjectsTestConfig)
    with app.app_context():
        db.create_all()
        user_a = User(name="Alice", email="alice@example.com", password="Password123!")
        user_b = User(name="Bob", email="bob@example.com", password="Password123!")
        db.session.add_all([user_a, user_b])
        db.session.commit()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def _csrf_headers(client) -> dict[str, str]:
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _login_as(client, email: str, password: str = "Password123!") -> None:
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200


def test_subjects_require_authentication(client):
    """All subject endpoints must return 401 when unauthenticated."""
    assert client.get("/api/subjects").status_code == 401
    assert client.get("/api/subjects/1").status_code == 401
    assert (
        client.post(
            "/api/subjects",
            json={"name": "Algorithms"},
            headers=_csrf_headers(client),
        ).status_code
        == 401
    )
    assert (
        client.patch(
            "/api/subjects/1",
            json={"name": "Updated"},
            headers=_csrf_headers(client),
        ).status_code
        == 401
    )
    assert (
        client.delete("/api/subjects/1", headers=_csrf_headers(client)).status_code
        == 401
    )


def test_subject_crud_and_filtering(client):
    """Authenticated user should be able to create, list, filter, update, and delete subjects."""
    _login_as(client, "alice@example.com")

    # Create two subjects
    res1 = client.post(
        "/api/subjects",
        json={
            "name": "Data Structures & Algorithms",
            "subject_code": "CS201",
            "semester": "Fall 2026",
            "description": "Trees, graphs, and dynamic programming.",
        },
        headers=_csrf_headers(client),
    )
    assert res1.status_code == 201
    subj1 = res1.get_json()["subject"]
    assert subj1["name"] == "Data Structures & Algorithms"
    assert subj1["subject_code"] == "CS201"

    res2 = client.post(
        "/api/subjects",
        json={
            "name": "Operating Systems",
            "subject_code": "CS301",
            "semester": "Spring 2027",
        },
        headers=_csrf_headers(client),
    )
    assert res2.status_code == 201

    # List & filter
    list_res = client.get("/api/subjects")
    assert list_res.status_code == 200
    list_data = list_res.get_json()
    assert list_data["total"] == 2
    assert len(list_data["subjects"]) == 2
    assert list_data["semesters"] == ["Fall 2026", "Spring 2027"]

    search_res = client.get("/api/subjects?search=cs201")
    assert search_res.status_code == 200
    assert len(search_res.get_json()["subjects"]) == 1

    sem_res = client.get("/api/subjects?semester=Spring+2027")
    assert sem_res.status_code == 200
    assert len(sem_res.get_json()["subjects"]) == 1
    assert sem_res.get_json()["subjects"][0]["name"] == "Operating Systems"

    # Get single
    get_res = client.get(f"/api/subjects/{subj1['id']}")
    assert get_res.status_code == 200
    assert get_res.get_json()["subject"]["id"] == subj1["id"]

    # Patch
    patch_res = client.patch(
        f"/api/subjects/{subj1['id']}",
        json={"name": "Advanced Algorithms", "subject_code": ""},
        headers=_csrf_headers(client),
    )
    assert patch_res.status_code == 200
    updated = patch_res.get_json()["subject"]
    assert updated["name"] == "Advanced Algorithms"
    assert updated["subject_code"] is None

    # Delete
    del_res = client.delete(
        f"/api/subjects/{subj1['id']}", headers=_csrf_headers(client)
    )
    assert del_res.status_code == 200
    assert client.get(f"/api/subjects/{subj1['id']}").status_code == 404


def test_subject_validation_and_csrf(client):
    """Invalid inputs return 400 and missing CSRF token returns 400."""
    _login_as(client, "alice@example.com")

    no_csrf = client.post("/api/subjects", json={"name": "Physics"})
    assert no_csrf.status_code == 400

    empty_name = client.post(
        "/api/subjects",
        json={"name": "   "},
        headers=_csrf_headers(client),
    )
    assert empty_name.status_code == 400
    assert "name" in empty_name.get_json()["details"]

    created = client.post(
        "/api/subjects",
        json={"name": "Linear Algebra"},
        headers=_csrf_headers(client),
    ).get_json()["subject"]

    bad_patch = client.patch(
        f"/api/subjects/{created['id']}",
        json={},
        headers=_csrf_headers(client),
    )
    assert bad_patch.status_code == 400

    blank_patch = client.patch(
        f"/api/subjects/{created['id']}",
        json={"name": "  "},
        headers=_csrf_headers(client),
    )
    assert blank_patch.status_code == 400


def test_subject_user_data_isolation(client):
    """Users must not be able to view, edit, or delete another user's subjects."""
    _login_as(client, "alice@example.com")
    create_res = client.post(
        "/api/subjects",
        json={"name": "Alice Secret Course"},
        headers=_csrf_headers(client),
    )
    subject_id = create_res.get_json()["subject"]["id"]

    # Switch to Bob
    client.post("/api/auth/logout", headers=_csrf_headers(client))
    _login_as(client, "bob@example.com")

    bob_list = client.get("/api/subjects")
    assert bob_list.status_code == 200
    assert bob_list.get_json()["total"] == 0
    assert bob_list.get_json()["subjects"] == []

    assert client.get(f"/api/subjects/{subject_id}").status_code == 404
    assert (
        client.patch(
            f"/api/subjects/{subject_id}",
            json={"name": "Hijacked"},
            headers=_csrf_headers(client),
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/subjects/{subject_id}", headers=_csrf_headers(client)
        ).status_code
        == 404
    )


def test_subject_database_error_rolls_back(client):
    """Database errors on create should roll back and return 500."""
    _login_as(client, "alice@example.com")
    with patch("app.routes.subjects.db.session.commit", side_effect=SQLAlchemyError("err")), patch(
        "app.routes.subjects.db.session.rollback"
    ) as mock_rollback:
        res = client.post(
            "/api/subjects",
            json={"name": "Databases"},
            headers=_csrf_headers(client),
        )
    mock_rollback.assert_called_once()
    assert res.status_code == 500
