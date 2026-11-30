import hashlib
import time

from fastapi import APIRouter

from app.api.deps import AdminUser
from app.core.config import settings
from app.core.errors import ApiError
from app.schemas.upload import UploadLimits, UploadSignature
from app.services.storage import ALLOWED_TYPES

router = APIRouter(prefix="/admin/uploads", tags=["uploads"])

ALLOWED_FORMATS = "jpg,jpeg,png,webp"


@router.get("/limits", response_model=UploadLimits)
def upload_limits(admin: AdminUser) -> UploadLimits:
    """The photo limits from .env, so the form never hard-codes them."""
    return UploadLimits(
        max_bytes=settings.upload_max_bytes,
        max_mb=settings.upload_max_mb,
        allowed_types=list(ALLOWED_TYPES),
    )


@router.post("/sign", response_model=UploadSignature)
def sign_upload(admin: AdminUser) -> UploadSignature:
    """Sign a direct browser-to-Cloudinary upload.

    The API secret never leaves the server, and photos never pass through
    this API or the database. Also set a maximum file size on the Cloudinary
    account or upload preset, because the browser check can be bypassed.
    """
    if not settings.uploads_configured:
        raise ApiError(
            503,
            "uploads_not_configured",
            "Photo upload is not set up. Add the Cloudinary keys to the server settings.",
        )

    params = {
        "allowed_formats": ALLOWED_FORMATS,
        "folder": settings.cloudinary_upload_folder,
        "timestamp": int(time.time()),
    }
    to_sign = "&".join(f"{key}={params[key]}" for key in sorted(params))
    signature = hashlib.sha1((to_sign + str(settings.cloudinary_api_secret)).encode()).hexdigest()

    return UploadSignature(
        upload_url=f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/image/upload",
        cloud_name=str(settings.cloudinary_cloud_name),
        api_key=str(settings.cloudinary_api_key),
        timestamp=params["timestamp"],
        signature=signature,
        folder=params["folder"],
        allowed_formats=ALLOWED_FORMATS,
        max_bytes=settings.upload_max_bytes,
    )
