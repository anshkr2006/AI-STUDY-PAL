"""Server-backed active authentication session management."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

from flask import current_app

from app import db
from app.models.auth_security import AuthSession

ACTIVITY_UPDATE_THROTTLE = timedelta(minutes=5)
DEFAULT_SESSION_LIFETIME = timedelta(days=7)
DEFAULT_REMEMBER_LIFETIME = timedelta(days=30)
CLEANUP_EXPIRED_GRACE = timedelta(days=7)
CLEANUP_REVOKED_GRACE = timedelta(days=30)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_utc(dt: datetime | None) -> str | None:
    norm = _normalize_utc(dt)
    return norm.isoformat() if norm is not None else None


def hash_session_credential(raw_secret: str) -> str:
    """Return a SHA-256 hex digest for a session credential."""
    return hashlib.sha256(str(raw_secret).encode("utf-8")).hexdigest()


def parse_user_agent_summary(user_agent: str | None) -> dict[str, str]:
    """Extract coarse browser, OS, and device category without raw UA or fingerprints."""
    ua = (user_agent or "").strip()
    if not ua:
        return {
            "browser_name": "Unknown browser",
            "os_name": "Unknown OS",
            "device_category": "desktop",
        }

    lower = ua.lower()

    # Browser detection (order matters because Edge/Opera/Chrome include Safari)
    if "edg/" in lower or "edga/" in lower or "edgios/" in lower or "edge/" in lower:
        browser_name = "Edge"
    elif "opr/" in lower or "opera" in lower:
        browser_name = "Opera"
    elif "samsungbrowser/" in lower:
        browser_name = "Samsung Internet"
    elif "firefox/" in lower or "fxios/" in lower:
        browser_name = "Firefox"
    elif "headlesschrome/" in lower or "chrome/" in lower or "crios/" in lower:
        browser_name = "Chrome"
    elif "safari/" in lower:
        browser_name = "Safari"
    elif "curl/" in lower or "python-requests" in lower or "werkzeug" in lower:
        browser_name = "API Client"
    else:
        browser_name = "Unknown browser"

    # OS detection
    if "iphone" in lower or "ipad" in lower or "ipod" in lower:
        os_name = "iOS"
    elif "android" in lower:
        os_name = "Android"
    elif "windows" in lower:
        os_name = "Windows"
    elif "cros" in lower:
        os_name = "ChromeOS"
    elif "mac os x" in lower or "macintosh" in lower:
        os_name = "macOS"
    elif "linux" in lower:
        os_name = "Linux"
    else:
        os_name = "Unknown OS"

    # Device category
    if "ipad" in lower or "tablet" in lower or ("android" in lower and "mobile" not in lower):
        device_category = "tablet"
    elif "mobile" in lower or "iphone" in lower or "ipod" in lower or ("android" in lower and "mobile" in lower):
        device_category = "mobile"
    else:
        device_category = "desktop"

    return {
        "browser_name": browser_name,
        "os_name": os_name,
        "device_category": device_category,
    }


def _default_session_lifetime(is_remembered: bool) -> timedelta:
    if is_remembered:
        configured = current_app.config.get("REMEMBER_COOKIE_DURATION")
        if isinstance(configured, timedelta):
            return configured
        return DEFAULT_REMEMBER_LIFETIME
    configured = current_app.config.get("PERMANENT_SESSION_LIFETIME")
    if isinstance(configured, timedelta):
        return configured
    return DEFAULT_SESSION_LIFETIME


def cleanup_stale_sessions_for_user(user_id: int, *, commit: bool = False) -> int:
    """Delete long-expired or long-revoked session rows for a user."""
    now = _utcnow()
    expired_cutoff = now - CLEANUP_EXPIRED_GRACE
    revoked_cutoff = now - CLEANUP_REVOKED_GRACE

    deleted = (
        AuthSession.query.filter(
            AuthSession.user_id == user_id,
            db.or_(
                AuthSession.expires_at < expired_cutoff,
                db.and_(
                    AuthSession.revoked_at.isnot(None),
                    AuthSession.revoked_at < revoked_cutoff,
                ),
            ),
        ).delete(synchronize_session=False)
    )
    if commit and deleted:
        db.session.commit()
    return int(deleted or 0)


def cleanup_stale_auth_sessions(*, batch_size: int = 500) -> int:
    """Bounded, idempotent cleanup of long-expired or long-revoked sessions across all users."""
    now = _utcnow()
    expired_cutoff = now - CLEANUP_EXPIRED_GRACE
    revoked_cutoff = now - CLEANUP_REVOKED_GRACE

    stale_ids = [
        row_id
        for (row_id,) in (
            db.session.query(AuthSession.id)
            .filter(
                db.or_(
                    AuthSession.expires_at < expired_cutoff,
                    db.and_(
                        AuthSession.revoked_at.isnot(None),
                        AuthSession.revoked_at < revoked_cutoff,
                    ),
                )
            )
            .limit(max(1, int(batch_size)))
            .all()
        )
    ]
    if not stale_ids:
        return 0
    deleted = (
        AuthSession.query.filter(AuthSession.id.in_(stale_ids)).delete(
            synchronize_session=False
        )
    )
    db.session.commit()
    return int(deleted or 0)


def create_auth_session(
    user_id: int,
    *,
    user_agent: str | None = None,
    auth_method: str = "password",
    is_remembered: bool = False,
    lifetime: timedelta | None = None,
) -> tuple[AuthSession, str]:
    """Create and persist a new active AuthSession and return (session, raw_secret)."""
    now = _utcnow()
    summary = parse_user_agent_summary(user_agent)
    raw_secret = secrets.token_urlsafe(32)
    public_id = f"sess_{secrets.token_urlsafe(18)}"
    effective_lifetime = lifetime if lifetime is not None else _default_session_lifetime(is_remembered)

    cleanup_stale_sessions_for_user(user_id, commit=False)

    row = AuthSession(
        public_id=public_id,
        user_id=user_id,
        credential_digest=hash_session_credential(raw_secret),
        browser_name=summary["browser_name"],
        os_name=summary["os_name"],
        device_category=summary["device_category"],
        auth_method=(auth_method or "password")[:32],
        is_remembered=bool(is_remembered),
        created_at=now,
        last_activity_at=now,
        expires_at=now + effective_lifetime,
        revoked_at=None,
        revocation_reason=None,
    )
    db.session.add(row)
    db.session.commit()
    return row, raw_secret


def validate_active_session(
    user_id: int,
    public_id: str | None,
    raw_secret: str | None,
    *,
    touch: bool = True,
) -> AuthSession | None:
    """Validate that a session exists, matches credential_digest, is active, and is unexpired."""
    if not public_id or not raw_secret:
        return None

    row = AuthSession.query.filter_by(public_id=str(public_id), user_id=user_id).first()
    if row is None:
        return None

    expected_digest = hash_session_credential(raw_secret)
    if not hmac.compare_digest(row.credential_digest or "", expected_digest):
        return None

    now = _utcnow()
    if row.revoked_at is not None:
        return None

    expires_at = _normalize_utc(row.expires_at)
    if expires_at is None or expires_at <= now:
        return None

    if touch:
        last_activity = _normalize_utc(row.last_activity_at)
        if last_activity is None or (now - last_activity) >= ACTIVITY_UPDATE_THROTTLE:
            row.last_activity_at = now
            db.session.commit()

    return row


def rotate_current_session_credential(user_id: int, public_id: str | None) -> str | None:
    """Rotate the credential_digest for the active session (e.g., on password change)."""
    if not public_id:
        return None

    row = (
        AuthSession.query.filter_by(public_id=str(public_id), user_id=user_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if row is None or row.revoked_at is not None:
        return None

    raw_secret = secrets.token_urlsafe(32)
    row.credential_digest = hash_session_credential(raw_secret)
    row.last_activity_at = _utcnow()
    db.session.commit()
    return raw_secret


def serialize_auth_session(row: AuthSession, current_public_id: str | None = None) -> dict[str, object]:
    """Serialize safe session metadata for the Devices & Sessions UI."""
    return {
        "id": row.public_id,
        "browser_name": row.browser_name,
        "os_name": row.os_name,
        "device_category": row.device_category,
        "auth_method": row.auth_method,
        "is_remembered": bool(row.is_remembered),
        "is_current": bool(current_public_id and row.public_id == current_public_id),
        "created_at": _iso_utc(row.created_at),
        "last_activity_at": _iso_utc(row.last_activity_at),
        "expires_at": _iso_utc(row.expires_at),
    }


def list_user_sessions(user_id: int, current_public_id: str | None = None) -> list[dict[str, object]]:
    """Return active, non-expired sessions for a user with the current session first."""
    now = _utcnow()
    rows = (
        AuthSession.query.filter(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .order_by(AuthSession.last_activity_at.desc(), AuthSession.created_at.desc())
        .all()
    )
    serialized = [serialize_auth_session(row, current_public_id) for row in rows]
    serialized.sort(key=lambda item: (0 if item["is_current"] else 1))
    return serialized


def revoke_user_session(
    user_id: int,
    public_id: str,
    *,
    current_public_id: str | None = None,
    reason: str = "user_revoked",
    allow_current: bool = False,
) -> tuple[str, AuthSession | None]:
    """Revoke a specific session belonging to user_id safely with row locking."""
    row = (
        AuthSession.query.filter_by(public_id=str(public_id), user_id=user_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if row is None:
        return "not_found", None

    if not allow_current and current_public_id and row.public_id == current_public_id:
        return "cannot_revoke_current", row

    if row.revoked_at is not None:
        return "already_revoked", row

    row.revoked_at = _utcnow()
    row.revocation_reason = (reason or "user_revoked")[:64]
    db.session.commit()
    return "revoked", row


def revoke_other_user_sessions(
    user_id: int,
    current_public_id: str | None,
    *,
    reason: str = "revoke_others",
) -> int:
    """Revoke all active sessions for user_id except current_public_id."""
    now = _utcnow()
    query = AuthSession.query.filter(
        AuthSession.user_id == user_id,
        AuthSession.revoked_at.is_(None),
    )
    if current_public_id:
        query = query.filter(AuthSession.public_id != str(current_public_id))

    rows = query.with_for_update().populate_existing().all()
    for row in rows:
        row.revoked_at = now
        row.revocation_reason = (reason or "revoke_others")[:64]

    if rows:
        db.session.commit()
    return len(rows)


def revoke_all_user_sessions(user_id: int, *, reason: str = "password_reset") -> int:
    """Revoke every active session for user_id."""
    now = _utcnow()
    rows = (
        AuthSession.query.filter(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
        .with_for_update()
        .populate_existing()
        .all()
    )
    for row in rows:
        row.revoked_at = now
        row.revocation_reason = (reason or "password_reset")[:64]

    if rows:
        db.session.commit()
    return len(rows)
