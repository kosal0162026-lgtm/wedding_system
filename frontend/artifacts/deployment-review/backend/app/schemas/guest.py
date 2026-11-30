import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

GuestName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class GuestCreate(BaseModel):
    guest_name: GuestName
    max_attendees: Annotated[int, Field(strict=True, ge=1, le=2147483647)] = 1


class GuestUpdate(BaseModel):
    guest_name: GuestName | None = None
    max_attendees: Annotated[int, Field(strict=True, ge=1, le=2147483647)] | None = None

    @model_validator(mode="after")
    def non_null_changes(self):
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Provide a guest name or maximum party size; values cannot be null.")
        return self


class RsvpOut(BaseModel):
    max_attendees: int
    status: Literal["pending", "attending", "declined"]
    attendee_count: int
    message: str | None
    updated_at: datetime | None


class RsvpSubmit(BaseModel):
    status: Literal["attending", "declined"]
    attendee_count: Annotated[int, Field(strict=True, ge=0, le=2147483647)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None

    @model_validator(mode="after")
    def attendance_matches_count(self):
        if (self.status == "attending" and self.attendee_count < 1) or (self.status == "declined" and self.attendee_count != 0):
            raise ValueError("Attending requires at least one person; declining requires zero people.")
        return self


class GuestOut(BaseModel):
    id: uuid.UUID
    guest_name: str
    # The guest's private link token. token_hash is never exposed.
    token: str
    link_path: str
    created_at: datetime
    max_attendees: int
    rsvp_status: Literal["pending", "attending", "declined"]
    attendee_count: int
    rsvp_message: str | None
    rsvp_updated_at: datetime | None


class GuestListOut(BaseModel):
    items: list[GuestOut]
    total: int
    limit: int | None


class GuestImportResult(BaseModel):
    created: int
    skipped_duplicates: int
    invalid_rows: int
    errors: list[str]
