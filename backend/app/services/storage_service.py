"""Unified private storage abstraction supporting local disk and S3-compatible buckets."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import os
from pathlib import Path
import re
from typing import BinaryIO

from flask import current_app
from sqlalchemy import func

from app.extensions import db
from app.models.document import StudyDocument
from app.models.storage import PendingStorageDeletion

_DOC_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+\.pdf$")
_AVATAR_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.webp$")


class StorageError(RuntimeError):
    """Base storage error with safe user-facing message and HTTP status."""

    def __init__(self, message: str, status_code: int = 500, code: str = "storage_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class StorageUnavailableError(StorageError):
    """Raised when the configured storage provider cannot complete an operation."""

    def __init__(self, message: str = "Storage service is temporarily unavailable. Please try again.") -> None:
        super().__init__(message, status_code=503, code="storage_unavailable")


class StorageQuotaError(StorageError):
    """Raised when a user or guest exceeds configured storage quota."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=413, code="storage_quota_exceeded")


def active_storage_backend() -> str:
    """Return normalized active storage backend ('local' or 's3')."""
    backend = str(current_app.config.get("STORAGE_BACKEND") or "local").strip().lower()
    if backend not in ("local", "s3"):
        raise StorageUnavailableError("Unsupported storage backend configuration.")
    return backend


def validate_document_filename(stored_filename: str | None) -> str:
    """Validate stored PDF filename to block traversal and non-PDF keys."""
    if not stored_filename or not isinstance(stored_filename, str):
        raise ValueError("Invalid stored document filename.")
    clean = stored_filename.strip()
    if not _DOC_NAME_RE.fullmatch(clean) or ".." in clean or "/" in clean or "\\" in clean:
        raise ValueError("Invalid stored document filename.")
    return clean


def validate_avatar_filename(filename: str | None) -> str | None:
    """Validate avatar filename to prevent path traversal."""
    if not filename or not isinstance(filename, str):
        return None
    clean = filename.strip()
    if not _AVATAR_NAME_RE.fullmatch(clean) or ".." in clean or "/" in clean or "\\" in clean:
        return None
    return clean


def document_object_key(user_id: int, stored_filename: str) -> str:
    """Return collision-resistant per-user S3 key for a private study document."""
    clean = validate_document_filename(stored_filename)
    return f"users/{int(user_id)}/documents/{clean}"


def avatar_object_key(user_id: int, filename: str) -> str:
    """Return per-user S3 key for a private profile avatar."""
    clean = validate_avatar_filename(filename)
    if not clean:
        raise ValueError("Invalid avatar filename.")
    return f"users/{int(user_id)}/avatars/{clean}"


def local_document_path(user_id: int, stored_filename: str, *, allow_legacy_root: bool = False) -> Path:
    """Resolve local PDF path safely inside UPLOAD_FOLDER (with optional legacy root lookup)."""
    clean = validate_document_filename(stored_filename)
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    user_dir = (root / str(int(user_id))).resolve()
    if user_dir.parent != root:
        raise ValueError("Invalid stored document path.")
    path = (user_dir / clean).resolve()
    if path.parent != user_dir:
        raise ValueError("Invalid stored document path.")
    if path.exists() and not path.is_file():
        raise ValueError("Invalid stored document path.")
    if allow_legacy_root and not path.exists():
        legacy = (root / clean).resolve()
        if legacy.parent == root and legacy.exists() and legacy.is_file():
            return legacy
    return path


def _s3_config() -> tuple[str, str, str, str, str]:
    endpoint = str(current_app.config.get("S3_ENDPOINT_URL") or "").strip()
    bucket = str(current_app.config.get("S3_BUCKET_NAME") or "").strip()
    region = str(current_app.config.get("S3_REGION") or "us-east-1").strip() or "us-east-1"
    access_key = str(current_app.config.get("S3_ACCESS_KEY_ID") or "").strip()
    secret_key = str(current_app.config.get("S3_SECRET_ACCESS_KEY") or "").strip()
    if not bucket or not access_key or not secret_key:
        raise StorageUnavailableError("Cloud object storage is not fully configured.")
    return endpoint, bucket, region, access_key, secret_key


def get_s3_client():
    """Return a configured boto3 S3 client (supports Backblaze B2 & test injection)."""
    injected = current_app.extensions.get("s3_client")
    if injected is not None:
        return injected
    endpoint, _bucket, region, access_key, secret_key = _s3_config()
    try:
        import boto3
        from botocore.config import Config as BotoConfig
    except ImportError as exc:
        raise StorageUnavailableError("Cloud storage SDK is unavailable.") from exc

    addressing_style = (
        str(current_app.config.get("S3_ADDRESSING_STYLE") or "auto").strip().lower()
        or "auto"
    )
    if addressing_style not in ("auto", "virtual", "path"):
        addressing_style = "auto"

    kwargs: dict[str, object] = {
        "service_name": "s3",
        "region_name": region,
        "aws_access_key_id": access_key,
        "aws_secret_access_key": secret_key,
        "config": BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": addressing_style},
            connect_timeout=10,
            read_timeout=30,
            retries={"max_attempts": 2, "mode": "standard"},
        ),
    }
    if endpoint:
        kwargs["endpoint_url"] = endpoint
    return boto3.client(**kwargs)


def _s3_bucket() -> str:
    _, bucket, _, _, _ = _s3_config()
    return bucket


def check_user_storage_quota(user, additional_bytes: int) -> None:
    """Enforce configurable per-user and guest storage limits."""
    is_guest = bool(getattr(user, "is_guest", False))
    limit = int(
        current_app.config.get(
            "GUEST_MAX_STORAGE_BYTES" if is_guest else "MAX_USER_STORAGE_BYTES",
            0,
        )
    )
    if limit <= 0:
        return
    q = db.session.query(func.coalesce(func.sum(StudyDocument.file_size), 0)).filter(
        StudyDocument.user_id == int(user.id)
    )
    if is_guest:
        # Exclude preloaded sample PDFs (~22 KB) so 3x 5 MB personal PDFs fit within the 15 MB guest budget
        q = q.filter(~StudyDocument.stored_filename.startswith("demo_"))
    used = q.scalar() or 0
    if int(used) + int(additional_bytes) > limit:
        limit_mb = round(limit / (1024 * 1024), 1)
        raise StorageQuotaError(
            f"Storage quota exceeded ({limit_mb} MB limit). Delete unused documents to free space."
        )


def store_document_from_local_file(user_id: int, stored_filename: str, source_path: str | Path) -> str:
    """Persist a validated PDF from a local path to the active storage backend."""
    backend = active_storage_backend()
    src = Path(source_path)
    if backend == "local":
        dest = local_document_path(user_id, stored_filename)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.resolve() != dest.resolve():
            os.replace(src, dest)
        return str(dest)

    key = document_object_key(user_id, stored_filename)
    bucket = _s3_bucket()
    client = get_s3_client()
    try:
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        BotoCoreError = Exception
        ClientError = Exception
    try:
        with src.open("rb") as fh:
            client.upload_fileobj(
                fh,
                bucket,
                key,
                ExtraArgs={"ContentType": "application/pdf"},
            )
        return key
    except (BotoCoreError, ClientError, OSError) as exc:
        current_app.logger.warning("S3 upload failed for key %s: %s", key, type(exc).__name__)
        raise StorageUnavailableError("Unable to store document in cloud storage.") from exc


def open_document_stream(user_id: int, stored_filename: str) -> tuple[BinaryIO, int | None]:
    """Open an owned PDF stream (caller must close) and return (stream, content_length)."""
    backend = active_storage_backend()
    if backend == "local":
        path = local_document_path(user_id, stored_filename, allow_legacy_root=True)
        if not path.is_file():
            raise FileNotFoundError("Stored PDF file is missing.")
        return path.open("rb"), path.stat().st_size

    key = document_object_key(user_id, stored_filename)
    bucket = _s3_bucket()
    client = get_s3_client()
    try:
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        BotoCoreError = Exception
        ClientError = Exception
    try:
        resp = client.get_object(Bucket=bucket, Key=key)
        return resp["Body"], resp.get("ContentLength")
    except ClientError as exc:
        code = str((getattr(exc, "response", {}) or {}).get("Error", {}).get("Code") or "")
        if code in ("NoSuchKey", "404", "NotFound"):
            raise FileNotFoundError("Stored PDF file is missing in cloud storage.") from exc
        current_app.logger.warning("S3 get_object failed for key %s: %s", key, code or type(exc).__name__)
        raise StorageUnavailableError("Unable to retrieve document from cloud storage.") from exc
    except BotoCoreError as exc:
        current_app.logger.warning("S3 get_object error for key %s: %s", key, type(exc).__name__)
        raise StorageUnavailableError("Unable to retrieve document from cloud storage.") from exc


def document_exists(user_id: int, stored_filename: str) -> bool:
    """Return True if the document exists in the active backend."""
    backend = active_storage_backend()
    if backend == "local":
        try:
            path = local_document_path(user_id, stored_filename, allow_legacy_root=True)
            return path.is_file()
        except ValueError:
            return False
    key = document_object_key(user_id, stored_filename)
    bucket = _s3_bucket()
    client = get_s3_client()
    try:
        client.head_object(Bucket=bucket, Key=key)
        return True
    except Exception:
        return False


def _delete_s3_key(key: str) -> None:
    """Delete an S3 object (and all versions if S3_DELETE_ALL_VERSIONS=true)."""
    bucket = _s3_bucket()
    client = get_s3_client()
    delete_versions = bool(current_app.config.get("S3_DELETE_ALL_VERSIONS", False))
    if delete_versions and hasattr(client, "list_object_versions"):
        resp = client.list_object_versions(Bucket=bucket, Prefix=key)
        objs = []
        for entry in (resp.get("Versions") or []) + (resp.get("DeleteMarkers") or []):
            if entry.get("Key") == key and entry.get("VersionId"):
                objs.append({"Key": key, "VersionId": entry["VersionId"]})
        if objs:
            client.delete_objects(Bucket=bucket, Delete={"Objects": objs, "Quiet": True})
            return
    client.delete_object(Bucket=bucket, Key=key)


def enqueue_pending_storage_deletion(backend_name: str, object_key: str, error_message: str = "") -> None:
    """Persist a failed object deletion for restart-safe background cleanup."""
    row = PendingStorageDeletion(
        storage_backend=backend_name[:32],
        object_key=object_key[:512],
        attempts=1,
        last_error=(error_message or "")[:500] or None,
    )
    db.session.add(row)
    db.session.commit()


def delete_object_or_defer(backend_name: str, object_key: str) -> bool:
    """Delete an S3 object immediately or persist a PendingStorageDeletion row on failure.

    Returns True if deletion remains pending.
    """
    if backend_name != "s3":
        return False
    try:
        _delete_s3_key(object_key)
        return False
    except Exception as exc:
        current_app.logger.warning("Deferring S3 deletion for %s: %s", object_key, type(exc).__name__)
        try:
            enqueue_pending_storage_deletion("s3", object_key, type(exc).__name__)
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Failed recording pending S3 deletion for %s", object_key)
        return True


def retry_pending_storage_deletions(limit: int = 200) -> int:
    """Retry persisted cloud storage deletions (survives container restarts)."""
    if active_storage_backend() != "s3":
        return 0
    rows = (
        PendingStorageDeletion.query.filter_by(storage_backend="s3")
        .order_by(PendingStorageDeletion.created_at.asc())
        .limit(max(1, int(limit)))
        .all()
    )
    removed = 0
    for row in rows:
        try:
            _delete_s3_key(row.object_key)
            db.session.delete(row)
            db.session.commit()
            removed += 1
        except Exception as exc:
            db.session.rollback()
            try:
                row.attempts = int(row.attempts or 0) + 1
                row.last_error = type(exc).__name__[:500]
                row.updated_at = datetime.now(timezone.utc)
                db.session.commit()
            except Exception:
                db.session.rollback()
    return removed


def save_avatar_bytes(user_id: int, filename: str, webp_bytes: bytes) -> None:
    """Save validated WebP avatar bytes to local disk or private S3 bucket."""
    backend = active_storage_backend()
    if backend == "local":
        folder = str(current_app.config.get("AVATAR_UPLOAD_FOLDER") or "").strip()
        if not folder:
            raise RuntimeError("AVATAR_UPLOAD_FOLDER is not configured.")
        root = Path(folder).resolve()
        root.mkdir(parents=True, exist_ok=True)
        clean = validate_avatar_filename(filename)
        if not clean:
            raise ValueError("Invalid avatar filename.")
        target = (root / clean).resolve()
        if target.parent != root:
            raise ValueError("Invalid avatar path.")
        target.write_bytes(webp_bytes)
        return

    key = avatar_object_key(user_id, filename)
    bucket = _s3_bucket()
    client = get_s3_client()
    try:
        client.upload_fileobj(
            BytesIO(webp_bytes),
            bucket,
            key,
            ExtraArgs={"ContentType": "image/webp"},
        )
    except Exception as exc:
        current_app.logger.warning("S3 avatar upload failed for %s: %s", key, type(exc).__name__)
        raise StorageUnavailableError("Unable to store profile photo in cloud storage.") from exc


def get_avatar_bytes(user_id: int, filename: str) -> bytes | None:
    """Retrieve avatar WebP bytes from local disk or private S3 bucket."""
    clean = validate_avatar_filename(filename)
    if not clean:
        return None
    backend = active_storage_backend()
    if backend == "local":
        folder = str(current_app.config.get("AVATAR_UPLOAD_FOLDER") or "").strip()
        if not folder:
            return None
        root = Path(folder).resolve()
        candidate = (root / clean).resolve()
        if candidate.parent != root or not candidate.is_file():
            return None
        return candidate.read_bytes()

    key = avatar_object_key(user_id, clean)
    bucket = _s3_bucket()
    client = get_s3_client()
    try:
        resp = client.get_object(Bucket=bucket, Key=key)
        body = resp["Body"]
        try:
            return body.read()
        finally:
            body.close()
    except Exception:
        return None


def delete_avatar_object(user_id: int, filename: str | None, *, defer_on_error: bool = True) -> None:
    """Remove an avatar from local disk or private S3 bucket."""
    clean = validate_avatar_filename(filename)
    if not clean:
        return
    backend = active_storage_backend()
    if backend == "local":
        folder = str(current_app.config.get("AVATAR_UPLOAD_FOLDER") or "").strip()
        if not folder:
            return
        root = Path(folder).resolve()
        candidate = (root / clean).resolve()
        if candidate.parent == root and candidate.is_file():
            try:
                candidate.unlink()
            except OSError:
                pass
        return

    key = avatar_object_key(user_id, clean)
    if defer_on_error:
        delete_object_or_defer("s3", key)
    else:
        try:
            _delete_s3_key(key)
        except Exception:
            pass
