import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ApiError
from app.models import MediaAsset, Wedding
from app.services.storage import remove_file, safe_folder, wedding_dir

logger = logging.getLogger(__name__)

# How many files each role may hold. Keep the frontend's MEDIA_LIMITS in step with this.
MEDIA_LIMITS = {"cover": 1, "gallery": 10, "gift_qr": 6}


def public_url(slug: str, filename: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/api/v1/media/weddings/{safe_folder(slug)}/{filename}"


def admin_url(wedding_id: uuid.UUID, asset_id: uuid.UUID, filename: str) -> str:
    # A replacement keeps its ID; change the URL so mounted image previews reload.
    return f"/api/v1/admin/weddings/{wedding_id}/media/{asset_id}/file?v={filename}"


def list_assets(db: Session, wedding: Wedding) -> list[MediaAsset]:
    return list(db.scalars(select(MediaAsset).where(MediaAsset.wedding_id == wedding.id).order_by(MediaAsset.role, MediaAsset.sort_order)).all())


def next_order(db: Session, wedding_id: uuid.UUID, role: str) -> int:
    return len(db.scalars(select(MediaAsset).where(MediaAsset.wedding_id == wedding_id, MediaAsset.role == role)).all()) + 1


def asset_path(wedding: Wedding, asset: MediaAsset) -> Path:
    root = wedding_dir(wedding.slug).resolve()
    path = (root / asset.filename).resolve()
    if root not in path.parents:
        raise ApiError(400, "invalid_media_path", "Invalid media path.")
    return path


def sync_content(wedding: Wedding, assets: list[MediaAsset]) -> None:
    content = dict(wedding.content or {})
    cover = next((a for a in assets if a.role == "cover"), None)
    gallery = sorted((a for a in assets if a.role == "gallery"), key=lambda a: a.sort_order)
    gift_qr = sorted((a for a in assets if a.role == "gift_qr"), key=lambda a: a.sort_order)
    content["hero_photo"] = public_url(wedding.slug, cover.filename) if cover else None
    content["gallery"] = [public_url(wedding.slug, a.filename) for a in gallery]
    content["gift_qr"] = [public_url(wedding.slug, a.filename) for a in gift_qr]
    wedding.content = content


def delete_asset(db: Session, wedding: Wedding, asset: MediaAsset) -> None:
    """Update the manifest; the caller removes the file only after commit."""
    role = asset.role
    db.delete(asset)
    db.flush()
    if role in {"gallery", "gift_qr"}:
        remaining = db.scalars(select(MediaAsset).where(MediaAsset.wedding_id == wedding.id, MediaAsset.role == role).order_by(MediaAsset.sort_order)).all()
        for index, item in enumerate(remaining, 1):
            item.sort_order = index
    sync_content(wedding, list_assets(db, wedding))


def cleanup_file(path: Path) -> None:
    """Cleanup must not turn an already committed change into an API failure."""
    try:
        remove_file(path)
    except OSError:
        logger.exception("Could not remove unused media file %s", path)
