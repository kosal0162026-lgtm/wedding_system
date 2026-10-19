import hmac
import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import read_session_token
from app.db.session import get_db
from app.models import User

SESSION_COOKIE = "wedding_session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DbSession = Annotated[Session, Depends(get_db)]


def get_current_admin(request: Request, db: DbSession) -> User:
    """Require a signed-in Super Admin and, for writes, a matching CSRF token."""
    token = request.cookies.get(SESSION_COOKIE)
    data = read_session_token(token) if token else None
    if data is None:
        raise ApiError(401, "unauthorized", "Sign in to continue.")

    try:
        user = db.get(User, uuid.UUID(str(data["uid"])))
    except ValueError:
        user = None
    if user is None or user.role != "super_admin":
        raise ApiError(401, "unauthorized", "Sign in to continue.")

    if request.method not in SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not hmac.compare_digest(sent, str(data["csrf"])):
            raise ApiError(403, "csrf_failed", "The session check failed. Reload the page and try again.")
    return user


AdminUser = Annotated[User, Depends(get_current_admin)]
