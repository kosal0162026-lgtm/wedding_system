import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AdminUser, DbSession
from app.core.errors import ApiError
from app.core.security import hash_password
from app.models import User, Wedding
from app.schemas.couple import AccountCreate, AccountOut, AccountUpdate, PasswordReset
from app.services.weddings import get_wedding

router = APIRouter(prefix="/admin/weddings/{wedding_id}/couple-account", tags=["couple accounts"])


def _account(db, wedding):
    account = db.get(User, wedding.couple_user_id) if wedding.couple_user_id else None
    if account is None or account.role != "couple":
        raise ApiError(404, "couple_account_not_found", "No couple account has been created for this wedding.")
    return account


def _commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "account_conflict", "This email or wedding already has an account.") from None


@router.get("", response_model=AccountOut | None)
def get_account(wedding_id: uuid.UUID, db: DbSession, admin: AdminUser):
    wedding = get_wedding(db, wedding_id)
    return _account(db, wedding) if wedding.couple_user_id else None


@router.post("", response_model=AccountOut, status_code=201)
def create_account(wedding_id: uuid.UUID, body: AccountCreate, db: DbSession, admin: AdminUser):
    wedding = db.scalar(select(Wedding).where(Wedding.id == wedding_id).with_for_update())
    if wedding is None:
        raise ApiError(404, "wedding_not_found", "Wedding not found.")
    if wedding.couple_user_id:
        raise ApiError(409, "account_conflict", "This wedding already has a couple account.")
    email = str(body.email).strip().lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise ApiError(409, "account_conflict", "This email already has an account.")
    account = User(name=body.name, email=email, password_hash=hash_password(body.password), role="couple")
    db.add(account)
    try:
        db.flush()
        wedding.couple_user_id = account.id
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "account_conflict", "This email or wedding already has an account.") from None
    return account


@router.patch("", response_model=AccountOut)
def update_account(wedding_id: uuid.UUID, body: AccountUpdate, db: DbSession, admin: AdminUser):
    account = _account(db, get_wedding(db, wedding_id))
    account = db.scalar(select(User).where(User.id == account.id).with_for_update().execution_options(populate_existing=True))
    changes = body.model_dump(exclude_unset=True)
    if "email" in changes:
        account.email = str(changes["email"]).strip().lower()
    if "name" in changes:
        account.name = changes["name"]
    if "is_active" in changes and changes["is_active"] != account.is_active:
        account.is_active = changes["is_active"]
        account.session_version += 1
    _commit(db)
    return account


@router.post("/reset-password", response_model=AccountOut)
def reset_password(wedding_id: uuid.UUID, body: PasswordReset, db: DbSession, admin: AdminUser):
    account = _account(db, get_wedding(db, wedding_id))
    account = db.scalar(select(User).where(User.id == account.id).with_for_update().execution_options(populate_existing=True))
    account.password_hash = hash_password(body.password)
    account.session_version += 1
    _commit(db)
    return account
