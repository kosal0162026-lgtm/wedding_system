"""Guest list rules, limits, duplicates, CSV import, and private links."""
import csv
import io
import unicodedata
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ApiError
from app.core.security import hash_token, make_guest_token
from app.models import Guest, Wedding
from app.services.wedding_lock import lock_wedding

MAX_NAME_LENGTH = 160
MAX_IMPORT_ROWS = 2000
MAX_REPORTED_ERRORS = 20
HEADER_NAMES = {"name", "guest_name", "guest name", "guest", "ឈ្មោះ"}


def normalize_name(raw: str) -> str:
    return " ".join(unicodedata.normalize("NFC", raw).split())


def name_key(name: str) -> str:
    return name.casefold()


def validate_name(raw: str) -> str | None:
    """Return the cleaned name, or None when it cannot be used."""
    name = normalize_name(raw)
    if not name or len(name) > MAX_NAME_LENGTH:
        return None
    if any(unicodedata.category(ch) == "Cc" for ch in name):
        return None
    return name


def guest_count(db: Session, wedding_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Guest).where(Guest.wedding_id == wedding_id)) or 0


def _check_capacity(db: Session, wedding: Wedding, adding: int) -> None:
    limit = wedding.plan.guest_limit
    if limit is not None and guest_count(db, wedding.id) + adding > limit:
        raise ApiError(409, "guest_limit_exceeded", f"This plan allows up to {limit} guests.")


def token_for(guest: Guest) -> str:
    return make_guest_token(guest.id, guest.token_version)


def _new_guest(wedding_id: uuid.UUID, name: str) -> Guest:
    guest_id = uuid.uuid4()
    return Guest(
        id=guest_id,
        wedding_id=wedding_id,
        guest_name=name,
        name_key=name_key(name),
        token_version=0,
        token_hash=hash_token(make_guest_token(guest_id, 0)),
    )


def _existing_keys(db: Session, wedding_id: uuid.UUID) -> set[str]:
    return set(db.scalars(select(Guest.name_key).where(Guest.wedding_id == wedding_id)))


def list_guests(db: Session, wedding: Wedding) -> list[Guest]:
    return list(
        db.scalars(
            select(Guest).where(Guest.wedding_id == wedding.id).order_by(Guest.created_at, Guest.guest_name)
        )
    )


def get_guest(db: Session, wedding: Wedding, guest_id: uuid.UUID) -> Guest:
    guest = db.get(Guest, guest_id)
    # A guest id from another wedding is treated as not found.
    if guest is None or guest.wedding_id != wedding.id:
        raise ApiError(404, "guest_not_found", "Guest not found.")
    return guest


def add_guest(db: Session, wedding: Wedding, raw_name: str, max_attendees: int = 1) -> Guest:
    name = validate_name(raw_name)
    if name is None:
        raise ApiError(422, "invalid_guest_name", "Enter a guest name (160 characters maximum).")
    wedding = lock_wedding(db, wedding.id)
    _check_capacity(db, wedding, adding=1)
    if name_key(name) in _existing_keys(db, wedding.id):
        raise ApiError(409, "duplicate_guest", "A guest with this name already exists.")
    guest = _new_guest(wedding.id, name)
    guest.max_attendees = max_attendees
    db.add(guest)
    _commit(db)
    return guest


def rename_guest(db: Session, wedding: Wedding, guest: Guest, raw_name: str) -> Guest:
    name = validate_name(raw_name)
    if name is None:
        raise ApiError(422, "invalid_guest_name", "Enter a guest name (160 characters maximum).")
    clash = db.scalar(
        select(Guest.id).where(
            Guest.wedding_id == wedding.id, Guest.name_key == name_key(name), Guest.id != guest.id
        )
    )
    if clash:
        raise ApiError(409, "duplicate_guest", "A guest with this name already exists.")
    guest.guest_name = name
    guest.name_key = name_key(name)
    _commit(db)
    return guest


def update_guest(db: Session, wedding: Wedding, guest_id: uuid.UUID, changes: dict) -> Guest:
    # Refresh after locking: a concurrent RSVP may have changed the confirmed count.
    guest = db.scalar(select(Guest).where(Guest.id == guest_id, Guest.wedding_id == wedding.id)
                      .with_for_update().execution_options(populate_existing=True))
    if guest is None:
        raise ApiError(404, "guest_not_found", "Guest not found.")
    if "max_attendees" in changes:
        if changes["max_attendees"] < guest.attendee_count:
            raise ApiError(409, "party_size_conflict", "The maximum cannot be lower than the guest's confirmed party size.")
        guest.max_attendees = changes["max_attendees"]
    if "guest_name" in changes:
        return rename_guest(db, wedding, guest, changes["guest_name"])
    _commit(db)
    return guest


def delete_guest(db: Session, wedding: Wedding, guest: Guest) -> None:
    db.delete(guest)
    db.commit()


def rotate_link(db: Session, wedding: Wedding, guest: Guest) -> Guest:
    """Issue a new link for the guest. The previous link stops working."""
    guest.token_version += 1
    guest.token_hash = hash_token(token_for(guest))
    _commit(db)
    return guest


@dataclass
class ImportResult:
    created: int = 0
    skipped_duplicates: int = 0
    invalid_rows: int = 0
    errors: list[str] = field(default_factory=list)


def import_guests_csv(db: Session, wedding: Wedding, raw: bytes) -> ImportResult:
    """Import names from a CSV. Everything is checked first, then saved together."""
    try:
        text = raw.decode("utf-8-sig")  # utf-8-sig drops the BOM Excel adds
    except UnicodeDecodeError:
        raise ApiError(
            422, "invalid_csv", "The file must be saved as CSV UTF-8 so Khmer names import correctly."
        ) from None
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error:
        raise ApiError(422, "invalid_csv", "The file is not a valid CSV.") from None
    if len(rows) > MAX_IMPORT_ROWS + 1:
        raise ApiError(422, "too_many_rows", f"Import at most {MAX_IMPORT_ROWS} guests at a time.")

    # A header row is optional. Without one, the first column holds the names.
    column, start = 0, 0
    if rows:
        header = [cell.strip().casefold() for cell in rows[0]]
        for index, label in enumerate(header):
            if label in HEADER_NAMES:
                column, start = index, 1
                break

    wedding = lock_wedding(db, wedding.id)
    result = ImportResult()
    seen = _existing_keys(db, wedding.id)
    fresh: list[str] = []
    for offset, row in enumerate(rows[start:], start=start + 1):
        cell = row[column] if len(row) > column else ""
        if not cell.strip():
            continue  # blank line
        name = validate_name(cell)
        if name is None:
            result.invalid_rows += 1
            if len(result.errors) < MAX_REPORTED_ERRORS:
                result.errors.append(f"Row {offset}: the name is empty, too long or has invalid characters.")
            continue
        key = name_key(name)
        if key in seen:
            result.skipped_duplicates += 1
            continue
        seen.add(key)
        fresh.append(name)

    _check_capacity(db, wedding, adding=len(fresh))
    db.add_all(_new_guest(wedding.id, name) for name in fresh)
    _commit(db)
    result.created = len(fresh)
    return result


def find_guest_by_token(db: Session, token: str, *, lock: bool = False) -> Guest | None:
    """Resolve a public guest token. Returns None for anything not recognised."""
    if not (20 <= len(token) <= 128) or not all(ch.isalnum() or ch in "-_" for ch in token):
        return None
    query = (
        select(Guest)
        .options(joinedload(Guest.wedding).joinedload(Wedding.plan), joinedload(Guest.wedding).joinedload(Wedding.template))
        .where(Guest.token_hash == hash_token(token))
    )
    if lock:
        query = query.with_for_update(of=Guest).execution_options(populate_existing=True)
    return db.scalar(query)


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "duplicate_guest", "A guest with this name already exists.") from None
