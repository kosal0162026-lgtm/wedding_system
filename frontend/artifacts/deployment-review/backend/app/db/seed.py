"""Seed plans, templates and the Super Admin.

Run once after migrating:  python -m app.db.seed

Safe to re-run: existing rows are left untouched, so prices or limits you
changed later are not overwritten.
"""
from decimal import Decimal
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Plan, Template, User

# Starting values to test, not market averages. Confirm before selling.
PLANS = [
    {"name": "normal", "price": Decimal("25.00"), "guest_limit": None},
    {"name": "pro", "price": Decimal("45.00"), "guest_limit": 200},
]

TEMPLATES = [
    {"name": "Traditional", "slug": "traditional", "template_key": "traditional", "guest_name_supported": False},
    {"name": "Floral", "slug": "floral", "template_key": "floral", "guest_name_supported": True},
    {"name": "Minimal", "slug": "minimal", "template_key": "minimal", "guest_name_supported": False},
    {"name": "Blue invitation", "slug": "blue-invitation", "template_key": "blue_invitation", "guest_name_supported": True},
    {"name": "Pink invitation", "slug": "pink-invitation", "template_key": "pink_invitation", "guest_name_supported": True},
    {"name": "Crimson Palette invitation", "slug": "crimson-invitation", "template_key": "crimson_invitation", "guest_name_supported": True},
]


def seed_reference_data(db: Session) -> None:
    for plan in PLANS:
        if not db.scalar(select(Plan).where(Plan.name == plan["name"])):
            db.add(Plan(**plan))
    for template in TEMPLATES:
        if not db.scalar(select(Template).where(Template.template_key == template["template_key"])):
            db.add(Template(**template))
    db.commit()


def create_admin(db: Session, name: str, email: str, password: str) -> bool:
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        return False
    if len(password) < 12:
        raise SystemExit("The admin password must be at least 12 characters.")
    db.add(User(name=name, email=email, password_hash=hash_password(password), role="super_admin"))
    db.commit()
    return True


def main() -> None:
    with SessionLocal() as db:
        seed_reference_data(db)
        print("Plans and templates are ready.")

        email = settings.seed_admin_email or input("Super Admin email: ")
        password = settings.seed_admin_password or getpass("Super Admin password (12+ chars): ")
        if create_admin(db, settings.seed_admin_name, email, password):
            print(f"Created Super Admin {email.strip().lower()}.")
        else:
            print("A Super Admin with that email already exists. Nothing changed.")


if __name__ == "__main__":
    main()
