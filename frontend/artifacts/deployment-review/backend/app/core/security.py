import base64
import hashlib
import hmac
import uuid
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.config import settings

_hasher = PasswordHasher()

# Verified against when the email is unknown, so unknown and known emails take
# about the same time to reject.
DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# --- Admin sessions: signed, expiring token kept in an HTTP-only cookie -----


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="admin-session")


def create_session_token(user_id: str, csrf: str, session_version: int = 0) -> str:
    return _serializer().dumps({"uid": user_id, "csrf": csrf, "version": session_version})


def read_session_token(token: str) -> dict[str, Any] | None:
    try:
        data = _serializer().loads(token, max_age=settings.session_max_age_seconds)
    except BadSignature:  # also covers SignatureExpired
        return None
    if not isinstance(data, dict) or "uid" not in data or "csrf" not in data:
        return None
    return data


# --- Guest links ------------------------------------------------------------
# A guest token is HMAC(secret, guest id + version). It is long, random-looking
# and unguessable without the secret, so the database only needs its SHA-256
# hash for lookups, yet the admin can always show the link again. Bumping the
# guest's token_version issues a new link and invalidates the old one.


def make_guest_token(guest_id: uuid.UUID, version: int) -> str:
    message = f"guest:{guest_id}:{version}".encode()
    digest = hmac.new(settings.secret_key.encode(), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
