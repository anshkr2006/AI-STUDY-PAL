"""Tests for Phase 8H.6 Account Deletion, Data Export, and Privacy Controls."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import re
import zipfile

import pytest
from PIL import Image
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import AuthSession, EmailVerificationChallenge, ExternalAuthIdentity
from app.models.document import StudyDocument
from app.models.mistake import MistakeRecord
from app.models.planner import StudyPlan
from app.models.quiz import QuizAttempt
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.user import User
from app.services.account_privacy_service import (
    delete_user_account_permanently,
    retry_pending_privacy_deletions,
)
from app.services.email_service import get_memory_outbox


@pytest.fixture()
def app(tmp_path):
    class PrivacyTestConfig(Config):
        TESTING = True
        SECRET_KEY = "unit-test-only-key-" * 2
        AUTH_OTP_HMAC_SECRET = "unit-test-only-hmac-" * 2
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'privacy_test.db'}"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False
        MAIL_TRANSPORT = "memory"
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        AVATAR_UPLOAD_FOLDER = str(tmp_path / "avatars")

    application = create_app(PrivacyTestConfig)
    with application.app_context():
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


def _csrf(client):
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _make_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (30, 90, 220)).save(buf, format="PNG")
    buf.seek(0)
    return buf


def _make_pdf_bytes(text: str) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _seed_user_with_data(app, email: str, name: str, pdf_text: str, *, password: str | None = "StrongPass123!"):
    with app.app_context():
        user = User(
            name=name,
            email=email,
            password=password,
            email_verified=True,
            verification_required=True,
        )
        db.session.add(user)
        db.session.flush()
        if password is None:
            db.session.add(
                ExternalAuthIdentity(
                    user_id=user.id,
                    provider="google",
                    provider_subject=f"sub-{user.id}",
                    provider_email=email,
                    email_verified=True,
                )
            )
        subj = Subject(user_id=user.id, name=f"{name} Subject", subject_code=f"CS{user.id}01")
        db.session.add(subj)
        db.session.flush()
        db.session.add(
            QuizAttempt(
                user_id=user.id,
                subject_id=subj.id,
                topic_name="Memory",
                difficulty="medium",
                total_questions=1,
                correct_count=1,
                score_percent=100.0,
                status="completed",
            )
        )
        db.session.add(
            MistakeRecord(
                user_id=user.id,
                subject_id=subj.id,
                canonical_topic="Memory",
                fingerprint=f"fp-{user.id}",
                question_text="What is SRAM?",
                options=["Static RAM", "Serial RAM", "Sync RAM", "Slow RAM"],
                correct_index=0,
                correct_answer_text="Static RAM",
                status="unresolved",
            )
        )
        db.session.add(
            RevisionCard(
                user_id=user.id,
                subject_id=subj.id,
                topic_name="Memory",
                front_prompt="SRAM vs DRAM",
                back_answer="SRAM uses flip-flops; DRAM uses capacitors.",
            )
        )
        db.session.add(
            StudyPlan(
                user_id=user.id,
                title=f"{name} Plan",
                exam_date=datetime.now(timezone.utc).date() + timedelta(days=10),
                daily_hours=2.0,
            )
        )
        db.session.commit()
        uid = user.id
        sid = subj.id

    client = app.test_client()
    if password is not None:
        assert (
            client.post(
                "/api/auth/login",
                json={"email": email, "password": password},
                headers=_csrf(client),
            ).status_code
            == 200
        )
    else:
        from app.services.session_service import create_auth_session

        with app.app_context():
            sess_row, raw_secret = create_auth_session(uid, auth_method="google")
            s_id = sess_row.public_id
        with client.session_transaction() as sess:
            sess["_user_id"] = f"{uid}:1:{s_id}:{raw_secret}"
            sess["auth_sid"] = s_id
            sess["auth_secret"] = raw_secret

    # Upload PDF and avatar
    up_doc = client.post(
        "/api/documents",
        data={
            "file": (io.BytesIO(_make_pdf_bytes(pdf_text)), f"{name.lower()}_notes.pdf"),
            "subject_id": str(sid),
            "category": "notes",
        },
        content_type="multipart/form-data",
        headers=_csrf(client),
    )
    assert up_doc.status_code == 201
    up_av = client.post(
        "/api/auth/avatar",
        data={"avatar": (_make_png_bytes(), "avatar.png")},
        content_type="multipart/form-data",
        headers=_csrf(client),
    )
    assert up_av.status_code == 200
    return uid, sid, client


def test_export_isolation_manifest_and_secret_exclusion(app):
    alice_id, _, alice_client = _seed_user_with_data(app, "alice@example.test", "Alice", "Alice Secret Notes")
    bob_id, _, bob_client = _seed_user_with_data(app, "bob@example.test", "Bob", "Bob Private Notes")

    # Unauthenticated rejected
    anon = app.test_client()
    assert anon.post("/api/auth/account/export", json={"password": "x"}, headers=_csrf(anon)).status_code == 401

    # Wrong password rejected
    bad_pw = alice_client.post(
        "/api/auth/account/export",
        json={"password": "WrongPassword!"},
        headers=_csrf(alice_client),
    )
    assert bad_pw.status_code == 401

    # Valid export returns ZIP with no-store headers and only Alice's data
    res = alice_client.post(
        "/api/auth/account/export",
        json={"password": "StrongPass123!"},
        headers=_csrf(alice_client),
    )
    assert res.status_code == 200
    assert "no-store" in res.headers.get("Cache-Control", "")

    zf = zipfile.ZipFile(io.BytesIO(res.data))
    names = set(zf.namelist())
    assert "manifest.json" in names
    assert "profile.json" in names
    assert "subjects.json" in names
    assert "documents.json" in names
    assert any(n.startswith("files/documents/") and n.endswith("alice_notes.pdf") for n in names)
    assert any(n.startswith("files/avatar/") for n in names)
    assert not any("bob" in n.lower() for n in names)

    manifest = json.loads(zf.read("manifest.json"))
    assert manifest["schema_version"] == "1.0"
    assert manifest["user_id"] == alice_id

    raw_dump_text = "\n".join(zf.read(n).decode("utf-8", errors="ignore") for n in names if n.endswith(".json") and n != "manifest.json")
    for forbidden in ("password_hash", "credential_digest", "auth_secret", "otp_hmac", "token_digest", "provider_subject", "bob@example.test", "Bob Private Notes"):
        assert forbidden not in raw_dump_text

    # Bob's data remains untouched
    assert bob_client.get("/api/auth/me").status_code == 200
    assert bob_id != alice_id


def test_account_deletion_preserves_other_users_and_revokes_sessions(app):
    alice_id, _, alice_client = _seed_user_with_data(app, "alice_del@example.test", "Alice", "Alice Notes")
    bob_id, _, bob_client = _seed_user_with_data(app, "bob_keep@example.test", "Bob", "Bob Notes")

    # Second browser session for Alice
    alice_b2 = app.test_client()
    assert (
        alice_b2.post(
            "/api/auth/login",
            json={"email": "alice_del@example.test", "password": "StrongPass123!"},
            headers=_csrf(alice_b2),
        ).status_code
        == 200
    )

    summary = alice_client.get("/api/auth/account/deletion-summary")
    assert summary.status_code == 200
    assert summary.get_json()["counts"]["subjects"] == 1
    assert summary.get_json()["counts"]["study_documents"] == 1

    # Missing DELETE confirmation rejected
    bad_confirm = alice_client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "delete", "password": "StrongPass123!"},
        headers=_csrf(alice_client),
    )
    assert bad_confirm.status_code == 400

    # Wrong password rejected
    bad_pw = alice_client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "DELETE", "password": "Wrong!"},
        headers=_csrf(alice_client),
    )
    assert bad_pw.status_code == 401

    with app.app_context():
        alice_doc = StudyDocument.query.filter_by(user_id=alice_id).first()
        alice_user = db.session.get(User, alice_id)
        alice_doc_file = Path(app.config["UPLOAD_FOLDER"]) / str(alice_id) / alice_doc.stored_filename
        alice_av_file = Path(app.config["AVATAR_UPLOAD_FOLDER"]) / alice_user.avatar_filename
        bob_doc = StudyDocument.query.filter_by(user_id=bob_id).first()
        bob_doc_file = Path(app.config["UPLOAD_FOLDER"]) / str(bob_id) / bob_doc.stored_filename
        assert alice_doc_file.exists()
        assert alice_av_file.exists()
        assert bob_doc_file.exists()

    # Valid deletion
    del_res = alice_client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "DELETE", "password": "StrongPass123!"},
        headers=_csrf(alice_client),
    )
    assert del_res.status_code == 200
    assert alice_client.get("/api/auth/me").status_code == 401
    assert alice_b2.get("/api/auth/me").status_code == 401

    with app.app_context():
        assert db.session.get(User, alice_id) is None
        assert Subject.query.filter_by(user_id=alice_id).count() == 0
        assert StudyDocument.query.filter_by(user_id=alice_id).count() == 0
        assert AuthSession.query.filter_by(user_id=alice_id).count() == 0
        assert not alice_doc_file.exists()
        assert not alice_av_file.exists()

        # Bob completely preserved
        assert db.session.get(User, bob_id) is not None
        assert Subject.query.filter_by(user_id=bob_id).count() == 1
        assert StudyDocument.query.filter_by(user_id=bob_id).count() == 1
        assert bob_doc_file.exists()


def test_google_only_otp_purpose_isolation_and_replay_rejection(app):
    g_id, _, g_client = _seed_user_with_data(app, "gonly_priv@example.test", "GOnly", "GOnly Notes", password=None)
    with app.app_context():
        get_memory_outbox().clear()

    # Request export OTP
    assert g_client.post("/api/auth/account/export-otp", headers=_csrf(g_client)).status_code == 202
    with app.app_context():
        export_otp = re.search(r"\b(\d{6})\b", get_memory_outbox().get_messages()[-1].text_body).group(1)

    # Export OTP CANNOT be used for account deletion (cross-purpose rejection)
    cross_del = g_client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "DELETE", "otp": export_otp},
        headers=_csrf(g_client),
    )
    assert cross_del.status_code == 400

    # Valid export with export OTP succeeds, and replay fails
    exp_ok = g_client.post(
        "/api/auth/account/export",
        json={"otp": export_otp},
        headers=_csrf(g_client),
    )
    assert exp_ok.status_code == 200
    exp_replay = g_client.post(
        "/api/auth/account/export",
        json={"otp": export_otp},
        headers=_csrf(g_client),
    )
    assert exp_replay.status_code == 400

    # Request delete OTP -> expire it -> rejected
    assert g_client.post("/api/auth/account/delete-otp", headers=_csrf(g_client)).status_code == 202
    with app.app_context():
        del_otp_expired = re.search(r"\b(\d{6})\b", get_memory_outbox().get_messages()[-1].text_body).group(1)
        ch = EmailVerificationChallenge.query.filter_by(user_id=g_id, purpose="account_delete_otp", consumed_at=None).first()
        ch.created_at = datetime.now(timezone.utc) - timedelta(minutes=2)
        ch.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()
    assert (
        g_client.post(
            "/api/auth/account/delete",
            json={"acknowledge": True, "confirmation": "DELETE", "otp": del_otp_expired},
            headers=_csrf(g_client),
        ).status_code
        == 400
    )

    # Fresh delete OTP succeeds
    assert g_client.post("/api/auth/account/delete-otp", headers=_csrf(g_client)).status_code == 202
    with app.app_context():
        del_otp = re.search(r"\b(\d{6})\b", get_memory_outbox().get_messages()[-1].text_body).group(1)
    assert (
        g_client.post(
            "/api/auth/account/delete",
            json={"acknowledge": True, "confirmation": "DELETE", "otp": del_otp},
            headers=_csrf(g_client),
        ).status_code
        == 200
    )


def test_db_rollback_preserves_files_and_fs_failure_retries(app, monkeypatch):
    uid, _, client = _seed_user_with_data(app, "rollback@example.test", "Roll", "Roll Notes")

    with app.app_context():
        doc = StudyDocument.query.filter_by(user_id=uid).first()
        doc_path = Path(app.config["UPLOAD_FOLDER"]) / str(uid) / doc.stored_filename
        assert doc_path.exists()

        # 1. DB commit failure must NOT delete files
        def fail_commit():
            raise SQLAlchemyError("simulated commit failure")

        monkeypatch.setattr(db.session, "commit", fail_commit)
        del_fail = client.post(
            "/api/auth/account/delete",
            json={"acknowledge": True, "confirmation": "DELETE", "password": "StrongPass123!"},
            headers=_csrf(client),
        )
        assert del_fail.status_code == 500
        monkeypatch.undo()
        assert doc_path.exists()

    # 2. Post-commit filesystem failure quarantines & retry cleans up
    orig_unlink = Path.unlink

    def fail_unlink(self, *args, **kwargs):
        if ".pdf" in str(self):
            raise OSError("simulated file lock")
        return orig_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_unlink)
    with app.app_context():
        res = delete_user_account_permanently(
            user_id=uid,
            acknowledge=True,
            confirmation="DELETE",
            password="StrongPass123!",
        )
        assert res["deleted"] is True
        assert res["pending_file_cleanup"] is True
        assert not doc_path.exists()
        quarantined = list((Path(app.config["UPLOAD_FOLDER"]) / str(uid)).glob("*.pending-delete"))
        assert len(quarantined) == 1

    monkeypatch.undo()
    with app.app_context():
        removed = retry_pending_privacy_deletions()
        assert removed >= 1
        assert list((Path(app.config["UPLOAD_FOLDER"]) / str(uid)).glob("*.pending-delete")) == []


def test_external_ai_consent_enforcement_and_concurrent_deletion(app):
    uid, _, client = _seed_user_with_data(app, "consent@example.test", "Consent", "Consent Notes")
    # Default consent is False
    me = client.get("/api/auth/me").get_json()["user"]
    assert me["preferences"]["external_ai_consent"] is False

    # External AI ask rejects external call when consent is False
    ai_res = client.post(
        "/api/ai/ask",
        json={"question": "What is SRAM?", "use_external_ai": True, "external_ai_consent": True},
        headers=_csrf(client),
    )
    assert ai_res.status_code == 403

    # Concurrent deletion requests: one succeeds (200), one fails cleanly (401/404)
    def _delete_worker():
        w = app.test_client()
        with w.session_transaction() as sess:
            with client.session_transaction() as src:
                for k, v in src.items():
                    sess[k] = v
        return w.post(
            "/api/auth/account/delete",
            json={"acknowledge": True, "confirmation": "DELETE", "password": "StrongPass123!"},
            headers=_csrf(w),
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_delete_worker)
        f2 = pool.submit(_delete_worker)
        statuses = sorted([f1.result(), f2.result()])
    assert statuses[0] == 200
    assert statuses[1] in (401, 404)


def test_durable_crash_recovery_journal_and_zero_external_ai_provider_calls(app, monkeypatch):
    # 1. Zero external AI provider calls when external_ai_consent=False
    uid, sid, client = _seed_user_with_data(app, "noai@example.test", "NoAI", "SRAM is static memory")
    gemini_calls = []

    import app.services.gemini_provider as gemini_mod

    def spy_gemini(*args, **kwargs):
        gemini_calls.append((args, kwargs))
        raise AssertionError("Gemini provider must never be called when external_ai_consent=False")

    for attr in dir(gemini_mod):
        if attr.startswith(("generate", "ask", "call", "stream")):
            monkeypatch.setattr(gemini_mod, attr, spy_gemini)

    assert client.post(
        "/api/ai/ask",
        json={"question": "What is SRAM?", "use_external_ai": True, "external_ai_consent": True},
        headers=_csrf(client),
    ).status_code == 403
    assert client.post(
        "/api/quizzes/start",
        json={"subject_id": sid, "topic_name": "Memory", "num_questions": 1, "use_external_ai": True, "external_ai_consent": True},
        headers=_csrf(client),
    ).status_code in (200, 201, 400)
    assert client.post(
        "/api/revision/cards/generate",
        json={"subject_id": sid, "topic_name": "Memory", "use_external_ai": True, "external_ai_consent": True},
        headers=_csrf(client),
    ).status_code in (200, 201, 400)
    assert client.post(
        "/api/viva/sessions",
        json={"subject_id": sid, "topic_name": "Memory", "use_external_ai": True, "external_ai_consent": True},
        headers=_csrf(client),
    ).status_code in (200, 201, 400, 422)
    assert gemini_calls == []

    # 2. Durable crash-recovery journal:
    #    a) Stale journal for an EXISTING user must NOT delete their files
    with app.app_context():
        doc = StudyDocument.query.filter_by(user_id=uid).first()
        doc_path = Path(app.config["UPLOAD_FOLDER"]) / str(uid) / doc.stored_filename
        stale_journal = Path(app.config["UPLOAD_FOLDER"]) / f".pending-account-cleanup.{uid}.stale.json"
        stale_journal.write_text(json.dumps({"user_id": uid, "doc_files": [str(doc_path)]}), encoding="utf-8")
        retry_pending_privacy_deletions()
        assert doc_path.exists()
        assert not stale_journal.exists()

        # b) Journal for a DELETED user (simulated crash right after DB commit) cleans up orphaned files
        orphan_file = Path(app.config["UPLOAD_FOLDER"]) / "orphan_after_crash.pdf"
        orphan_file.write_bytes(b"%PDF-1.4 orphan")
        crash_journal = Path(app.config["UPLOAD_FOLDER"]) / ".pending-account-cleanup.999999.crash.json"
        crash_journal.write_text(
            json.dumps({"user_id": 999999, "doc_files": [str(orphan_file)], "avatar_file": None}),
            encoding="utf-8",
        )
        removed = retry_pending_privacy_deletions()
        assert removed >= 1
        assert not orphan_file.exists()
        assert not crash_journal.exists()
        # Idempotent second pass
        assert retry_pending_privacy_deletions() == 0


def test_registered_account_deletion_after_mock_exam_creation(app):
    """Verify registered user deletion cascades cleanly after creating a Mock Exam (sections/questions/attempts/responses)."""
    from app.models.mock_exam import MockExam, MockExamAttempt, MockExamQuestion, MockExamResponse, MockExamSection
    from app.models.quiz import QuizQuestionBank

    uid, sid, client = _seed_user_with_data(app, "mock_del@example.test", "MockDel", "Mock Exam Course")
    with app.app_context():
        db.session.add(
            QuizQuestionBank(
                user_id=uid,
                subject_id=sid,
                topic_name="Virtual Memory",
                difficulty="medium",
                question_text="What causes a page fault?",
                options=["Page not in physical memory", "Cache hit", "Disk spin-up", "TLB hit"],
                correct_index=0,
                explanation="Accessing a non-resident page triggers a page fault.",
            )
        )
        db.session.commit()

    start_res = client.post(
        "/api/mock-exams/start",
        json={"subject_id": sid, "mcq_count": 1, "short_count": 0, "long_count": 0},
        headers=_csrf(client),
    )
    assert start_res.status_code == 201
    exam_id = start_res.get_json()["exam"]["id"]

    del_res = client.post(
        "/api/auth/account/delete",
        json={"acknowledge": True, "confirmation": "DELETE", "password": "StrongPass123!"},
        headers=_csrf(client),
    )
    assert del_res.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    with app.app_context():
        assert db.session.get(User, uid) is None
        assert MockExam.query.filter_by(user_id=uid).count() == 0
        assert MockExamSection.query.filter_by(exam_id=exam_id).count() == 0
        assert MockExamQuestion.query.filter_by(exam_id=exam_id).count() == 0
        assert MockExamAttempt.query.filter_by(user_id=uid).count() == 0
        assert MockExamResponse.query.count() == 0
