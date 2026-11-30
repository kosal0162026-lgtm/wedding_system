from pydantic import BaseModel


class UploadLimits(BaseModel):
    """What the admin form needs to check photos before uploading."""

    max_bytes: int
    max_mb: int
    allowed_types: list[str]


class UploadSignature(BaseModel):
    """Parameters for a direct browser upload to Cloudinary."""

    upload_url: str
    cloud_name: str
    api_key: str
    timestamp: int
    signature: str
    folder: str
    allowed_formats: str
    max_bytes: int
