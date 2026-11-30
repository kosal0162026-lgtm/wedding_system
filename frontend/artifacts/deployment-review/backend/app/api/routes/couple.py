import uuid

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.deps import CoupleUser, DbSession
from app.core.errors import ApiError
from app.models import Wedding
from app.schemas.couple import CoupleWeddingOut
from app.schemas.guest import GuestCreate, GuestListOut, GuestOut, GuestUpdate
from app.services import guests as service
from app.api.routes.guests import _out, guest_csv

router = APIRouter(prefix="/couple", tags=["couple workspace"])


def _wedding(db, user):
    wedding = db.scalar(select(Wedding).options(joinedload(Wedding.plan), joinedload(Wedding.template))
                        .where(Wedding.couple_user_id == user.id))
    if wedding is None:
        raise ApiError(404, "wedding_not_found", "No wedding is assigned to this account. Contact your wedding administrator.")
    return wedding


@router.get("/wedding", response_model=CoupleWeddingOut)
def wedding(db: DbSession, user: CoupleUser):
    return _wedding(db, user)


@router.get("/guests", response_model=GuestListOut)
def list_guests(db: DbSession, user: CoupleUser):
    wedding = _wedding(db, user)
    items = [_out(guest) for guest in service.list_guests(db, wedding)]
    return GuestListOut(items=items, total=len(items), limit=wedding.plan.guest_limit)


@router.post("/guests", response_model=GuestOut, status_code=201)
def add_guest(body: GuestCreate, db: DbSession, user: CoupleUser):
    return _out(service.add_guest(db, _wedding(db, user), body.guest_name, body.max_attendees))


@router.get("/guests/export")
def export(db: DbSession, user: CoupleUser):
    # The wedding id comes exclusively from this account's assignment.
    return guest_csv(db, _wedding(db, user))


@router.patch("/guests/{guest_id}", response_model=GuestOut)
def update_guest(guest_id: uuid.UUID, body: GuestUpdate, db: DbSession, user: CoupleUser):
    return _out(service.update_guest(db, _wedding(db, user), guest_id, body.model_dump(exclude_unset=True)))


@router.delete("/guests/{guest_id}", status_code=204)
def delete_guest(guest_id: uuid.UUID, db: DbSession, user: CoupleUser):
    wedding = _wedding(db, user)
    service.delete_guest(db, wedding, service.get_guest(db, wedding, guest_id))
    return Response(status_code=204)


@router.post("/guests/{guest_id}/rotate-link", response_model=GuestOut)
def rotate_guest(guest_id: uuid.UUID, db: DbSession, user: CoupleUser):
    wedding = _wedding(db, user)
    return _out(service.rotate_link(db, wedding, service.get_guest(db, wedding, guest_id)))
