import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.wedding import Wedding


class Guest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A guest link recipient. Each guest belongs to exactly one wedding."""

    __tablename__ = "guests"
    __table_args__ = (
        UniqueConstraint("wedding_id", "name_key", name="uq_guests_wedding_id_name_key"),
        CheckConstraint("max_attendees >= 1", name="positive_max_attendees"),
        CheckConstraint("(rsvp_status = 'attending' AND attendee_count >= 1 AND attendee_count <= max_attendees) OR (rsvp_status IN ('pending', 'declined') AND attendee_count = 0)", name="valid_rsvp"),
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
    max_attendees: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    rsvp_status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending", nullable=False)
    attendee_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    rsvp_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    rsvp_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    wedding: Mapped[Wedding] = relationship(back_populates="guests")
