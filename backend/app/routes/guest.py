"""Guest Demo lifecycle routes (start, status, consent, exit)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from flask import Blueprint, current_app, g, jsonify, request, session
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db, limiter
from app.models.user import User
from app.routes.auth import _serialize_user
from app.services.guest_cleanup_service import cleanup_expired_guests, cleanup_guest_user
from app.services.guest_seed_service import seed_guest_workspace
from app.services.guest_service import get_guest_status
from app.services.session_service import create_auth_session, revoke_user_session

guest_bp = Blueprint("guest", __name__)


def _guest_start_rate_limit() -> str:
    return str(current_app.config.get("GUEST_START_RATE_LIMIT", "10 per hour; 4 per minute"))


@guest_bp.post("/start")
@limiter.limit(_guest_start_rate_limit)
def start_guest_demo():
    """Create (or resume idempotently) an isolated 60-minute Guest Demo session."""
    if current_user.is_authenticated:
        if getattr(current_user, "is_guest", False):
            return (
                jsonify(
                    {
                        "user": _serialize_user(current_user),
                        "guest": get_guest_status(current_user),
                        "resumed": True,
                    }
                ),
                200,
            )
        return (
            jsonify(
                {
                    "error": "Sign out of your registered account before starting a Guest Demo.",
                    "code": "REGISTERED_SESSION_ACTIVE",
                }
            ),
            409,
        )

    cleanup_expired_guests(limit=5)

    ttl_minutes = max(1, int(current_app.config.get("GUEST_SESSION_TTL_MINUTES", 60)))
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)

    guest_user = User(
        name="Guest Explorer",
        email=f"guest-{uuid4().hex}@guest.local",
        password=None,
        email_verified=False,
        verification_required=False,
        is_guest=True,
        guest_expires_at=expires_at,
    )
    guest_user.external_ai_consent = False
    db.session.add(guest_user)
    db.session.flush()

    seed_guest_workspace(guest_user)

    auth_sess, secret = create_auth_session(
        guest_user.id,
        user_agent=request.headers.get("User-Agent"),
        auth_method="guest_demo",
        is_remembered=False,
        lifetime=timedelta(minutes=ttl_minutes),
    )
    db.session.commit()

    csrf_token = session.get("csrf_token")
    session.clear()
    if csrf_token:
        session["csrf_token"] = csrf_token
    session["auth_sid"] = auth_sess.public_id
    session["auth_secret"] = secret
    session.permanent = False
    g.current_auth_session_id = auth_sess.public_id
    g.current_auth_session_secret = secret
    login_user(guest_user, remember=False)

    return (
        jsonify(
            {
                "user": _serialize_user(guest_user),
                "guest": get_guest_status(guest_user),
                "resumed": False,
            }
        ),
        201,
    )


@guest_bp.get("/status")
@login_required
def guest_status():
    """Return active Guest Demo limits, usage, and remaining lifetime."""
    if not getattr(current_user, "is_guest", False):
        return jsonify({"is_guest": False}), 200
    return jsonify(get_guest_status(current_user)), 200


@guest_bp.post("/consent")
@login_required
def guest_consent():
    """Explicitly opt in or out of optional Gemini AI for the active Guest Demo."""
    if not getattr(current_user, "is_guest", False):
        return jsonify({"error": "Guest session required."}), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data.get("external_ai_consent"), bool):
        return jsonify({"error": "external_ai_consent must be a boolean."}), 400
    current_user.external_ai_consent = data["external_ai_consent"]
    db.session.commit()
    return jsonify({"user": _serialize_user(current_user), "guest": get_guest_status(current_user)}), 200


@guest_bp.post("/exit")
@login_required
def exit_guest_demo():
    """Exit the Guest Demo, revoke session credentials, and delete temporary workspace data."""
    if not getattr(current_user, "is_guest", False):
        return jsonify({"error": "Only guest demo sessions can be exited here."}), 400

    guest_id = current_user.id
    auth_sid = getattr(g, "current_auth_session_id", None) or session.get("auth_sid")
    if auth_sid:
        revoke_user_session(guest_id, auth_sid, reason="guest_exit", allow_current=True)
        db.session.commit()

    csrf_token = session.get("csrf_token")
    logout_user()
    session.clear()
    if csrf_token:
        session["csrf_token"] = csrf_token
    cleaned = cleanup_guest_user(guest_id)
    return jsonify({"exited": True, "cleaned": cleaned}), 200
