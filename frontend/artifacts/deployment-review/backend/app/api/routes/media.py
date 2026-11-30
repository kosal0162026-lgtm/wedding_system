import uuid

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, DbSession
from app.core.errors import ApiError
from app.models import MediaAsset
from app.schemas.media import MediaListOut, MediaOut
from app.services import media as media_service
from app.services import storage
from app.services.weddings import get_wedding
from app.services.wedding_lock import lock_wedding

router = APIRouter(tags=["media"])

# Admin previews are private and can change when a photo is replaced, so the browser
# must re-check (cheap 304 thanks to the ETag FileResponse adds). Public invitation
# photos can be cached briefly so guests do not re-download them on every visit.
ADMIN_CACHE = {"Cache-Control": "private, no-cache"}
PUBLIC_CACHE = {"Cache-Control": "public, max-age=300"}


def _save_media(db: Session, wedding, file: UploadFile, role: str, order: int,
                asset: MediaAsset | None = None) -> MediaAsset:
    # Unique filenames keep the original readable until the database commits.
    old_path = media_service.asset_path(wedding, asset) if asset else None
    target = None
    try:
        target, media_type, size = storage.save_upload_sync(
            file, storage.wedding_dir(wedding.slug), f"{role}-{uuid.uuid4().hex}"
        )
        if asset is None:
            asset = MediaAsset(wedding_id=wedding.id, role=role, sort_order=order)
            db.add(asset)
        asset.filename = target.name
        asset.storage_key = f"weddings/{storage.safe_folder(wedding.slug)}/{target.name}"
        asset.media_type = media_type
        asset.file_size = size
        db.flush()
        media_service.sync_content(wedding, media_service.list_assets(db, wedding))
        db.commit()
    except Exception:
        db.rollback()
        if target is not None:
            media_service.cleanup_file(target)
        raise
    if old_path is not None:
        media_service.cleanup_file(old_path)
    return asset


def _out(asset: MediaAsset, wedding, admin: bool) -> MediaOut:
    return MediaOut(
        id=asset.id, role=asset.role, filename=asset.filename,
        media_type=asset.media_type, file_size=asset.file_size,
        sort_order=asset.sort_order,
        url=media_service.admin_url(wedding.id, asset.id, asset.filename) if admin else media_service.public_url(wedding.slug, asset.filename),
    )


@router.get("/admin/weddings/{wedding_id}/media", response_model=MediaListOut)
def list_media(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> dict:
    wedding = get_wedding(db, wedding_id)
    return {"items": [_out(asset, wedding, True) for asset in media_service.list_assets(db, wedding)]}


@router.post("/admin/weddings/{wedding_id}/media", response_model=MediaOut, status_code=201)
def upload_media(wedding_id: uuid.UUID, role: str, db: DbSession, admin: AdminUser, file: UploadFile = File(...)) -> MediaOut:
    # A plain `def` runs in a worker thread, so the database calls and the file write
    # below no longer block the whole API while a photo is being saved.
    wedding = lock_wedding(db, wedding_id)
    if role not in media_service.MEDIA_LIMITS:
        raise ApiError(422, "invalid_media_role", "Media role must be cover, gallery, or gift_qr.")
    existing = db.scalars(select(MediaAsset).where(MediaAsset.wedding_id == wedding.id, MediaAsset.role == role).order_by(MediaAsset.sort_order)).all()
    if role == "cover" and existing:
        return _out(_save_media(db, wedding, file, role, 0, existing[0]), wedding, True)
    limit = media_service.MEDIA_LIMITS[role]
    if len(existing) >= limit:
        raise ApiError(422, "media_limit_reached", f"This wedding allows up to {limit} {role} file(s).")
    order = 0 if role == "cover" else media_service.next_order(db, wedding.id, role)
    asset = _save_media(db, wedding, file, role, order)
    return _out(asset, wedding, True)


@router.put("/admin/weddings/{wedding_id}/media/{media_id}", response_model=MediaOut)
def replace_media(wedding_id: uuid.UUID, media_id: uuid.UUID, db: DbSession,
                  admin: AdminUser, file: UploadFile = File(...)) -> MediaOut:
    wedding = lock_wedding(db, wedding_id)
    asset = db.scalar(select(MediaAsset).where(MediaAsset.id == media_id, MediaAsset.wedding_id == wedding.id))
    if asset is None:
        raise ApiError(404, "media_not_found", "Media file not found.")
    return _out(_save_media(db, wedding, file, asset.role, asset.sort_order, asset), wedding, True)


@router.delete("/admin/weddings/{wedding_id}/media/{media_id}", status_code=204)
def delete_media(wedding_id: uuid.UUID, media_id: uuid.UUID, db: DbSession, admin: AdminUser) -> None:
    wedding = lock_wedding(db, wedding_id)
    asset = db.scalar(select(MediaAsset).where(MediaAsset.id == media_id, MediaAsset.wedding_id == wedding.id))
    if asset is None:
        raise ApiError(404, "media_not_found", "Media file not found.")
    old_path = media_service.asset_path(wedding, asset)
    media_service.delete_asset(db, wedding, asset)
    db.commit()
    media_service.cleanup_file(old_path)


@router.get("/admin/weddings/{wedding_id}/media/{media_id}/file")
def admin_media_file(wedding_id: uuid.UUID, media_id: uuid.UUID, db: DbSession, admin: AdminUser):
    wedding = get_wedding(db, wedding_id)
    asset = db.scalar(select(MediaAsset).where(MediaAsset.id == media_id, MediaAsset.wedding_id == wedding.id))
    if asset is None:
        raise ApiError(404, "media_not_found", "Media file not found.")
    path = media_service.asset_path(wedding, asset)
    if not path.is_file():
        raise ApiError(404, "media_not_found", "Media file not found.")
    return FileResponse(path, media_type=asset.media_type, headers=ADMIN_CACHE)


@router.get("/media/weddings/{slug}/{filename}")
def public_media(slug: str, filename: str, db: DbSession):
    asset = db.scalar(select(MediaAsset).where(MediaAsset.filename == filename, MediaAsset.wedding.has(slug=slug, status="published")))
    if asset is None:
        raise ApiError(404, "media_not_found", "Media file not found.")
    wedding = get_wedding(db, asset.wedding_id)
    path = media_service.asset_path(wedding, asset)
    if not path.is_file():
        raise ApiError(404, "media_not_found", "Media file not found.")
    return FileResponse(path, media_type=asset.media_type, headers=PUBLIC_CACHE)
