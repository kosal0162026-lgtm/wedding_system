from fastapi import APIRouter

from app.api.routes import auth, guests, health, media, public, templates, uploads, weddings
from app.api.routes import couple, couple_accounts

api_router = APIRouter(prefix="/api/v1")
for module in (health, auth, templates, weddings, guests, uploads, media, public, couple, couple_accounts):
    api_router.include_router(module.router)
