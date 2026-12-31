"""Phase 8O.6 — Comprehensive tests for local & mocked S3-compatible cloud storage."""

from __future__ import annotations

from io import BytesIO
import tempfile
from pathlib import Path
import zipfile

from botocore.exceptions import BotoCoreError, ClientError
import pymupdf as fitz
from PIL import Image
import pytest

from app import create_app
from app.extensions import db
from app.models.document import StudyDocument
from app.models.storage import PendingStorageDeletion
from app.models.user import User
from app.services.guest_cleanup_service import cleanup_guest_user
from app.services.storage_service import (
    avatar_object_key,
    document_object_key,
    retry_pending_storage_deletions,
    validate_avatar_filename,
    validate_document_filename,
)


class FakeS3Body:
    def __init__(self, data: bytes) -> None:
        self._buf = BytesIO(data)

    def read(self, amt: int = -1) -> bytes:
        return self._buf.read(amt)

    def close(self) -> None:
        self._buf.close()


class FakeS3Client:
    """In-memory S3-compatible mock supporting versioning and failure injection."""

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}
        self.extra_args: dict[tuple[str, str], dict] = {}
        self.versions: dict[tuple[str, str], list[str]] = {}
        self.fail_uploads = False
        self.fail_deletes = False
        self.fail_gets = False

    def upload_fileobj(self, fileobj, bucket: str, key: str, ExtraArgs=None) -> None:
        if self.fail_uploads:
            raise BotoCoreError()
        data = fileobj.read()
        self.objects[(bucket, key)] = data
        self.extra_args[(bucket, key)] = dict(ExtraArgs or {})
        self.versions.setdefault((bucket, key), []).append(f"v{len(self.versions.get((bucket, key), [])) + 1}")

    def get_object(self, Bucket: str, Key: str) -> dict:
        if self.fail_gets:
            raise BotoCoreError()
        if (Bucket, Key) not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "Not found"}}, "GetObject")
        data = self.objects[(Bucket, Key)]
        return {"Body": FakeS3Body(data), "ContentLength": len(data)}

    def head_object(self, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.objects:
            raise FileNotFoundError(Key)
        return {"ContentLength": len(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket: str, Key: str) -> None:
        if self.fail_deletes:
            raise BotoCoreError()
        self.objects.pop((Bucket, Key), None)

    def list_object_versions(self, Bucket: str, Prefix: str) -> dict:
        vers = []
        for (b, k), vlist in self.versions.items():
            if b == Bucket and k == Prefix:
                for vid in vlist:
                    vers.append({"Key": k, "VersionId": vid})
        return {"Versions": vers, "DeleteMarkers": []}

    def delete_objects(self, Bucket: str, Delete: dict) -> dict:
        if self.fail_deletes:
            raise RuntimeError("Simulated S3 delete_objects outage")
        for obj in Delete.get("Objects") or []:
            self.objects.pop((Bucket, obj["Key"]), None)
            self.versions.pop((Bucket, obj["Key"]), None)
        return {"Deleted": Delete.get("Objects") or []}


def _make_pdf_bytes(text: str = "Operating Systems CPU Scheduling Round Robin") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(7, 61, 243)).save(buf, format="PNG")
    return buf.getvalue()


def _build_app(tmp_path: Path, *, backend: str = "s3", max_user_bytes: int = 50 * 1024 * 1024, delete_versions: bool = False):
    uploads = tmp_path / "uploads"
    avatars = tmp_path / "avatars"
    uploads.mkdir(exist_ok=True)
    avatars.mkdir(exist_ok=True)

    from app.config import Config

    class _TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path / 'storage.db').as_posix()}"
        UPLOAD_FOLDER = str(uploads)
        AVATAR_UPLOAD_FOLDER = str(avatars)
        STORAGE_BACKEND = backend
        S3_ENDPOINT_URL = "https://s3.us-west-004.backblazeb2.com"
        S3_BUCKET_NAME = "asp-private-test-bucket"
        S3_REGION = "us-west-004"
        S3_ACCESS_KEY_ID = "test-key-id"
        S3_SECRET_ACCESS_KEY = "test-secret-key"
        S3_DELETE_ALL_VERSIONS = delete_versions
        MAX_USER_STORAGE_BYTES = max_user_bytes
        GUEST_MAX_STORAGE_BYTES = 15 * 1024 * 1024
        RATELIMIT_ENABLED = False
        MAIL_TRANSPORT = "memory"
        WTF_CSRF_ENABLED = False

    app = create_app(_TestConfig)
    fake_s3 = FakeS3Client()
    if backend == "s3":
        app.extensions["s3_client"] = fake_s3
    with app.app_context():
        db.create_all()
    return app, fake_s3


def _create_user_and_login(app, email: str, password: str = "CloudPass!2026"):
    with app.app_context():
        u = User(name="Cloud Tester", email=email, password=password, email_verified=True)
        db.session.add(u)
        db.session.commit()
        uid = u.id
    client = app.test_client()
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return client, uid


def test_key_validation_blocks_path_traversal():
    with pytest.raises(ValueError):
        validate_document_filename("../secret.pdf")
    with pytest.raises(ValueError):
        validate_document_filename("sub/doc.pdf")
    with pytest.raises(ValueError):
        validate_document_filename("evil.exe")
    assert validate_avatar_filename("../avatar.webp") is None
    assert validate_avatar_filename("a/b.webp") is None
    assert document_object_key(42, "abc123.pdf") == "users/42/documents/abc123.pdf"
    assert avatar_object_key(42, "avatar_1234.webp") == "users/42/avatars/avatar_1234.webp"


def test_s3_pdf_avatar_isolation_export_and_deletion(tmp_path: Path):
    app, fake_s3 = _build_app(tmp_path, backend="s3", delete_versions=True)
    client_a, uid_a = _create_user_and_login(app, "usera@example.com")
    client_b, _uid_b = _create_user_and_login(app, "userb@example.com")

    sub_id = client_a.post("/api/subjects", json={"name": "OS", "subject_code": "CS301"}).get_json()["subject"]["id"]
    pdf_bytes = _make_pdf_bytes("Round Robin scheduling uses a fixed time quantum.")
    up = client_a.post(
        "/api/documents",
        data={
            "subject_id": str(sub_id),
            "category": "notes",
            "title": "OS Notes",
            "file": (BytesIO(pdf_bytes), "os_notes.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    doc = up.get_json()["document"]
    doc_id = doc["id"]
    with app.app_context():
        stored_name = db.session.get(StudyDocument, doc_id).stored_filename

    # Stored in mocked private S3, not on local disk
    s3_key = document_object_key(uid_a, stored_name)
    assert ("asp-private-test-bucket", s3_key) in fake_s3.objects
    assert "ACL" not in fake_s3.extra_args[("asp-private-test-bucket", s3_key)]
    assert not (tmp_path / "uploads" / str(uid_a) / stored_name).exists()

    # Owner download & preview succeed
    dl = client_a.get(f"/api/documents/{doc_id}/download")
    assert dl.status_code == 200
    assert dl.data == pdf_bytes
    pv = client_a.get(f"/api/documents/{doc_id}/preview")
    assert pv.status_code == 200

    # Cross-user download blocked (404)
    assert client_b.get(f"/api/documents/{doc_id}/download").status_code == 404

    # Avatar upload, fetch, cross-user isolation, and replacement
    av1 = client_a.post(
        "/api/auth/avatar",
        data={"avatar": (BytesIO(_make_png_bytes()), "pic1.png")},
        content_type="multipart/form-data",
    )
    assert av1.status_code == 200
    with app.app_context():
        fn1 = db.session.get(User, uid_a).avatar_filename
    assert ("asp-private-test-bucket", avatar_object_key(uid_a, fn1)) in fake_s3.objects
    assert client_a.get(f"/api/auth/avatar/{uid_a}").status_code == 200
    assert client_b.get(f"/api/auth/avatar/{uid_a}").status_code == 404

    av2 = client_a.post(
        "/api/auth/avatar",
        data={"avatar": (BytesIO(_make_png_bytes()), "pic2.png")},
        content_type="multipart/form-data",
    )
    assert av2.status_code == 200
    with app.app_context():
        fn2 = db.session.get(User, uid_a).avatar_filename
    assert fn2 != fn1
    assert ("asp-private-test-bucket", avatar_object_key(uid_a, fn1)) not in fake_s3.objects
    assert ("asp-private-test-bucket", avatar_object_key(uid_a, fn2)) in fake_s3.objects

    # Account ZIP export includes S3 PDF & avatar
    exp = client_a.post("/api/auth/account/export", json={"password": "CloudPass!2026"})
    assert exp.status_code == 200
    with zipfile.ZipFile(BytesIO(exp.data), "r") as zf:
        names = zf.namelist()
        assert any(n.startswith("files/documents/") and n.endswith(".pdf") for n in names)
        assert any(n.startswith("files/avatar/") and n.endswith(".webp") for n in names)

    # Permanent account deletion removes all S3 objects
    del_resp = client_a.post(
        "/api/auth/account/delete",
        json={"password": "CloudPass!2026", "confirmation": "DELETE", "acknowledge": True},
    )
    assert del_resp.status_code == 200
    assert len(fake_s3.objects) == 0


def test_s3_quota_outage_and_deferred_cleanup(tmp_path: Path):
    app, fake_s3 = _build_app(tmp_path, backend="s3", max_user_bytes=200)
    client, uid = _create_user_and_login(app, "quota@example.com")
    sub_id = client.post("/api/subjects", json={"name": "DBMS", "subject_code": "CS302"}).get_json()["subject"]["id"]

    # Exceeds 1024-byte quota -> 413
    big_pdf = _make_pdf_bytes("A " * 800)
    r_quota = client.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Big", "file": (BytesIO(big_pdf), "big.pdf")},
        content_type="multipart/form-data",
    )
    assert r_quota.status_code == 413
    assert r_quota.get_json()["code"] == "storage_quota_exceeded"

    # Raise quota, simulate S3 upload outage -> 503
    app.config["MAX_USER_STORAGE_BYTES"] = 50 * 1024 * 1024
    fake_s3.fail_uploads = True
    r_err = client.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Outage", "file": (BytesIO(big_pdf), "out.pdf")},
        content_type="multipart/form-data",
    )
    assert r_err.status_code == 503
    assert r_err.get_json()["code"] == "storage_unavailable"

    # Upload succeeds, then simulate S3 delete failure -> persisted in PendingStorageDeletion
    fake_s3.fail_uploads = False
    r_ok = client.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Ok", "file": (BytesIO(big_pdf), "ok.pdf")},
        content_type="multipart/form-data",
    )
    assert r_ok.status_code == 201
    doc_id = r_ok.get_json()["document"]["id"]
    with app.app_context():
        stored_name = db.session.get(StudyDocument, doc_id).stored_filename

    fake_s3.fail_deletes = True
    r_del = client.delete(f"/api/documents/{doc_id}")
    assert r_del.status_code == 200
    assert r_del.get_json()["cleanup_pending"] is True

    with app.app_context():
        assert PendingStorageDeletion.query.count() == 1
        fake_s3.fail_deletes = False
        retried = retry_pending_storage_deletions()
        assert retried == 1
        assert PendingStorageDeletion.query.count() == 0
        assert ("asp-private-test-bucket", document_object_key(uid, stored_name)) not in fake_s3.objects


def test_s3_guest_demo_seed_and_cleanup(tmp_path: Path):
    app, fake_s3 = _build_app(tmp_path, backend="s3")
    guest_client = app.test_client()
    r = guest_client.post("/api/guest/start", json={})
    assert r.status_code == 201
    assert len(fake_s3.objects) > 0

    with app.app_context():
        guest = User.query.filter_by(is_guest=True).first()
        assert guest is not None
        assert cleanup_guest_user(guest.id) is True
        assert len(fake_s3.objects) == 0


def test_local_storage_backward_compatibility(tmp_path: Path):
    app, _ = _build_app(tmp_path, backend="local")
    client, uid = _create_user_and_login(app, "local@example.com")
    sub_id = client.post("/api/subjects", json={"name": "Networks", "subject_code": "CS303"}).get_json()["subject"]["id"]
    pdf_bytes = _make_pdf_bytes("TCP three-way handshake.")
    up = client.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Net", "file": (BytesIO(pdf_bytes), "net.pdf")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    doc_id = up.get_json()["document"]["id"]
    with app.app_context():
        stored_name = db.session.get(StudyDocument, doc_id).stored_filename
    assert (tmp_path / "uploads" / str(uid) / stored_name).is_file()
    assert client.get(f"/api/documents/{doc_id}/download").data == pdf_bytes
