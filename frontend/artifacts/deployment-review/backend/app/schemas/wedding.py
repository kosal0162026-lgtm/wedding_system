import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.template import PlanOut, TemplateOut
from app.schemas.types import HttpsUrl, Language, MediaUrl, Slug, WeddingStatus


class LocalizedText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    en: str | None = Field(default=None, max_length=2000)
    km: str | None = Field(default=None, max_length=2000)


class NameText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    en: str | None = Field(default=None, max_length=2000)
    kh: str | None = Field(default=None, max_length=2000)


class EventItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: LocalizedText
    starts_at: datetime | None = None
    venue_name: str | None = Field(default=None, max_length=160)
    address: str | None = Field(default=None, max_length=400)
    map_url: HttpsUrl | None = None


class CrestText(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    groom: str | None = Field(default=None, max_length=8)
    bride: str | None = Field(default=None, max_length=8)


class WeddingContent(BaseModel):
    """Flexible invitation sections stored in weddings.content."""

    model_config = ConfigDict(extra="forbid")

    groom: NameText | None = None
    bride: NameText | None = None
    crest: CrestText | None = None
    parents: dict[str, str | None] = Field(default_factory=dict)
    lunar_date: str | None = Field(default=None, max_length=200)
    couple_names_km: str | None = Field(default=None, max_length=160)
    greeting: LocalizedText | None = None
    families: LocalizedText | None = None
    closing_note: LocalizedText | None = None
    hero_photo: MediaUrl | None = None
    gallery: list[MediaUrl] = Field(default_factory=list, max_length=12)
    gift_qr: list[MediaUrl] = Field(default_factory=list, max_length=6)
    events: list[EventItem] = Field(default_factory=list, max_length=8)


class WeddingCreate(BaseModel):
    slug: Slug
    plan_id: uuid.UUID
    template_id: uuid.UUID
    couple_names: str = Field(min_length=1, max_length=160)
    wedding_date: date | None = None
    venue_name: str | None = Field(default=None, max_length=160)
    venue_address: str | None = Field(default=None, max_length=400)
    map_url: HttpsUrl | None = None
    language: Language = "bilingual"
    guest_name_enabled: bool = False
    content: WeddingContent = Field(default_factory=WeddingContent)
    plan_price_at_purchase: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class WeddingUpdate(BaseModel):
    """PATCH body. Only fields that are sent are changed."""

    slug: Slug | None = None
    plan_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    couple_names: str | None = Field(default=None, min_length=1, max_length=160)
    wedding_date: date | None = None
    venue_name: str | None = Field(default=None, max_length=160)
    venue_address: str | None = Field(default=None, max_length=400)
    map_url: HttpsUrl | None = None
    language: Language | None = None
    guest_name_enabled: bool | None = None
    content: WeddingContent | None = None
    plan_price_at_purchase: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class WeddingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    couple_names: str
    wedding_date: date | None
    venue_name: str | None
    venue_address: str | None
    map_url: str | None
    language: str
    guest_name_enabled: bool
    content: dict[str, Any]
    status: str
    plan_price_at_purchase: float | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    plan: PlanOut
    template: TemplateOut


class WeddingListOut(BaseModel):
    items: list[WeddingOut]
    total: int


class StatsOut(BaseModel):
    total: int
    by_status: dict[str, int]
    by_plan: dict[str, int]


WeddingStatusFilter = WeddingStatus
