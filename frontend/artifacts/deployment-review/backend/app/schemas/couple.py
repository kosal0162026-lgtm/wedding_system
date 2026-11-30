import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Password = Annotated[str, StringConstraints(min_length=12, max_length=256)]


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    email: EmailStr
    password: Password


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    email: EmailStr | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def valid_changes(self):
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Provide at least one non-null account change.")
        return self


class PasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: Password


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    email: str
    is_active: bool


class CoupleWeddingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    couple_names: str
    wedding_date: date | None
    slug: str
    status: str
