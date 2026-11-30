import secrets

from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from app.api.deps import SESSION_COOKIE, CurrentUser, DbSession
from app.core.config import settings
from app.core.errors import ApiError
from app.core.ratelimit import RateLimiter
from app.core.security import (
    DUMMY_HASH,
    create_session_token,
    read_session_token,
    verify_password,
)
from app.models import User
from app.schemas.auth import LoginRequest, SessionOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

# One limiter per email+IP and a wider one per IP, so a single address cannot
# try many different emails either.
_account_limiter = RateLimiter(settings.login_max_attempts, settings.login_window_seconds)
_ip_limiter = RateLimiter(settings.login_max_attempts * 4, settings.login_window_seconds)


@router.post("/login", response_model=SessionOut)
def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> SessionOut:
    ip = request.client.host if request.client else "unknown"
    email = body.email.strip().lower()
    account_key = f"{ip}|{email}"

    if not _account_limiter.allow(account_key) or not _ip_limiter.allow(ip):
        raise ApiError(429, "rate_limited", "Too many sign-in attempts. Wait a few minutes and try again.")

    user = db.scalar(select(User).where(User.email == email))
    # Always verify a hash so unknown emails take as long as known ones.
    password_ok = verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if user is None or not password_ok or not user.is_active or user.role not in {"super_admin", "couple"}:
        _account_limiter.hit(account_key)
        _ip_limiter.hit(ip)
        raise ApiError(401, "invalid_credentials", "The email or password is incorrect.")

    _account_limiter.reset(account_key)
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(str(user.id), csrf, user.session_version),
        max_age=settings.session_max_age_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return SessionOut(user=UserOut.model_validate(user), csrf_token=csrf)


@router.get("/me", response_model=SessionOut)
def me(request: Request, admin: CurrentUser) -> SessionOut:
    # Lets the frontend recover its CSRF token after a page reload.
    data = read_session_token(request.cookies.get(SESSION_COOKIE, ""))
    return SessionOut(user=UserOut.model_validate(admin), csrf_token=str(data["csrf"]) if data else "")


@router.post("/logout", status_code=204)
def logout(response: Response, admin: CurrentUser) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
