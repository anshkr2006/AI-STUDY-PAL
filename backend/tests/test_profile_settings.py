"""Tests for Phase 8H.4 Profile & Account Settings endpoints and services."""

from io import BytesIO
from pathlib import Path
import pytest
from PIL import Image

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.auth_security import ExternalAuthIdentity
from app.models.user import User
from app.services.email_service import get_memory_outbox


def _make_test_image_bytes(fmt="PNG", size=(400, 300), color=(30, 100, 220)) -> BytesIO:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    buf.seek(0)
    return buf


@pytest.fixture()
def app_ctx(tmp_path):
    avatar_dir = tmp_path / "avatars"

    class ProfileTestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-profile-secret-key-at-least-32-chars"
        AUTH_OTP_HMAC_SECRET = "test-profile-hmac-secret-at-least-32-chars"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False
        AVATAR_UPLOAD_FOLDER = str(avatar_dir)
        MAX_AVATAR_BYTES = 5 * 1024 * 1024
        MAIL_TRANSPORT = "memory"

    app = create_app(ProfileTestConfig)
    with app.app_context():
        db.create_all()
        user = User(
            name="Ansh Kumar",
            email="ansh@example.test",
            email_verified=True,
            verification_required=True,
        )
        user.set_password("StrongPass123!")
        db.session.add(user)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_ctx):
    return app_ctx.test_client()


def _csrf_headers(client) -> dict[str, str]:
    res = client.get("/api/auth/csrf-token")
    assert res.status_code == 200
    return {"X-CSRFToken": res.get_json()["csrf_token"]}


def _login(client, email="ansh@example.test", password="StrongPass123!"):
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200
    return res.get_json()["user"]


def test_profile_get_and_unicode_name_update(client):
    _login(client)

    res = client.get("/api/auth/profile")
    assert res.status_code == 200
    assert res.get_json()["user"]["name"] == "Ansh Kumar"

    # Update with Unicode name and surrounding whitespace
    res = client.patch(
        "/api/auth/profile",
        json={"name": "  José Álvarez-Müller  "},
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200
    assert res.get_json()["user"]["name"] == "José Álvarez-Müller"

    # Invalid names rejected
    for bad_name in ["", "A", "   ", "Bad\nName"]:
        bad = client.patch(
            "/api/auth/profile",
            json={"name": bad_name},
            headers=_csrf_headers(client),
        )
        assert bad.status_code == 400


def test_profile_requires_csrf_and_auth(client):
    # Unauthenticated rejected
    assert client.get("/api/auth/profile").status_code == 401

    _login(client)
    # Missing CSRF rejected
    res = client.patch("/api/auth/profile", json={"name": "No Csrf"})
    assert res.status_code == 400


def test_avatar_upload_crop_serve_and_remove(app_ctx, client):
    user = _login(client)
    avatar_dir = Path(app_ctx.config["AVATAR_UPLOAD_FOLDER"])

    # Upload JPEG with crop
    img_buf = _make_test_image_bytes(fmt="JPEG", size=(800, 600))
    res = client.post(
        "/api/auth/avatar",
        data={
            "avatar": (img_buf, "photo.jpg"),
            "crop_x": "100",
            "crop_y": "50",
            "crop_size": "400",
        },
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200
    updated_user = res.get_json()["user"]
    assert updated_user["avatar_url"].startswith(f"/api/auth/avatar/{user['id']}?v=")

    # Verify stored as WebP <= 512x512 with random filename
    files = list(avatar_dir.glob("avatar_*.webp"))
    assert len(files) == 1
    with Image.open(files[0]) as saved:
        assert saved.format == "WEBP"
        assert saved.width <= 512 and saved.height <= 512

    # Serve avatar
    serve_res = client.get(updated_user["avatar_url"])
    assert serve_res.status_code == 200
    assert serve_res.mimetype == "image/webp"
    serve_res.close()

    # Cross-user / nonexistent user avatar returns 404
    assert client.get("/api/auth/avatar/999999").status_code == 404

    # Replace with PNG removes old file
    first_file = files[0]
    png_buf = _make_test_image_bytes(fmt="PNG", size=(300, 300))
    res2 = client.post(
        "/api/auth/avatar",
        data={"avatar": (png_buf, "second.png")},
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert res2.status_code == 200
    assert not first_file.exists()
    assert len(list(avatar_dir.glob("avatar_*.webp"))) == 1

    # Delete avatar clears DB and removes file
    del_res = client.delete("/api/auth/avatar", headers=_csrf_headers(client))
    assert del_res.status_code == 200
    assert del_res.get_json()["user"]["avatar_url"] is None
    assert len(list(avatar_dir.glob("avatar_*.webp"))) == 0


def test_avatar_rejects_svg_and_oversized_payload(client):
    _login(client)

    svg_buf = BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
    res = client.post(
        "/api/auth/avatar",
        data={"avatar": (svg_buf, "evil.svg")},
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert res.status_code == 400

    big_buf = BytesIO(b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 100))
    res2 = client.post(
        "/api/auth/avatar",
        data={"avatar": (big_buf, "huge.jpg")},
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert res2.status_code in (400, 413)


def test_existing_email_otp_verification_flow(app_ctx, client):
    with app_ctx.app_context():
        user = User.query.filter_by(email="ansh@example.test").first()
        user.email_verified = False
        user.verification_required = False
        db.session.commit()
    _login(client)

    send_res = client.post("/api/auth/verify-existing-email/send", headers=_csrf_headers(client))
    assert send_res.status_code == 202
    assert send_res.get_json()["resend_available_in"] >= 1

    # Extract OTP from memory outbox
    with app_ctx.app_context():
        messages = get_memory_outbox().get_messages()
    assert len(messages) >= 1
    import re
    match = re.search(r"\b(\d{6})\b", messages[-1].text_body)
    assert match is not None
    code = match.group(1)

    # Wrong OTP fails
    bad_res = client.post(
        "/api/auth/verify-existing-email/confirm",
        json={"otp": "000000" if code != "000000" else "111111"},
        headers=_csrf_headers(client),
    )
    assert bad_res.status_code == 400

    # Valid OTP marks email_verified=True
    ok_res = client.post(
        "/api/auth/verify-existing-email/confirm",
        json={"otp": code},
        headers=_csrf_headers(client),
    )
    assert ok_res.status_code == 200
    assert ok_res.get_json()["user"]["email_verified"] is True


def test_change_password_revokes_other_sessions_and_set_password_for_google_only(app_ctx, client):
    # Browser 1 & Browser 2 both log in
    _login(client)
    client2 = app_ctx.test_client()
    _login(client2)
    assert client2.get("/api/auth/me").status_code == 200

    # Browser 1 changes password
    chg = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "StrongPass123!",
            "new_password": "NewerStrongPass456!",
            "confirm_password": "NewerStrongPass456!",
        },
        headers=_csrf_headers(client),
    )
    assert chg.status_code == 200

    # Browser 1 stays authenticated; Browser 2 is revoked
    assert client.get("/api/auth/me").status_code == 200
    assert client2.get("/api/auth/me").status_code == 401

    # Google-only user (password_hash=None) can set password without current_password
    from app.services.session_service import create_auth_session

    with app_ctx.app_context():
        g_user = User(
            name="Google Only",
            email="gonly@example.test",
            email_verified=True,
            verification_required=True,
            password=None,
        )
        db.session.add(g_user)
        db.session.flush()
        db.session.add(
            ExternalAuthIdentity(
                user_id=g_user.id,
                provider="google",
                provider_subject="google-sub-123",
                provider_email="gonly@example.test",
            )
        )
        db.session.commit()
        g_id = g_user.id
        g_sess, g_secret = create_auth_session(g_id, auth_method="google")
        g_sid = g_sess.public_id

    g_client = app_ctx.test_client()
    with g_client.session_transaction() as sess:
        sess["_user_id"] = f"{g_id}:1"
        sess["auth_sid"] = g_sid
        sess["auth_secret"] = g_secret

    # Session alone CANNOT authorize setting a local password for a Google-only user
    unverified_res = g_client.post(
        "/api/auth/change-password",
        json={
            "current_password": "",
            "new_password": "BrandNewPassword789!",
            "confirm_password": "BrandNewPassword789!",
        },
        headers=_csrf_headers(g_client),
    )
    assert unverified_res.status_code == 403
    assert unverified_res.get_json()["code"] == "fresh_verification_required"

    # Send fresh set-password OTP and verify
    send_otp_res = g_client.post(
        "/api/auth/set-password/send-otp",
        headers=_csrf_headers(g_client),
    )
    assert send_otp_res.status_code == 202

    with app_ctx.app_context():
        messages = get_memory_outbox().get_messages("gonly@example.test")
    import re
    otp_code = re.search(r"\b(\d{6})\b", messages[-1].text_body).group(1)

    # Cross-purpose check: set-password OTP cannot be used for existing-email verification
    cross_res = g_client.post(
        "/api/auth/verify-existing-email/confirm",
        json={"otp": otp_code},
        headers=_csrf_headers(g_client),
    )
    assert cross_res.status_code == 400

    set_res = g_client.post(
        "/api/auth/change-password",
        json={
            "current_password": "",
            "new_password": "BrandNewPassword789!",
            "confirm_password": "BrandNewPassword789!",
            "otp": otp_code,
        },
        headers=_csrf_headers(g_client),
    )
    assert set_res.status_code == 200
    assert set_res.get_json()["user"]["has_password"] is True


def test_avatar_exif_orientation_metadata_strip_and_failed_upload_preservation(app_ctx, client):
    _login(client)
    avatar_dir = Path(app_ctx.config["AVATAR_UPLOAD_FOLDER"])

    # Create a 60x40 JPEG with EXIF Orientation=6 (90 deg CW -> should become 40x60 -> square cropped 40x40)
    # and GPS/Software EXIF tags that must be stripped
    exif = Image.Exif()
    exif[274] = 6  # Orientation
    exif[305] = "SecretCameraFirmware"  # Software
    buf = BytesIO()
    Image.new("RGB", (60, 40), color=(10, 150, 200)).save(buf, format="JPEG", exif=exif.tobytes())
    buf.seek(0)

    res = client.post(
        "/api/auth/avatar",
        data={"avatar": (buf, "oriented.jpg")},
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert res.status_code == 200
    files = list(avatar_dir.glob("avatar_*.webp"))
    assert len(files) == 1
    with Image.open(files[0]) as saved:
        assert saved.size == (40, 40)
        assert not saved.getexif()

    # Failed upload (corrupt PNG) must preserve existing avatar file & URL
    bad_res = client.post(
        "/api/auth/avatar",
        data={"avatar": (BytesIO(b"\x89PNG\r\n\x1a\ncorrupt"), "bad.png")},
        content_type="multipart/form-data",
        headers=_csrf_headers(client),
    )
    assert bad_res.status_code == 400
    assert files[0].exists()
    me_res = client.get("/api/auth/profile")
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["avatar_url"] == res.get_json()["user"]["avatar_url"]


def test_google_disconnect_protects_last_login_method(app_ctx, client):
    with app_ctx.app_context():
        user = User.query.filter_by(email="ansh@example.test").first()
        db.session.add(
            ExternalAuthIdentity(
                user_id=user.id,
                provider="google",
                provider_subject="sub-abc",
                provider_email="ansh@example.test",
            )
        )
        db.session.commit()

    _login(client)
    # Wrong password rejected
    bad = client.post(
        "/api/auth/google/disconnect",
        json={"password": "WrongPassword1!", "consent": True},
        headers=_csrf_headers(client),
    )
    assert bad.status_code == 401

    # Valid password + consent succeeds
    ok = client.post(
        "/api/auth/google/disconnect",
        json={"password": "StrongPass123!", "consent": True},
        headers=_csrf_headers(client),
    )
    assert ok.status_code == 200
    assert ok.get_json()["user"]["google_connected"] is False

    # Re-add Google identity and remove password_hash -> cannot disconnect last login method
    with app_ctx.app_context():
        user = User.query.filter_by(email="ansh@example.test").first()
        user.password_hash = None
        db.session.add(
            ExternalAuthIdentity(
                user_id=user.id,
                provider="google",
                provider_subject="sub-xyz",
                provider_email="ansh@example.test",
            )
        )
        db.session.commit()

    blocked = client.post(
        "/api/auth/google/disconnect",
        json={"password": "anything", "consent": True},
        headers=_csrf_headers(client),
    )
    assert blocked.status_code == 400
