"""Shared test setup.

Tests run against an in-memory SQLite database, so PostgreSQL is not needed.
The environment is set before the app is imported, because settings are read
once at import time.
"""
import itertools
import os
from types import SimpleNamespace

os.environ["ENVIRONMENT"] = "development"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789abcdef"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["COOKIE_SECURE"] = "false"
os.environ["PUBLIC_BASE_URL"] = "https://invite.test"
for _name in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"):
    os.environ[_name] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.routes import auth as auth_routes  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.seed import create_admin, seed_reference_data  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "correct-horse-battery"


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def seeded(db):
    seed_reference_data(db)
    create_admin(db, "Test Admin", ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture()
def api(session_factory):
    """Point the app at the test database and clear the login rate limits."""

    def override_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    auth_routes._account_limiter._hits.clear()
    auth_routes._ip_limiter._hits.clear()
    yield
    app.dependency_overrides.clear()


@pytest.fixture()
def client(api, seeded):
    """A visitor who is not signed in."""
    return TestClient(app)


def _sign_in(test_client: TestClient) -> str:
    response = test_client.post(
        f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


@pytest.fixture()
def session_client(api, seeded):
    """Signed in, but does not send the CSRF header by itself."""
    test_client = TestClient(app)
    _sign_in(test_client)
    return test_client


@pytest.fixture()
def admin_client(api, seeded):
    """Signed in and sending the CSRF header on every request."""
    test_client = TestClient(app)
    test_client.headers["X-CSRF-Token"] = _sign_in(test_client)
    return test_client


@pytest.fixture()
def ids(admin_client):
    plans = {p["name"]: p["id"] for p in admin_client.get(f"{API}/admin/plans").json()}
    templates = {t["template_key"]: t["id"] for t in admin_client.get(f"{API}/templates").json()}
    return SimpleNamespace(plans=plans, templates=templates)


@pytest.fixture()
def make_wedding(admin_client, ids):
    counter = itertools.count(1)

    def _make(plan: str = "normal", publish: bool = False, **overrides) -> dict:
        body = {
            "slug": f"sok-dara-{next(counter)}",
            "plan_id": ids.plans[plan],
            "template_id": ids.templates["floral"],
            "couple_names": "Sok & Dara",
            "wedding_date": "2026-12-20",
            "venue_name": "Grand Hall",
        }
        body.update(overrides)
        response = admin_client.post(f"{API}/admin/weddings", json=body)
        assert response.status_code == 201, response.text
        wedding = response.json()
        if publish:
            response = admin_client.post(f"{API}/admin/weddings/{wedding['id']}/publish")
            assert response.status_code == 200, response.text
            wedding = response.json()
        return wedding

    return _make
