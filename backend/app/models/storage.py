"""Persistent deferred cloud/local storage deletion queue."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class PendingStorageDeletion(db.Model):
    """Tracks object keys awaiting retryable deletion after DB commit."""

    __tablename__ = "pending_storage_deletions"

    id = db.Column(db.Integer, primary_key=True)
    storage_backend = db.Column(db.String(32), nullable=False, default="s3")
    object_key = db.Column(db.String(512), nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
