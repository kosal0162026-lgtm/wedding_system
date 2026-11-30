import re
import shutil
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import ApiError

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAGIC = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}


def safe_folder(slug: str) -> str:
    return re.sub(r"[^a-z0-9-]", "-", slug.lower()).strip("-")


def wedding_dir(slug: str) -> Path:
    return settings.upload_root_path / "weddings" / safe_folder(slug)


def _media_type(upload: UploadFile) -> str:
    media_type = (upload.content_type or "").lower()
    if media_type not in ALLOWED_TYPES:
        raise ApiError(422, "invalid_media_type", "Only JPG, PNG, and WebP images are supported.")
    return media_type


def _store(data: bytes, media_type: str, folder: Path, filename: str) -> tuple[Path, str, int]:
    """Check the bytes and write them to disk. Shared by the sync and async paths."""
    if len(data) > settings.upload_max_bytes:
        limit_mb = settings.upload_max_bytes // (1024 * 1024)
        raise ApiError(422, "media_too_large", f"Images must be {limit_mb} MB or smaller.")
    if not MAGIC[media_type](data):
        raise ApiError(422, "invalid_image", "The uploaded file is not a valid image.")
    target = (folder / f"{filename}{ALLOWED_TYPES[media_type]}").resolve()
    root = folder.resolve()
    if root not in target.parents:
        raise ApiError(400, "invalid_filename", "Invalid media filename.")
    folder.mkdir(parents=True, exist_ok=True)
    try:
        target.write_bytes(data)
    except OSError:
        target.unlink(missing_ok=True)
        raise
    return target, media_type, len(data)


def save_upload_sync(upload: UploadFile, folder: Path, filename: str) -> tuple[Path, str, int]:
    """Blocking version for plain `def` endpoints, which FastAPI runs in a worker thread.

    Reading and writing the file here no longer freezes the event loop, so other
    requests (autosave, image previews) keep being served during an upload.
    """
    media_type = _media_type(upload)
    data = upload.file.read(settings.upload_max_bytes + 1)
    return _store(data, media_type, folder, filename)


async def save_upload(upload: UploadFile, folder: Path, filename: str) -> tuple[Path, str, int]:
    media_type = _media_type(upload)
    data = await upload.read(settings.upload_max_bytes + 1)
    return _store(data, media_type, folder, filename)


def remove_file(path: Path) -> None:
    path.unlink(missing_ok=True)


def remove_wedding_folder(slug: str) -> None:
    folder = wedding_dir(slug)
    if folder.exists():
        shutil.rmtree(folder)


def move_wedding_folder(old_slug: str, new_slug: str) -> None:
    old = wedding_dir(old_slug)
    new = wedding_dir(new_slug)
    if old == new or not old.exists():
        return
    new.parent.mkdir(parents=True, exist_ok=True)
    if new.exists():
        raise ApiError(409, "media_folder_exists", "The wedding media folder already exists.")
    old.rename(new)
