import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

GuestName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class GuestCreate(BaseModel):
    guest_name: GuestName


class GuestUpdate(BaseModel):
    guest_name: GuestName


class GuestOut(BaseModel):
    id: uuid.UUID
    guest_name: str
    # The guest's private link token. token_hash is never exposed.
    token: str
    link_path: str
    created_at: datetime


class GuestListOut(BaseModel):
    items: list[GuestOut]
    total: int
    limit: int | None


class GuestImportResult(BaseModel):
    created: int
    skipped_duplicates: int
    invalid_rows: int
    errors: list[str]
