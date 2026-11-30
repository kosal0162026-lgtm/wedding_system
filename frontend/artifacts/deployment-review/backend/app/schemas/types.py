from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import AfterValidator, StringConstraints

Slug = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", min_length=3, max_length=60),
]

Language = Literal["km", "en", "bilingual"]
WeddingStatus = Literal["draft", "published", "archived"]

# Keys the frontend knows how to render. Add a key here only together with a
# matching component in frontend/src/components/templates.
TemplateKey = Literal["traditional", "floral", "minimal", "blue_invitation", "pink_invitation", "crimson_invitation"]


def _require_https(value: str) -> str:
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("must be a link that starts with https://")
    if len(value) > 500:
        raise ValueError("is too long (500 characters maximum)")
    return value


# https only: blocks javascript:, data: and plain http links.
HttpsUrl = Annotated[str, AfterValidator(_require_https)]


def _require_media_url(value: str) -> str:
    value = value.strip()
    if value.startswith("/api/v1/"):
        return value
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("must be a safe media URL")
    if len(value) > 500:
        raise ValueError("is too long (500 characters maximum)")
    return value


MediaUrl = Annotated[str, AfterValidator(_require_media_url)]
