import uuid

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.wedding import Wedding


class Guest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A Pro guest. Each guest belongs to exactly one wedding."""

    __tablename__ = "guests"
    __table_args__ = (
        UniqueConstraint("wedding_id", "name_key", name="uq_guests_wedding_id_name_key"),
    )

    wedding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("weddings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    guest_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # Case-folded name, used to reject duplicates within one wedding.
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    # Bumped to issue a new link and invalidate the old one.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # SHA-256 of the guest token. Never returned by the API.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    wedding: Mapped[Wedding] = relationship(back_populates="guests")
