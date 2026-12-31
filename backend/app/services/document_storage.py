"""Private upload path validation and rollback-safe deletion."""

from pathlib import Path
import re
from uuid import uuid4

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.services.storage_service import (
    active_storage_backend,
    delete_object_or_defer,
    document_object_key,
    local_document_path,
    retry_pending_storage_deletions,
)


def document_path(user_id, stored_filename):
    return local_document_path(user_id, stored_filename)


def delete_with_documents(resource, documents, owner_id):
    """Stage files before committing deletion (local) or delete/defer post-commit (S3)."""
    for document in documents:
        if document.user_id != owner_id:
            raise ValueError("Invalid document ownership.")

    if active_storage_backend() == "s3":
        keys = [document_object_key(owner_id, d.stored_filename) for d in documents]
        try:
            db.session.delete(resource)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise
        cleanup_pending = False
        for key in keys:
            if delete_object_or_defer("s3", key):
                cleanup_pending = True
        return cleanup_pending

    paths = [document_path(owner_id, document.stored_filename) for document in documents]

    staged = []
    try:
        for path in paths:
            if path.exists():
                temporary = path.with_name(f".{path.name}.{uuid4().hex}.pending-delete")
                path.rename(temporary)
                staged.append((path, temporary))
        db.session.delete(resource)
        db.session.commit()
    except (SQLAlchemyError, OSError):
        db.session.rollback()
        for path, temporary in reversed(staged):
            try:
                temporary.rename(path)
            except OSError:
                current_app.logger.exception("Could not restore staged private upload.")
        raise

    cleanup_pending = False
    for _, temporary in staged:
        try:
            temporary.unlink()
        except OSError:
            cleanup_pending = True
            current_app.logger.exception("Private upload deletion needs cleanup; staged file retained.")
    return cleanup_pending


def retry_pending_deletions(owner_id):
    """Retry only previously staged files whose document rows were committed away."""
    if active_storage_backend() == "s3":
        try:
            retry_pending_storage_deletions()
        except Exception:
            current_app.logger.exception("Could not retry pending S3 deletions.")
        return

    try:
        directory = document_path(owner_id, "placeholder.pdf").parent
        if not directory.exists():
            return
        staged_files = list(directory.glob(".*.pending-delete"))
    except (ValueError, OSError):
        current_app.logger.exception("Could not inspect pending private-upload deletions.")
        return

    for staged in staged_files:
        match = re.fullmatch(r"\.([A-Za-z0-9_-]+\.pdf)\.[a-f0-9]{32}\.pending-delete", staged.name)
        if not match or staged.is_symlink() or not staged.is_file():
            continue
        if StudyDocument.query.filter_by(user_id=owner_id, stored_filename=match[1]).first():
            # A deletion may be in flight or its rollback may require recovery.
            continue
        try:
            staged.unlink(missing_ok=True)
        except OSError:
            current_app.logger.exception("Private upload cleanup remains pending.")
