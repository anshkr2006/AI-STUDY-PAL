"""Centralized Gemini quota, consent, and user-isolated caching across AI modules.

Shared by AI Mentor, AI Viva, Quiz Generator, and Smart Revision.
Reuses the existing MentorUsage table (no new migration required).
"""

from __future__ import annotations

import hashlib
import os
import time
from datetime import date, datetime, timedelta, timezone

from app.extensions import db
from app.models.mentor import MentorUsage
from app.services import gemini_provider

DEFAULT_DAILY_USER_LIMIT = 50
DEFAULT_DAILY_GLOBAL_LIMIT = 450
CACHE_TTL_SECONDS = 600

_USER_CACHE: dict[str, tuple[float, object]] = {}


def get_daily_user_limit() -> int:
    try:
        return max(1, int(os.getenv("MENTOR_DAILY_USER_LIMIT", str(DEFAULT_DAILY_USER_LIMIT))))
    except ValueError:
        return DEFAULT_DAILY_USER_LIMIT


def get_daily_global_limit() -> int:
    try:
        return max(1, int(os.getenv("MENTOR_DAILY_GLOBAL_LIMIT", str(DEFAULT_DAILY_GLOBAL_LIMIT))))
    except ValueError:
        return DEFAULT_DAILY_GLOBAL_LIMIT


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _next_utc_reset_iso() -> str:
    tomorrow = _utc_today() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=timezone.utc).isoformat()


def _is_guest(user_id: int) -> bool:
    from app.models.user import User

    user = db.session.get(User, user_id)
    return bool(user and getattr(user, "is_guest", False))


def get_quota_status(user_id: int) -> dict[str, object]:
    """Return shared daily quota status across Mentor, Viva, Quiz, and Revision."""
    from flask import current_app

    today = _utc_today()
    is_guest = _is_guest(user_id)
    global_scope = "guest_global" if is_guest else "global"
    user_row = MentorUsage.query.filter_by(scope="user", user_id=user_id, usage_date=today).first()
    global_row = MentorUsage.query.filter_by(scope=global_scope, user_id=None, usage_date=today).first()

    if is_guest:
        daily_limit = int(current_app.config.get("GUEST_GEMINI_LIMIT", 3))
        global_limit = int(current_app.config.get("GUEST_DAILY_GLOBAL_GEMINI_LIMIT", 100))
    else:
        daily_limit = get_daily_user_limit()
        global_limit = get_daily_global_limit()

    used_today = int(user_row.request_count) if user_row else 0
    global_used = int(global_row.request_count) if global_row else 0

    return {
        "daily_limit": daily_limit,
        "used_today": used_today,
        "remaining_today": max(0, daily_limit - used_today),
        "global_limit": global_limit,
        "global_used_today": global_used,
        "global_remaining_today": max(0, global_limit - global_used),
        "reset_at_utc": _next_utc_reset_iso(),
        "is_guest": is_guest,
    }


def record_usage(user_id: int, input_tokens_est: int = 0, output_tokens_est: int = 0) -> None:
    """Increment both per-user and project-wide daily Gemini request counters."""
    from app.models.user import User

    today = _utc_today()
    locked = db.session.query(User).filter(User.id == user_id).with_for_update().first()
    is_guest = bool(locked and getattr(locked, "is_guest", False))
    global_scope = "guest_global" if is_guest else "global"

    for scope, uid in (("user", user_id), (global_scope, None)):
        row = MentorUsage.query.filter_by(scope=scope, user_id=uid, usage_date=today).first()
        if row is None:
            row = MentorUsage(
                scope=scope,
                user_id=uid,
                usage_date=today,
                request_count=0,
                input_tokens_est=0,
                output_tokens_est=0,
            )
            db.session.add(row)
        row.request_count = int(row.request_count or 0) + 1
        row.input_tokens_est = int(row.input_tokens_est or 0) + max(0, int(input_tokens_est))
        row.output_tokens_est = int(row.output_tokens_est or 0) + max(0, int(output_tokens_est))
    db.session.commit()


def can_call_gemini(
    *,
    user_id: int,
    user_saved_consent: bool,
    use_external_ai: bool = True,
    external_consent: bool = False,
) -> tuple[bool, str | None]:
    """Check strict consent, key presence, and shared daily quota before calling Gemini."""
    if not use_external_ai:
        return False, "Local mode selected."
    if not (external_consent and user_saved_consent):
        return False, "External AI consent is not enabled for this request."
    if not gemini_provider.is_gemini_configured():
        return False, "Gemini API key is not configured on the server."
    quota = get_quota_status(user_id)
    if int(quota["remaining_today"]) <= 0:
        if quota.get("is_guest"):
            return False, f"Guest demo Gemini limit reached ({quota['daily_limit']} requests per demo)."
        return False, f"Daily personal limit reached ({quota['daily_limit']} requests/day)."
    if int(quota["global_remaining_today"]) <= 0:
        return False, "Guest demo global Gemini budget reached." if quota.get("is_guest") else "Project-wide daily free-tier request budget reached."
    return True, None


def get_cached_generation(user_id: int, module: str, source_key: str) -> object | None:
    """User-isolated TTL cache lookup to avoid redundant Gemini API calls."""
    digest = hashlib.sha256(f"{user_id}:{module}:{source_key}".encode("utf-8")).hexdigest()
    entry = _USER_CACHE.get(digest)
    if not entry:
        return None
    ts, value = entry
    if (time.time() - ts) > CACHE_TTL_SECONDS:
        _USER_CACHE.pop(digest, None)
        return None
    return value


def set_cached_generation(user_id: int, module: str, source_key: str, value: object) -> None:
    """Store a generation in the user-isolated TTL cache."""
    digest = hashlib.sha256(f"{user_id}:{module}:{source_key}".encode("utf-8")).hexdigest()
    _USER_CACHE[digest] = (time.time(), value)
    if len(_USER_CACHE) > 256:
        oldest_key = min(_USER_CACHE, key=lambda k: _USER_CACHE[k][0])
        _USER_CACHE.pop(oldest_key, None)
