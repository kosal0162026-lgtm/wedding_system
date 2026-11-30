from fastapi import APIRouter, Path, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.deps import DbSession
from app.core.errors import ApiError
from app.models import Wedding
from app.schemas.public import PublicInvitation
from app.schemas.guest import RsvpOut, RsvpSubmit
from app.db.base import utcnow
from app.services.guests import find_guest_by_token

router = APIRouter(prefix="/public", tags=["public"])


def _rsvp_out(guest) -> RsvpOut:
    return RsvpOut(max_attendees=guest.max_attendees, status=guest.rsvp_status,
                   attendee_count=guest.attendee_count, message=guest.rsvp_message,
                   updated_at=guest.rsvp_updated_at)


def _rsvp_guest(db, token: str, *, lock: bool = False):
    guest = find_guest_by_token(db, token, lock=lock)
    if guest is None or guest.wedding.status != "published":
        raise _not_found()
    return guest


def _private_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"


@router.get("/guests/{token}/rsvp", response_model=RsvpOut)
def get_rsvp(response: Response, db: DbSession, token: str = Path(min_length=1, max_length=200)) -> RsvpOut:
    _private_headers(response)
    return _rsvp_out(_rsvp_guest(db, token))


@router.put("/guests/{token}/rsvp", response_model=RsvpOut)
def submit_rsvp(body: RsvpSubmit, response: Response, db: DbSession,
                token: str = Path(min_length=1, max_length=200)) -> RsvpOut:
    _private_headers(response)
    guest = _rsvp_guest(db, token, lock=True)
    if body.attendee_count > guest.max_attendees:
        raise ApiError(422, "party_size_exceeded", f"This invitation allows up to {guest.max_attendees} people, including you.")
    guest.rsvp_status = body.status
    guest.attendee_count = body.attendee_count
    guest.rsvp_message = body.message or None
    guest.rsvp_updated_at = utcnow()
    db.commit()
    return _rsvp_out(guest)


def _not_found() -> ApiError:
    # One message for every failure, so a visitor learns nothing about what exists.
    return ApiError(404, "invitation_not_found", "This invitation was not found.")


def _invitation(wedding: Wedding, guest_name: str | None = None) -> PublicInvitation:
    return PublicInvitation(
        slug=wedding.slug,
        template_key=wedding.template.template_key,
        couple_names=wedding.couple_names,
        wedding_date=wedding.wedding_date,
        venue_name=wedding.venue_name,
        venue_address=wedding.venue_address,
        map_url=wedding.map_url,
        language=wedding.language,
        content=wedding.content or {},
        guest_name=guest_name,
    )


@router.get("/weddings/{slug}", response_model=PublicInvitation)
def get_published_wedding(
    response: Response, db: DbSession, slug: str = Path(min_length=1, max_length=60)
) -> PublicInvitation:
    wedding = db.scalar(
        select(Wedding)
        .options(joinedload(Wedding.template))
        .where(Wedding.slug == slug.lower(), Wedding.status == "published")
    )
    if wedding is None:
        raise _not_found()
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return _invitation(wedding)


@router.get("/guests/{token}", response_model=PublicInvitation)
def get_guest_invitation(
    response: Response, db: DbSession, token: str = Path(min_length=1, max_length=200)
) -> PublicInvitation:
    guest = find_guest_by_token(db, token)
    wedding = guest.wedding if guest else None
    if wedding is None or wedding.status != "published":
        raise _not_found()
    # The link is personal: never cache it and keep it out of search engines.
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return _invitation(wedding, guest_name=guest.guest_name if wedding.guest_name_enabled else None)
