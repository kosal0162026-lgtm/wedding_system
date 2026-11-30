"""Serialize wedding changes and guest capacity checks across API workers."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import Wedding


def lock_wedding(db: Session, wedding_id: uuid.UUID) -> Wedding:
    wedding = db.scalar(
        select(Wedding).where(Wedding.id == wedding_id)
        .with_for_update(of=Wedding).execution_options(populate_existing=True)
    )
    if wedding is None:
        raise ApiError(404, "wedding_not_found", "Wedding not found.")
    return wedding
