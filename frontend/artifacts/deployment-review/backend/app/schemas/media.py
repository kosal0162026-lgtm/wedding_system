import uuid

from pydantic import BaseModel


class MediaOut(BaseModel):
    id: uuid.UUID
    role: str
    filename: str
    media_type: str
    file_size: int
    sort_order: int
    url: str


class MediaListOut(BaseModel):
    items: list[MediaOut]
