from sqlalchemy import Boolean, String, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Template(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A reusable design. template_key maps to an approved frontend component."""

    __tablename__ = "templates"

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    preview_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    template_key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    guest_name_supported: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
