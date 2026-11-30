from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.core.config import settings
from app.core.errors import register_error_handlers

app = FastAPI(
    title="Wedding Invitation Platform API",
    version="0.1.0",
    # API docs are for development only.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

register_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith(("/api/v1/public/guests/", "/api/v1/couple/", "/api/v1/auth/")) or (
        request.url.path.startswith("/api/v1/admin/weddings/") and any(part in request.url.path for part in ("/guests", "/couple-account"))
    ):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(api_router)
