import uuid
from typing import Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import AdminUser, DbSession
from app.models import Wedding
from app.schemas.types import WeddingStatus
from app.schemas.wedding import StatsOut, WeddingCreate, WeddingListOut, WeddingOut, WeddingUpdate
from app.services import weddings as service

router = APIRouter(prefix="/admin/weddings", tags=["weddings"])


@router.get("/stats", response_model=StatsOut)
def stats(db: DbSession, admin: AdminUser) -> dict:
    return service.dashboard_stats(db)


@router.get("", response_model=WeddingListOut)
def list_weddings(
    db: DbSession,
    admin: AdminUser,
    status: WeddingStatus | None = None,
    plan: Literal["normal", "pro"] | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    items, total = service.list_weddings(
        db, status=status, plan_name=plan, query=q, limit=limit, offset=offset
    )
    return {"items": items, "total": total}


@router.post("", response_model=WeddingOut, status_code=201)
def create_wedding(body: WeddingCreate, db: DbSession, admin: AdminUser) -> Wedding:
    return service.create_wedding(db, body, admin)


@router.get("/{wedding_id}", response_model=WeddingOut)
def get_wedding(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Wedding:
    return service.get_wedding(db, wedding_id)


@router.patch("/{wedding_id}", response_model=WeddingOut)
def update_wedding(
    wedding_id: uuid.UUID, body: WeddingUpdate, db: DbSession, admin: AdminUser
) -> Wedding:
    return service.update_wedding(db, service.get_wedding(db, wedding_id), body)


@router.delete("/{wedding_id}", status_code=204)
def delete_wedding(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Response:
    service.delete_wedding(db, service.get_wedding(db, wedding_id))
    return Response(status_code=204)


@router.post("/{wedding_id}/publish", response_model=WeddingOut)
def publish(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Wedding:
    return service.change_status(db, service.get_wedding(db, wedding_id), "publish")


@router.post("/{wedding_id}/unpublish", response_model=WeddingOut)
def unpublish(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Wedding:
    return service.change_status(db, service.get_wedding(db, wedding_id), "unpublish")


@router.post("/{wedding_id}/archive", response_model=WeddingOut)
def archive(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Wedding:
    return service.change_status(db, service.get_wedding(db, wedding_id), "archive")


@router.post("/{wedding_id}/restore", response_model=WeddingOut)
def restore(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Wedding:
    return service.change_status(db, service.get_wedding(db, wedding_id), "restore")
