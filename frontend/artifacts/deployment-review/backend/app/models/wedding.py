import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.plan import Plan
from app.models.template import Template


class Wedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "weddings"
    __table_args__ = (
        CheckConstraint("status IN ('draft','published','archived')", name="status"),
        CheckConstraint("language IN ('km','en','bilingual')", name="language"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("templates.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    couple_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True
    )

    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    couple_names: Mapped[str] = mapped_column(String(160), nullable=False)
    wedding_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    venue_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    venue_address: Mapped[str | None] = mapped_column(String(400), nullable=True)
    map_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    language: Mapped[str] = mapped_column(String(16), default="bilingual", server_default="bilingual")
    guest_name_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)

    # Flexible invitation sections (greeting, events, photos). Frequently
    # searched fields stay in regular columns above.
    content: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)

    status: Mapped[str] = mapped_column(
        String(16), default="draft", server_default="draft", index=True
    )
    plan_price_at_purchase: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    # Set the first time the invitation is published. The slug is locked after that
    # so links that were already shared keep working.
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    plan: Mapped[Plan] = relationship()
    template: Mapped[Template] = relationship()
    guests: Mapped[list["Guest"]] = relationship(  # noqa: F821
        back_populates="wedding", cascade="all, delete-orphan", passive_deletes=True
    )
    media_assets: Mapped[list["MediaAsset"]] = relationship(  # noqa: F821
        back_populates="wedding", cascade="all, delete-orphan", passive_deletes=True
    )
