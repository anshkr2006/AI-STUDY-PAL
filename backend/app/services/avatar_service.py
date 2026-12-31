"""Secure server-side profile avatar validation, EXIF stripping, cropping, and storage."""

from __future__ import annotations

from io import BytesIO
import os
from pathlib import Path
import secrets

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.storage_service import (
    StorageUnavailableError,
    delete_avatar_object,
    save_avatar_bytes,
)

ALLOWED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
MAX_IMAGE_PIXELS = 25_000_000
TARGET_AVATAR_SIZE = 512


class AvatarValidationError(ValueError):
    """Raised when an uploaded avatar fails validation or size constraints."""


def get_avatar_dir() -> Path:
    """Return the dedicated avatar directory outside public static directories."""
    folder = str(current_app.config.get("AVATAR_UPLOAD_FOLDER") or "").strip()
    if not folder:
        raise RuntimeError("AVATAR_UPLOAD_FOLDER is not configured.")
    path = Path(folder).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_avatar_path(filename: str | None) -> Path | None:
    """Safely resolve a stored avatar filename inside AVATAR_UPLOAD_FOLDER."""
    if not filename or not isinstance(filename, str):
        return None
    clean = os.path.basename(filename.strip())
    if not clean or clean != filename.strip() or ".." in clean:
        return None
    root = get_avatar_dir()
    candidate = (root / clean).resolve()
    if candidate.parent != root:
        return None
    return candidate


def delete_avatar_file(filename: str | None, *, user_id: int = 0) -> None:
    """Best-effort removal of an old avatar file from active storage."""
    delete_avatar_object(user_id, filename)


def process_and_save_avatar(
    raw_bytes: bytes,
    *,
    crop_x: float | None = None,
    crop_y: float | None = None,
    crop_size: float | None = None,
    user_id: int = 0,
) -> str:
    """Validate, EXIF-orient, strip metadata, crop, resize (<=512px), and save a WebP avatar."""
    max_bytes = int(current_app.config.get("MAX_AVATAR_BYTES", 5 * 1024 * 1024))
    if not raw_bytes:
        raise AvatarValidationError("Please choose an image file to upload.")
    if len(raw_bytes) > max_bytes:
        raise AvatarValidationError("Profile photo must be 5 MB or smaller.")

    head = raw_bytes[:512].lstrip().lower()
    if head.startswith(b"<svg") or b"<svg" in head or head.startswith(b"<?xml") or head.startswith(b"mz") or head.startswith(b"\x7felf"):
        raise AvatarValidationError("Unsupported file type. Upload a JPEG, PNG, or WebP image.")

    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(BytesIO(raw_bytes)) as probe:
            img_format = (probe.format or "").upper()
            if img_format not in ALLOWED_IMAGE_FORMATS:
                raise AvatarValidationError("Only JPEG, PNG, and WebP images are supported.")
            probe.verify()

        with Image.open(BytesIO(raw_bytes)) as img:
            oriented = ImageOps.exif_transpose(img)
            rgb_or_rgba = oriented.convert("RGBA" if oriented.mode in {"RGBA", "LA", "P"} else "RGB")

            w, h = rgb_or_rgba.size
            if w < 16 or h < 16:
                raise AvatarValidationError("Image is too small. Minimum size is 16x16 pixels.")

            side_min = min(w, h)
            if (
                crop_x is not None
                and crop_y is not None
                and crop_size is not None
                and 0.05 <= crop_size <= 1.0
            ):
                box_side = max(16, int(round(side_min * crop_size)))
                max_x = max(0, w - box_side)
                max_y = max(0, h - box_side)
                left = min(max(0, int(round(crop_x * w))), max_x)
                top = min(max(0, int(round(crop_y * h))), max_y)
                cropped = rgb_or_rgba.crop((left, top, left + box_side, top + box_side))
            else:
                left = (w - side_min) // 2
                top = (h - side_min) // 2
                cropped = rgb_or_rgba.crop((left, top, left + side_min, top + side_min))

            final_size = min(TARGET_AVATAR_SIZE, cropped.size[0])
            resized = cropped.resize((final_size, final_size), Image.Resampling.LANCZOS)

            # Save as clean WebP with no EXIF/location metadata
            filename = f"avatar_{secrets.token_hex(16)}.webp"
            out_buf = BytesIO()
            resized.save(out_buf, format="WEBP", quality=88, method=4)
            save_avatar_bytes(user_id, filename, out_buf.getvalue())
            return filename
    except (AvatarValidationError, StorageUnavailableError):
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise AvatarValidationError("Unable to process image. Please choose a valid JPEG, PNG, or WebP photo.") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max
