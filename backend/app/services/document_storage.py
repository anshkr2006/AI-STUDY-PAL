"""Private upload path validation and rollback-safe deletion."""

from pathlib import Path
import re
from uuid import uuid4

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument


def document_path(user_id, stored_filename):
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    user_dir = root / str(user_id)
    if not stored_filename or not re.fullmatch(r"[A-Za-z0-9_-]+\.pdf", stored_filename):
        raise ValueError("Invalid stored document path.")
    path = user_dir / stored_filename
    if user_dir.resolve() != user_dir or path.resolve() != path:
        raise ValueError("Invalid stored document path.")
    if path.exists() and not path.is_file():
        raise ValueError("Invalid stored document path.")
    return path


def delete_with_documents(resource, documents, owner_id):
    """Stage files before committing deletion; restore them on database failure."""
    paths = []
    for document in documents:
        if document.user_id != owner_id:
            raise ValueError("Invalid document ownership.")
        paths.append(document_path(owner_id, document.stored_filename))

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
