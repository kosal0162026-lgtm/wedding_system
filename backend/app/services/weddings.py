"""Wedding rules: creation, editing, publishing and dashboard counts."""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ApiError
from app.db.base import utcnow
from app.models import Plan, Template, User, Wedding
from app.schemas.wedding import WeddingCreate, WeddingUpdate
from app.services.guests import guest_count

# action -> (statuses it may start from, status it leads to)
TRANSITIONS = {
    "publish": ({"draft", "archived"}, "published"),
    "unpublish": ({"published"}, "draft"),
    "archive": ({"draft", "published"}, "archived"),
    "restore": ({"archived"}, "draft"),
}


def get_wedding(db: Session, wedding_id: uuid.UUID) -> Wedding:
    wedding = db.get(
        Wedding, wedding_id, options=[joinedload(Wedding.plan), joinedload(Wedding.template)]
    )
    if wedding is None:
        raise ApiError(404, "wedding_not_found", "Wedding not found.")
    return wedding


def _active_plan(db: Session, plan_id: uuid.UUID) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None or not plan.is_active:
        raise ApiError(422, "invalid_plan", "Choose an active plan.")
    return plan


def _active_template(db: Session, template_id: uuid.UUID) -> Template:
    template = db.get(Template, template_id)
    if template is None or not template.is_active:
        raise ApiError(422, "invalid_template", "Choose an active template.")
    return template


def _ensure_slug_free(db: Session, slug: str) -> None:
    if db.scalar(select(Wedding.id).where(Wedding.slug == slug)):
        raise ApiError(409, "slug_taken", "This link name is already used by another wedding.")


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "slug_taken", "This link name is already used by another wedding.") from None


def create_wedding(db: Session, data: WeddingCreate, admin: User) -> Wedding:
    plan = _active_plan(db, data.plan_id)
    template = _active_template(db, data.template_id)
    _ensure_slug_free(db, data.slug)
    wedding = Wedding(
        slug=data.slug,
        plan_id=plan.id,
        template_id=template.id,
        created_by=admin.id,
        couple_names=data.couple_names,
        wedding_date=data.wedding_date,
        venue_name=data.venue_name,
        venue_address=data.venue_address,
        map_url=data.map_url,
        language=data.language,
        content=data.content.model_dump(mode="json", exclude_none=True),
        # Keep the agreed price even if the plan price changes later.
        plan_price_at_purchase=(
            data.plan_price_at_purchase if data.plan_price_at_purchase is not None else plan.price
        ),
    )
    db.add(wedding)
    _commit(db)
    return get_wedding(db, wedding.id)


def update_wedding(db: Session, wedding: Wedding, data: WeddingUpdate) -> Wedding:
    sent = data.model_fields_set

    if "slug" in sent and data.slug is not None and data.slug != wedding.slug:
        if wedding.published_at is not None:
            raise ApiError(
                409, "slug_locked", "The link name cannot change after the invitation was published."
            )
        _ensure_slug_free(db, data.slug)
        wedding.slug = data.slug

    if "plan_id" in sent and data.plan_id is not None and data.plan_id != wedding.plan_id:
        plan = _active_plan(db, data.plan_id)
        total = guest_count(db, wedding.id)
        if plan.name != "pro" and total > 0:
            raise ApiError(
                409, "guests_exist", "Remove this wedding's guests before moving it to the Normal plan."
            )
        if plan.guest_limit is not None and total > plan.guest_limit:
            raise ApiError(409, "guest_limit_exceeded", f"This plan allows up to {plan.guest_limit} guests.")
        wedding.plan = plan

    if "template_id" in sent and data.template_id is not None and data.template_id != wedding.template_id:
        wedding.template = _active_template(db, data.template_id)

    for name in ("couple_names", "language"):
        if name in sent and getattr(data, name) is not None:
            setattr(wedding, name, getattr(data, name))
    for name in ("wedding_date", "venue_name", "venue_address", "map_url", "plan_price_at_purchase"):
        if name in sent:
            setattr(wedding, name, getattr(data, name))
    if "content" in sent and data.content is not None:
        wedding.content = data.content.model_dump(mode="json", exclude_none=True)

    _commit(db)
    return wedding


def change_status(db: Session, wedding: Wedding, action: str) -> Wedding:
    allowed_from, target = TRANSITIONS[action]
    if wedding.status not in allowed_from:
        raise ApiError(409, "invalid_status_change", f"You cannot {action} an invitation that is {wedding.status}.")

    if action == "publish":
        if not wedding.template.is_active:
            raise ApiError(422, "invalid_template", "Choose an active template before publishing.")
        missing = []
        if wedding.wedding_date is None:
            missing.append({"field": "wedding_date", "message": "Add the wedding date."})
        if not wedding.venue_name:
            missing.append({"field": "venue_name", "message": "Add the venue name."})
        if missing:
            raise ApiError(422, "not_ready", "Complete these details before publishing.", missing)

    wedding.status = target
    if target == "published" and wedding.published_at is None:
        wedding.published_at = utcnow()
    db.commit()
    return wedding


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_weddings(
    db: Session,
    *,
    status: str | None,
    plan_name: str | None,
    query: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Wedding], int]:
    conditions = []
    if status:
        conditions.append(Wedding.status == status)
    if plan_name:
        conditions.append(Wedding.plan.has(Plan.name == plan_name))
    if query and query.strip():
        pattern = f"%{_escape_like(query.strip())}%"
        conditions.append(
            or_(Wedding.slug.ilike(pattern, escape="\\"), Wedding.couple_names.ilike(pattern, escape="\\"))
        )

    total = db.scalar(select(func.count()).select_from(Wedding).where(*conditions)) or 0
    items = db.scalars(
        select(Wedding)
        .options(joinedload(Wedding.plan), joinedload(Wedding.template))
        .where(*conditions)
        .order_by(Wedding.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(items), total


def dashboard_stats(db: Session) -> dict:
    by_status = {"draft": 0, "published": 0, "archived": 0}
    for status, count in db.execute(select(Wedding.status, func.count()).group_by(Wedding.status)):
        by_status[status] = count
    by_plan = {"normal": 0, "pro": 0}
    for name, count in db.execute(
        select(Plan.name, func.count(Wedding.id)).join(Wedding, Wedding.plan_id == Plan.id).group_by(Plan.name)
    ):
        by_plan[name] = count
    return {"total": sum(by_status.values()), "by_status": by_status, "by_plan": by_plan}
