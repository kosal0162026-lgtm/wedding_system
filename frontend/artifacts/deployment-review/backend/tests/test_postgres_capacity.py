"""Opt-in concurrency checks using a disposable schema on a test PostgreSQL DB.

Set TEST_POSTGRES_URL to a PostgreSQL test database. No production URL is read.
"""
from concurrent.futures import ThreadPoolExecutor
import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.core.errors import ApiError
from app.db.base import Base
from app.db.seed import create_admin, seed_reference_data
from app.models import Plan, Template, User, Wedding
from app.schemas.wedding import WeddingCreate
from app.services import guests, weddings


@pytest.fixture()
def postgres_wedding():
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("TEST_POSTGRES_URL is required for PostgreSQL concurrency tests")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
            break
    schema = "capacity_test_" + uuid.uuid4().hex
    admin_engine = create_engine(url)
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    factory = sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        Base.metadata.create_all(engine)
        with factory() as db:
            seed_reference_data(db)
            create_admin(db, "Test", "capacity@example.com", "test-password-only-1234")
            admin = db.scalar(select(User))
            plan = db.scalar(select(Plan).where(Plan.name == "pro"))
            plan.guest_limit = 1
            db.commit()
            template = db.scalar(select(Template).where(Template.template_key == "floral"))
            wedding = weddings.create_wedding(db, WeddingCreate(
                slug="capacity-test", plan_id=plan.id, template_id=template.id,
                couple_names="Test Couple",
            ), admin)
            wedding_id = wedding.id
        yield factory, wedding_id
    finally:
        engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()


@pytest.mark.parametrize("import_second", [False, True])
def test_concurrent_add_and_import_cannot_exceed_capacity(postgres_wedding, import_second):
    factory, wedding_id = postgres_wedding
    barrier = threading.Barrier(2)

    def create(index):
        with factory() as db:
            wedding = db.get(Wedding, wedding_id)
            barrier.wait(timeout=10)
            try:
                if index == 1 and import_second:
                    guests.import_guests_csv(db, wedding, b"Second Guest\n")
                else:
                    guests.add_guest(db, wedding, f"Guest {index}")
                return "created"
            except ApiError as error:
                db.rollback()
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, (0, 1)))
    assert sorted(results) == ["created", "guest_limit_exceeded"]
    with factory() as db:
        assert guests.guest_count(db, wedding_id) == 1
