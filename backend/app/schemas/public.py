from datetime import date
from typing import Any

from pydantic import BaseModel


class PublicInvitation(BaseModel):
    """Everything a public visitor may see. No ids, plan data or guest lists."""

    slug: str
    template_key: str
    couple_names: str
    wedding_date: date | None
    venue_name: str | None
    venue_address: str | None
    map_url: str | None
    language: str
    content: dict[str, Any]
    guest_name: str | None = None
