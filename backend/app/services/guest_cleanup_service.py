"""Isolated guest demo lifecycle cleanup and deferred file recovery."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from app.extensions import db
from app.models.user import User
from app.services.account_privacy_service import (
    purge_user_workspace,
    retry_pending_privacy_deletions,
)


def cleanup_guest_user(user_id: int) -> bool:
    """Safely delete an expired or exited guest user and its temporary storage.

    Strictly verifies ``is_guest is True`` before removing anything so
    registered user accounts can never be affected.
    """
    locked_user = (
        db.session.query(User)
        .populate_existing()
        .filter(User.id == user_id, User.is_guest.is_(True))
        .with_for_update()
        .first()
    )
    if locked_user is None:
        return False

    result = purge_user_workspace(locked_user)
    return bool(result.get("deleted"))


def cleanup_expired_guests(limit: int = 5) -> int:
    """Best-effort cleanup of expired guest demo accounts and pending file deletions."""
    now = datetime.now(timezone.utc)
    cleaned = 0
    try:
        expired_ids = [
            row[0]
            for row in db.session.query(User.id)
            .filter(
                User.is_guest.is_(True),
                User.guest_expires_at.isnot(None),
                User.guest_expires_at <= now,
            )
            .order_by(User.guest_expires_at.asc())
            .limit(max(1, int(limit)))
            .all()
        ]
        for gid in expired_ids:
            try:
                if cleanup_guest_user(gid):
                    cleaned += 1
            except Exception:
                db.session.rollback()
                current_app.logger.exception("Failed cleaning up expired guest user %s", gid)
        retry_pending_privacy_deletions()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Failed querying expired guest users for cleanup")
    return cleaned
