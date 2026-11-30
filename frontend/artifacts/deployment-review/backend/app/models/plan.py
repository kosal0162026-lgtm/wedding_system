from decimal import Decimal

from sqlalchemy import JSON, Boolean, Integer, Numeric, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Plan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normal or Pro. Plan rules are enforced in service code, not a billing engine."""

    __tablename__ = "plans"

    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # None for Normal (no guest list). An explicit number for Pro.
    guest_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
