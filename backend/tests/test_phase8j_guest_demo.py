"""Phase 8J — Guest Demo isolation, quotas, Gemini protection, expiry & cleanup tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.subject import Subject
from app.models.user import User
from app.services.ai_quota import can_call_gemini, get_quota_status, record_usage
from app.services.guest_cleanup_service import cleanup_expired_guests


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "guest_test.db"
    upload_dir = tmp_path / "uploads"
    avatar_dir = tmp_path / "avatars"

    class GuestTestConfig(Config):
        TESTING = True
        SECRET_KEY = "guest-demo-test-secret-key-32-chars-min"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_file.as_posix()}"
        WTF_CSRF_ENABLED = True
        UPLOAD_FOLDER = str(upload_dir)
        AVATAR_UPLOAD_FOLDER = str(avatar_dir)
        RATELIMIT_ENABLED = True
        RATELIMIT_STORAGE_URI = "memory://"
        GUEST_START_RATE_LIMIT = "30 per minute"

    flask_app = create_app(GuestTestConfig)
    with flask_app.app_context():
        db.create_all()
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


def _csrf(client) -> str:
    return client.get("/api/auth/csrf-token").get_json()["csrf_token"]


def _headers(client) -> dict[str, str]:
    return {"X-CSRFToken": _csrf(client)}


def _minimal_pdf(extra_padding: int = 0) -> bytes:
    body = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
    if extra_padding > 0:
        body = b"%PDF-1.4\n%" + (b"A" * extra_padding) + b"\n%%EOF\n"
    return body


def test_guest_start_seeds_three_subjects_and_is_idempotent(app):
    c = app.test_client()
    r1 = c.post("/api/guest/start", headers=_headers(c))
    assert r1.status_code == 201
    d1 = r1.get_json()
    assert d1["user"]["is_guest"] is True
    assert d1["user"]["preferences"]["external_ai_consent"] is False
    assert d1["guest"]["limits"]["quiz_attempts_max"] == 3
    assert d1["guest"]["limits"]["mock_exam_attempts_max"] == 1
    assert d1["guest"]["limits"]["viva_sessions_max"] == 1
    assert d1["guest"]["limits"]["gemini_requests_max"] == 3

    subs = c.get("/api/subjects").get_json()["subjects"]
    names = {s["name"] for s in subs}
    assert names == {"Operating Systems", "DBMS", "Computer Networks"}

    # Calling /api/guest/start again in same session resumes idempotently without duplicate user
    r2 = c.post("/api/guest/start", headers=_headers(c))
    assert r2.status_code == 200
    assert r2.get_json()["resumed"] is True
    assert r2.get_json()["user"]["id"] == d1["user"]["id"]


def test_guest_to_guest_and_registered_isolation(app):
    c1 = app.test_client()
    c2 = app.test_client()
    reg = app.test_client()

    g1 = c1.post("/api/guest/start", headers=_headers(c1)).get_json()["user"]
    g2 = c2.post("/api/guest/start", headers=_headers(c2)).get_json()["user"]
    assert g1["id"] != g2["id"]

    # Register a real user
    with app.app_context():
        u = User(name="Real User", email="real-iso@example.com", password="RealPassword123!", email_verified=True)
        db.session.add(u)
        db.session.flush()
        rs = Subject(user_id=u.id, name="Compiler Design")
        db.session.add(rs)
        db.session.commit()
        real_sub_id = rs.id

    g1_subs = c1.get("/api/subjects").get_json()["subjects"]
    g2_subs = c2.get("/api/subjects").get_json()["subjects"]
    g1_sub_id = g1_subs[0]["id"]
    g2_sub_id = g2_subs[0]["id"]
    assert g1_sub_id != g2_sub_id

    # Cross-guest and guest-to-registered access must return 404
    assert c1.get(f"/api/subjects/{g2_sub_id}").status_code == 404
    assert c1.get(f"/api/subjects/{real_sub_id}").status_code == 404

    reg.post(
        "/api/auth/login",
        json={"email": "real-iso@example.com", "password": "RealPassword123!"},
        headers=_headers(reg),
    )
    assert reg.get(f"/api/subjects/{g1_sub_id}").status_code == 404


def test_guest_restricted_endpoints_blocked_and_registered_unaffected(app):
    gc = app.test_client()
    gc.post("/api/guest/start", headers=_headers(gc))
    h = _headers(gc)

    restricted_calls = [
        ("POST", "/api/auth/change-password", {"current_password": "x", "new_password": "NewPassword123!"}),
        ("POST", "/api/auth/google/link", {"credential": "tok"}),
        ("POST", "/api/auth/google/disconnect", {}),
        ("POST", "/api/auth/verify-email", {"email": "a@b.com", "otp": "123456"}),
        ("POST", "/api/auth/resend-otp", {"email": "a@b.com"}),
        ("PATCH", "/api/auth/preferences", {"default_daily_hours": 5}),
        ("GET", "/api/auth/profile", None),
        ("PATCH", "/api/auth/profile", {"name": "Hack"}),
        ("POST", "/api/auth/avatar", {}),
        ("DELETE", "/api/auth/avatar", None),
        ("GET", "/api/auth/sessions", None),
        ("POST", "/api/auth/sessions/revoke-others", {}),
        ("POST", "/api/auth/account/export-otp", {}),
        ("POST", "/api/auth/account/export", {}),
        ("GET", "/api/auth/account/deletion-summary", None),
        ("POST", "/api/auth/account/delete-otp", {}),
        ("POST", "/api/auth/account/delete", {}),
    ]
    for method, url, body in restricted_calls:
        res = gc.open(url, method=method, json=body, headers=h)
        assert res.status_code == 403, f"Expected 403 on {method} {url}, got {res.status_code}"
        assert res.get_json()["code"] == "GUEST_RESTRICTED"


def test_guest_quotas_upload_size_and_gemini_protection(app):
    gc = app.test_client()
    gdata = gc.post("/api/guest/start", headers=_headers(gc)).get_json()
    gid = gdata["user"]["id"]
    h = _headers(gc)
    subs = gc.get("/api/subjects").get_json()["subjects"]
    sub_id = next(s["id"] for s in subs if s["name"] == "Operating Systems")

    # 1. 1 personal subject allowed (4th total), 5th blocked
    r_sub = gc.post("/api/subjects", json={"name": "Algorithms"}, headers=h)
    assert r_sub.status_code == 201
    r_sub2 = gc.post("/api/subjects", json={"name": "Compilers"}, headers=h)
    assert r_sub2.status_code == 403
    assert r_sub2.get_json()["code"] == "GUEST_QUOTA_EXCEEDED"

    # 2. Oversized > 5 MB PDF rejected with 413
    big_pdf = _minimal_pdf(extra_padding=5 * 1024 * 1024 + 1024)
    r_big = gc.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Too Big", "file": (BytesIO(big_pdf), "big.pdf")},
        content_type="multipart/form-data",
        headers=h,
    )
    assert r_big.status_code == 413

    # 3. Up to 3 valid extra PDFs succeed, 4th blocked
    ok_pdf = _minimal_pdf()
    for idx in range(1, 4):
        r_ok = gc.post(
            "/api/documents",
            data={"subject_id": str(sub_id), "category": "notes", "title": f"Extra Note {idx}", "file": (BytesIO(ok_pdf), f"ok{idx}.pdf")},
            content_type="multipart/form-data",
            headers=h,
        )
        assert r_ok.status_code == 201
    r_4th = gc.post(
        "/api/documents",
        data={"subject_id": str(sub_id), "category": "notes", "title": "Fourth Note", "file": (BytesIO(ok_pdf), "ok4.pdf")},
        content_type="multipart/form-data",
        headers=h,
    )
    assert r_4th.status_code == 403
    assert r_4th.get_json()["code"] == "GUEST_QUOTA_EXCEEDED"

    # 4. 3 quiz attempts allowed, 4th blocked
    for _ in range(3):
        rq = gc.post(
            "/api/quizzes/start",
            json={"subject_id": sub_id, "topic_name": "CPU Scheduling & Round Robin", "count": 1},
            headers=h,
        )
        assert rq.status_code == 201
    rq4 = gc.post(
        "/api/quizzes/start",
        json={"subject_id": sub_id, "topic_name": "CPU Scheduling & Round Robin", "count": 1},
        headers=h,
    )
    assert rq4.status_code == 403

    # 5. 1 mock exam allowed, 2nd blocked
    rm1 = gc.post("/api/mock-exams/start", json={"subject_id": sub_id, "mcq_count": 1, "short_count": 0, "long_count": 0}, headers=h)
    assert rm1.status_code == 201
    rm2 = gc.post("/api/mock-exams/start", json={"subject_id": sub_id, "mcq_count": 1, "short_count": 0, "long_count": 0}, headers=h)
    assert rm2.status_code == 403

    # 6. 1 Viva session allowed, 2nd blocked
    rv1 = gc.post("/api/viva/sessions", json={"subject_id": sub_id, "topic_name": "CPU Scheduling & Round Robin"}, headers=h)
    assert rv1.status_code == 201
    rv2 = gc.post("/api/viva/sessions", json={"subject_id": sub_id, "topic_name": "CPU Scheduling & Round Robin"}, headers=h)
    assert rv2.status_code == 403

    # 7. Gemini quota isolation & consent
    with app.app_context():
        app.config["GEMINI_API_KEY"] = "fake-test-key"
        ok, msg = can_call_gemini(user_id=gid, user_saved_consent=False, use_external_ai=True, external_consent=True)
        assert ok is False
        for _ in range(3):
            record_usage(gid, 10, 10)
        q_guest = get_quota_status(gid)
        assert q_guest["daily_limit"] == 3
        assert q_guest["remaining_today"] == 0
        ok2, msg2 = can_call_gemini(user_id=gid, user_saved_consent=True, use_external_ai=True, external_consent=True)
        assert ok2 is False
        assert "3 requests" in (msg2 or "")

        # Registered user quota remains 50/450 unaffected
        reg_u = User(name="Reg", email="reg-quota@example.com", password="Password123!", email_verified=True)
        db.session.add(reg_u)
        db.session.commit()
        q_reg = get_quota_status(reg_u.id)
        assert q_reg["daily_limit"] == 50
        assert q_reg["global_limit"] == 450
        assert q_reg["global_used_today"] == 0


def test_guest_expiry_exit_and_cleanup_recovery(app, monkeypatch):
    gc = app.test_client()
    gdata = gc.post("/api/guest/start", headers=_headers(gc)).get_json()
    gid = gdata["user"]["id"]
    upload_dir = Path(app.config["UPLOAD_FOLDER"]) / str(gid)
    assert upload_dir.exists()
    assert any(upload_dir.glob("*.pdf"))

    # Start quiz, mock exam, and viva before exit to verify full cascade purge
    subs = gc.get("/api/subjects").get_json()["subjects"]
    os_id = next(s["id"] for s in subs if s["name"] == "Operating Systems")
    assert gc.post("/api/quizzes/start", json={"subject_id": os_id, "topic_name": "CPU Scheduling & Round Robin", "count": 1}, headers=_headers(gc)).status_code == 201
    assert gc.post("/api/mock-exams/start", json={"subject_id": os_id, "mcq_count": 1, "short_count": 0, "long_count": 0}, headers=_headers(gc)).status_code == 201
    assert gc.post("/api/viva/sessions", json={"subject_id": os_id, "topic_name": "CPU Scheduling & Round Robin"}, headers=_headers(gc)).status_code == 201

    # Exit cleans up DB row and files
    rex = gc.post("/api/guest/exit", headers=_headers(gc))
    assert rex.status_code == 200
    assert rex.get_json()["exited"] is True
    with app.app_context():
        assert db.session.get(User, gid) is None
    assert not upload_dir.exists()

    # Expiry rejects subsequent session & cleans up workspace
    gc2 = app.test_client()
    g2 = gc2.post("/api/guest/start", headers=_headers(gc2)).get_json()["user"]
    gid2 = g2["id"]
    with app.app_context():
        u2 = db.session.get(User, gid2)
        u2.guest_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    me_res = gc2.get("/api/auth/me")
    assert me_res.status_code == 401
    assert me_res.get_json()["guest_expired"] is True
    with app.app_context():
        assert db.session.get(User, gid2) is None

    # Cleanup failure recovery: simulate unlink failure during cleanup, then recover
    gc3 = app.test_client()
    g3 = gc3.post("/api/guest/start", headers=_headers(gc3)).get_json()["user"]
    gid3 = g3["id"]
    upload_dir3 = Path(app.config["UPLOAD_FOLDER"]) / str(gid3)
    with app.app_context():
        u3 = db.session.get(User, gid3)
        u3.guest_expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
        db.session.commit()

    from app.services import account_privacy_service

    real_del = account_privacy_service._delete_or_quarantine_file
    monkeypatch.setattr(account_privacy_service, "_delete_or_quarantine_file", lambda _p, _r: False)
    with app.app_context():
        cleanup_expired_guests(limit=5)
        assert db.session.get(User, gid3) is None
    journals = list(Path(app.config["UPLOAD_FOLDER"]).glob(f".pending-account-cleanup.{gid3}.*.json"))
    assert len(journals) == 1

    # Restore deletion and verify journal + files are cleaned up
    monkeypatch.setattr(account_privacy_service, "_delete_or_quarantine_file", real_del)
    with app.app_context():
        cleanup_expired_guests(limit=5)
    assert not list(Path(app.config["UPLOAD_FOLDER"]).glob(f".pending-account-cleanup.{gid3}.*.json"))
    assert not upload_dir3.exists()


def test_guest_concurrent_quota_and_rate_limit(app):
    # Rate limit enforcement on /api/guest/start
    app.config["GUEST_START_RATE_LIMIT"] = "2 per minute"
    c1 = app.test_client()
    c2 = app.test_client()
    c3 = app.test_client()
    assert c1.post("/api/guest/start", headers=_headers(c1)).status_code == 201
    assert c2.post("/api/guest/start", headers=_headers(c2)).status_code == 201
    r3 = c3.post("/api/guest/start", headers=_headers(c3))
    assert r3.status_code == 429

    # Concurrent quiz quota enforcement on a single guest session
    c1_subs = c1.get("/api/subjects").get_json()["subjects"]
    sub_id = next(s["id"] for s in c1_subs if s["name"] == "Operating Systems")
    h1 = _headers(c1)

    def _fire():
        tc = app.test_client()
        for cookie in c1._cookies.values():
            tc.set_cookie(cookie.key, cookie.value)
        return tc.post(
            "/api/quizzes/start",
            json={"subject_id": sub_id, "topic_name": "CPU Scheduling & Round Robin", "count": 1},
            headers=h1,
        ).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(lambda _: _fire(), range(5)))
    assert statuses.count(201) <= 3
    assert any(s == 403 for s in statuses)


def test_guest_cli_cleanup_preserves_registered_and_active_guests(app):
    # Registered user with data
    with app.app_context():
        reg = User(name="Reg Keep", email="reg-keep@example.com", password="Password123!", email_verified=True)
        db.session.add(reg)
        db.session.flush()
        reg_sub = Subject(user_id=reg.id, name="Keep Subject")
        db.session.add(reg_sub)
        db.session.commit()
        reg_id = reg.id

    # Active guest
    c_active = app.test_client()
    active_id = c_active.post("/api/guest/start", headers=_headers(c_active)).get_json()["user"]["id"]
    active_dir = Path(app.config["UPLOAD_FOLDER"]) / str(active_id)

    # Expired guest (closed browser without logout after Quiz, Mock Exam, and Viva)
    c_exp = app.test_client()
    exp_id = c_exp.post("/api/guest/start", headers=_headers(c_exp)).get_json()["user"]["id"]
    exp_subs = c_exp.get("/api/subjects").get_json()["subjects"]
    exp_os_id = next(s["id"] for s in exp_subs if s["name"] == "Operating Systems")
    assert c_exp.post("/api/quizzes/start", json={"subject_id": exp_os_id, "topic_name": "CPU Scheduling & Round Robin", "count": 1}, headers=_headers(c_exp)).status_code == 201
    assert c_exp.post("/api/mock-exams/start", json={"subject_id": exp_os_id, "mcq_count": 1, "short_count": 0, "long_count": 0}, headers=_headers(c_exp)).status_code == 201
    assert c_exp.post("/api/viva/sessions", json={"subject_id": exp_os_id, "topic_name": "CPU Scheduling & Round Robin"}, headers=_headers(c_exp)).status_code == 201
    exp_dir = Path(app.config["UPLOAD_FOLDER"]) / str(exp_id)
    with app.app_context():
        u_exp = db.session.get(User, exp_id)
        u_exp.guest_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.session.commit()

    runner = app.test_cli_runner()
    res1 = runner.invoke(args=["cleanup-guests"])
    assert res1.exit_code == 0
    assert "1 expired guest demo session(s)" in res1.output

    # Idempotent second run + cleanup-sessions CLI verification
    res2 = runner.invoke(args=["cleanup-guests"])
    assert res2.exit_code == 0
    assert "0 expired guest demo session(s)" in res2.output
    res3 = runner.invoke(args=["cleanup-sessions"])
    assert res3.exit_code == 0
    assert "0 expired guest(s)" in res3.output

    with app.app_context():
        assert db.session.get(User, exp_id) is None
        assert Subject.query.filter_by(user_id=exp_id).count() == 0
        assert db.session.get(User, active_id) is not None
        assert db.session.get(User, reg_id) is not None
        assert Subject.query.filter_by(user_id=reg_id).count() == 1
    assert not exp_dir.exists()
    assert active_dir.exists()


def test_guest_gemini_global_budget_persists_across_exit_and_concurrent_calls(app, monkeypatch):
    from app.services import gemini_provider

    monkeypatch.setattr(gemini_provider, "is_gemini_configured", lambda: True)
    app.config["GUEST_DAILY_GLOBAL_GEMINI_LIMIT"] = 4

    c1 = app.test_client()
    g1_id = c1.post("/api/guest/start", headers=_headers(c1)).get_json()["user"]["id"]
    assert c1.post("/api/guest/consent", json={"external_ai_consent": True}, headers=_headers(c1)).status_code == 200

    with app.app_context():
        record_usage(g1_id, 20, 30)
        record_usage(g1_id, 20, 30)
        q1 = get_quota_status(g1_id)
        assert q1["used_today"] == 2
        assert q1["global_used_today"] == 2
        assert q1["global_limit"] == 4

    # Exit guest 1 -> global usage must NOT reset
    assert c1.post("/api/guest/exit", headers=_headers(c1)).status_code == 200

    c2 = app.test_client()
    g2_id = c2.post("/api/guest/start", headers=_headers(c2)).get_json()["user"]["id"]
    assert c2.post("/api/guest/consent", json={"external_ai_consent": True}, headers=_headers(c2)).status_code == 200
    with app.app_context():
        q2 = get_quota_status(g2_id)
        assert q2["used_today"] == 0
        assert q2["global_used_today"] == 2
        assert q2["global_remaining_today"] == 2

    # Concurrent calls on g2 against remaining global budget of 2
    from threading import Lock

    gate = Lock()
    granted = []

    def _attempt_gemini():
        with app.app_context():
            with gate:
                ok, _ = can_call_gemini(
                    user_id=g2_id,
                    user_saved_consent=True,
                    use_external_ai=True,
                    external_consent=True,
                )
                if ok:
                    record_usage(g2_id, 10, 10)
                    granted.append(True)
                else:
                    granted.append(False)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: _attempt_gemini(), range(5)))

    assert granted.count(True) == 2
    assert granted.count(False) == 3
