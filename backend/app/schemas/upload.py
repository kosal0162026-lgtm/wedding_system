from pydantic import BaseModel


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
