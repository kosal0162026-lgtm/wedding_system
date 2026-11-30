import csv
import io
import uuid

from fastapi import APIRouter, File, Response, UploadFile

from app.api.deps import AdminUser, DbSession
from app.core.config import settings
from app.core.errors import ApiError
from app.models import Guest, Wedding
from app.schemas.guest import (
    GuestCreate,
    GuestImportResult,
    GuestListOut,
    GuestOut,
    GuestUpdate,
)
from app.services import guests as service
from app.services.weddings import get_wedding

router = APIRouter(prefix="/admin/weddings/{wedding_id}/guests", tags=["guests"])

MAX_CSV_BYTES = 1024 * 1024  # 1 MB


def _out(guest: Guest) -> GuestOut:
    token = service.token_for(guest)
    return GuestOut(
        id=guest.id,
        guest_name=guest.guest_name,
        token=token,
        link_path=f"/g/{token}",
        created_at=guest.created_at,
        max_attendees=guest.max_attendees,
        rsvp_status=guest.rsvp_status,
        attendee_count=guest.attendee_count,
        rsvp_message=guest.rsvp_message,
        rsvp_updated_at=guest.rsvp_updated_at,
    )


def _csv_safe(value: str) -> str:
    """Stop spreadsheet apps from running a guest name as a formula."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


@router.get("", response_model=GuestListOut)
def list_guests(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> GuestListOut:
    wedding = get_wedding(db, wedding_id)
    items = [_out(g) for g in service.list_guests(db, wedding)]
    return GuestListOut(items=items, total=len(items), limit=wedding.plan.guest_limit)


@router.post("", response_model=GuestOut, status_code=201)
def add_guest(wedding_id: uuid.UUID, body: GuestCreate, db: DbSession, admin: AdminUser) -> GuestOut:
    wedding = get_wedding(db, wedding_id)
    return _out(service.add_guest(db, wedding, body.guest_name, body.max_attendees))


@router.post("/import", response_model=GuestImportResult)
def import_guests(
    wedding_id: uuid.UUID, db: DbSession, admin: AdminUser, file: UploadFile = File(...)
) -> GuestImportResult:
    wedding = get_wedding(db, wedding_id)
    raw = file.file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise ApiError(413, "file_too_large", "The CSV is larger than 1 MB.")
    result = service.import_guests_csv(db, wedding, raw)
    return GuestImportResult(**result.__dict__)


@router.get("/export")
def export_guests(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Response:
    wedding = get_wedding(db, wedding_id)
    return guest_csv(db, wedding)


def guest_csv(db, wedding: Wedding) -> Response:
    base = settings.public_base_url.rstrip("/")

    buffer = io.StringIO()
    buffer.write("﻿")  # byte-order mark so Excel reads Khmer names correctly
    writer = csv.writer(buffer)
    writer.writerow(["guest_name", "link", "max_attendees", "rsvp_status", "attendee_count", "rsvp_message", "rsvp_updated_at"])
    for guest in service.list_guests(db, wedding):
        writer.writerow([_csv_safe(guest.guest_name), f"{base}/g/{service.token_for(guest)}", guest.max_attendees,
                         guest.rsvp_status, guest.attendee_count, _csv_safe(guest.rsvp_message or ""),
                         guest.rsvp_updated_at.isoformat() if guest.rsvp_updated_at else ""])

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{wedding.slug}-guest-links.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.patch("/{guest_id}", response_model=GuestOut)
def rename_guest(
    wedding_id: uuid.UUID, guest_id: uuid.UUID, body: GuestUpdate, db: DbSession, admin: AdminUser
) -> GuestOut:
    wedding = get_wedding(db, wedding_id)
    return _out(service.update_guest(db, wedding, guest_id, body.model_dump(exclude_unset=True)))


@router.delete("/{guest_id}", status_code=204)
def delete_guest(wedding_id: uuid.UUID, guest_id: uuid.UUID, db: DbSession, admin: AdminUser) -> Response:
    wedding = get_wedding(db, wedding_id)
    service.delete_guest(db, wedding, service.get_guest(db, wedding, guest_id))
    return Response(status_code=204)


@router.post("/{guest_id}/rotate-link", response_model=GuestOut)
def rotate_link(wedding_id: uuid.UUID, guest_id: uuid.UUID, db: DbSession, admin: AdminUser) -> GuestOut:
    wedding = get_wedding(db, wedding_id)
    guest = service.get_guest(db, wedding, guest_id)
    return _out(service.rotate_link(db, wedding, guest))
