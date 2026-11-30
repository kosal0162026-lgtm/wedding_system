import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AdminUser, DbSession
from app.core.errors import ApiError
from app.models import Plan, Template, Wedding
from app.schemas.template import PlanOut, TemplateCreate, TemplateOut, TemplateUpdate

router = APIRouter(tags=["templates"])


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(db: DbSession, admin: AdminUser, include_inactive: bool = False) -> list[Template]:
    stmt = select(Template).order_by(Template.name)
    if not include_inactive:
        stmt = stmt.where(Template.is_active.is_(True))
    return list(db.scalars(stmt))


@router.post("/templates", response_model=TemplateOut, status_code=201)
def create_template(body: TemplateCreate, db: DbSession, admin: AdminUser) -> Template:
    template = Template(**body.model_dump())
    db.add(template)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "template_exists", "A template with this slug or key already exists.") from None
    return template


@router.patch("/templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: uuid.UUID, body: TemplateUpdate, db: DbSession, admin: AdminUser
) -> Template:
    template = db.get(Template, template_id)
    if template is None:
        raise ApiError(404, "template_not_found", "Template not found.")
    if "guest_name_supported" in body.model_fields_set and body.guest_name_supported is False:
        enabled_wedding = db.scalar(
            select(Wedding.id).where(
                Wedding.template_id == template.id, Wedding.guest_name_enabled.is_(True)
            )
        )
        if enabled_wedding is not None:
            raise ApiError(
                409,
                "guest_name_in_use",
                "Disable guest names on weddings using this template before changing its capability.",
            )
    for name in body.model_fields_set:
        value = getattr(body, name)
        if name in ("name", "is_active") and value is None:
            continue
        setattr(template, name, value)
    db.commit()
    return template


@router.get("/admin/plans", response_model=list[PlanOut])
def list_plans(db: DbSession, admin: AdminUser) -> list[Plan]:
    return list(db.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.price)))
