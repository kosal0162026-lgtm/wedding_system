import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.types import HttpsUrl, Slug, TemplateKey


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    preview_image: str | None
    template_key: str
    guest_name_supported: bool
    is_active: bool


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    slug: Slug
    preview_image: HttpsUrl | None = None
    template_key: TemplateKey
    guest_name_supported: bool = False
    is_active: bool = True


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    preview_image: HttpsUrl | None = None
    guest_name_supported: bool | None = None
    is_active: bool | None = None


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price: float
    guest_limit: int | None
    is_active: bool
