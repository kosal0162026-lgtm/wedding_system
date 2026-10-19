from fastapi import APIRouter

from app.api.routes import auth, guests, health, public, templates, uploads, weddings

api_router = APIRouter(prefix="/api/v1")
for module in (health, auth, templates, weddings, guests, uploads, public):
    api_router.include_router(module.router)
