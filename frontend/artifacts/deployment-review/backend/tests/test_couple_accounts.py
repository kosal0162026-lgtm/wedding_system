import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient

from app.core.security import _serializer
from app.db.base import Base
from app.main import app
from conftest import API

PASSWORD = "shared-couple-password"


def account_url(wedding):
    return f"{API}/admin/weddings/{wedding['id']}/couple-account"


def sign_in(email, password=PASSWORD):
    visitor = TestClient(app)
    response = visitor.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    visitor.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return visitor


@pytest.fixture()
def workspace(admin_client, make_wedding):
    wedding = make_wedding(plan="pro", publish=True)
    url = account_url(wedding)
    response = admin_client.post(url, json={"name": "Our couple", "email": "couple@example.com", "password": PASSWORD})
    assert response.status_code == 201, response.text
    visitor = sign_in("COUPLE@example.com")
    yield wedding, url, visitor
    visitor.close()


def test_create_account_and_minimal_wedding(workspace, admin_client):
    wedding, url, visitor = workspace
    account = admin_client.get(url)
    assert account.status_code == 200 and account.headers["cache-control"] == "no-store"
    assert set(account.json()) == {"id", "name", "email", "is_active"}
    assert account.json()["is_active"] is True
    session = visitor.get(f"{API}/auth/me").json()
    assert session["user"]["role"] == "couple"
    response = visitor.get(f"{API}/couple/wedding")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["id"] == wedding["id"]
    assert set(response.json()) == {"id", "couple_names", "wedding_date", "slug", "status"}
    assert "password" not in account.text


def test_account_conflicts_validation_and_updates(workspace, admin_client, make_wedding):
    _, url, visitor = workspace
    body = {"name": "Other couple", "email": "other@example.com", "password": PASSWORD}
    assert admin_client.post(url, json=body).status_code == 409
    other = make_wedding()
    other_url = account_url(other)
    assert admin_client.get(other_url).json() is None
    body["email"] = "COUPLE@example.com"
    assert admin_client.post(other_url, json=body).status_code == 409
    body["email"] = "other@example.com"
    assert admin_client.post(other_url, json={**body, "password": "short"}).status_code == 422
    assert admin_client.post(other_url, json={**body, "role": "super_admin"}).status_code == 422
    assert admin_client.post(other_url, json=body).status_code == 201
    assert admin_client.patch(url, json={"email": "OTHER@example.com"}).status_code == 409
    for changes in ({}, {"email": None}, {"password": PASSWORD}, {"role": "super_admin"}):
        assert admin_client.patch(url, json=changes).status_code == 422
    updated = admin_client.patch(url, json={"name": "Updated couple", "email": "NEW@example.com"})
    assert updated.status_code == 200
    assert updated.json()["email"] == "new@example.com"
    assert visitor.get(f"{API}/auth/me").json()["user"]["name"] == "Updated couple"
    fresh = sign_in("new@example.com")
    assert fresh.post(f"{API}/auth/logout").status_code == 204
    assert fresh.get(f"{API}/auth/me").status_code == 401


def test_reset_and_disable_revoke_existing_sessions(workspace, admin_client, client):
    _, url, visitor = workspace
    assert admin_client.post(url + "/reset-password", json={"password": "a-new-shared-password"}).status_code == 200
    assert visitor.get(f"{API}/auth/me").status_code == 401
    assert visitor.get(f"{API}/couple/guests").status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "couple@example.com", "password": PASSWORD}).status_code == 401
    fresh = sign_in("couple@example.com", "a-new-shared-password")
    assert admin_client.patch(url, json={"is_active": False}).status_code == 200
    assert fresh.get(f"{API}/auth/me").status_code == 401
    disabled = client.post(f"{API}/auth/login", json={"email": "couple@example.com", "password": "a-new-shared-password"})
    unknown = client.post(f"{API}/auth/login", json={"email": "unknown@example.com", "password": PASSWORD})
    assert disabled.status_code == 401 and disabled.json() == unknown.json()
    assert admin_client.patch(url, json={"is_active": True}).status_code == 200
    assert fresh.get(f"{API}/auth/me").status_code == 401
    assert sign_in("couple@example.com", "a-new-shared-password").get(f"{API}/couple/wedding").status_code == 200


def test_couple_cannot_access_any_admin_capability(workspace, admin_client, make_wedding):
    wedding, url, visitor = workspace
    other = make_wedding(plan="pro")
    base = f"{API}/admin/weddings/{wedding['id']}"
    for path in ("/admin/weddings", "/admin/weddings/stats", "/admin/plans", "/templates", f"/admin/weddings/{other['id']}"):
        assert visitor.get(API + path).status_code == 403
    assert visitor.get(url).status_code == 403
    assert visitor.post(url, json={"name": "X", "email": "x@example.com", "password": PASSWORD}).status_code == 403
    assert visitor.patch(url, json={"is_active": False}).status_code == 403
    assert visitor.post(url + "/reset-password", json={"password": PASSWORD}).status_code == 403
    assert visitor.patch(base, json={"slug": "changed", "guest_name_enabled": True}).status_code == 403
    assert visitor.post(base + "/publish").status_code == 403
    assert visitor.delete(base).status_code == 403
    assert visitor.get(base + "/guests/export").status_code == 403
    assert visitor.get(base + "/media").status_code == 403
    assert visitor.post(f"{API}/templates", json={"name": "X", "slug": "x-test", "template_key": "minimal"}).status_code == 403
    assert admin_client.get(f"{API}/couple/wedding").status_code == 403


def test_guest_management_and_other_wedding_isolation(workspace, admin_client, make_wedding, client):
    wedding, _, visitor = workspace
    other = make_wedding(plan="pro", publish=True)
    other_base = f"{API}/admin/weddings/{other['id']}/guests"
    outsider = admin_client.post(other_base, json={"guest_name": "Private guest"}).json()
    for method, suffix, body in (("patch", "", {"guest_name": "Changed"}), ("delete", "", None), ("post", "/rotate-link", None)):
        kwargs = {"json": body} if body else {}
        assert getattr(visitor, method)(f"{API}/couple/guests/{outsider['id']}{suffix}", **kwargs).status_code == 404
    created = visitor.post(f"{API}/couple/guests?wedding_id={other['id']}", json={"guest_name": "Our family", "max_attendees": 4, "wedding_id": other["id"]})
    assert created.status_code == 201
    guest = created.json()
    assert visitor.get(f"{API}/couple/guests?wedding_id={other['id']}").json()["total"] == 1
    assert admin_client.get(other_base).json()["total"] == 1
    path = f"{API}/couple/guests/{guest['id']}"
    answer = {"status": "attending", "attendee_count": 3, "message": "Private wishes"}
    assert client.put(f"{API}/public/guests/{guest['token']}/rsvp", json=answer).status_code == 200
    listed = visitor.get(f"{API}/couple/guests").json()["items"][0]
    assert listed["rsvp_message"] == "Private wishes"
    assert visitor.patch(path, json={"max_attendees": 2}).status_code == 409
    updated = visitor.patch(path, json={"guest_name": "Renamed family", "max_attendees": 3})
    assert updated.status_code == 200
    assert updated.json()["token"] == guest["token"]
    exported = visitor.get(f"{API}/couple/guests/export?wedding_id={other['id']}")
    assert exported.status_code == 200 and exported.headers["cache-control"] == "no-store"
    assert "Private wishes" in exported.text and "Private guest" not in exported.text
    replacement = visitor.post(path + "/rotate-link").json()
    assert replacement["attendee_count"] == 3 and replacement["token"] != guest["token"]
    assert client.get(f"{API}/public/guests/{guest['token']}").status_code == 404
    assert visitor.delete(path).status_code == 204
    assert visitor.get(f"{API}/couple/guests").json()["total"] == 0
    assert admin_client.get(other_base).json()["items"][0]["guest_name"] == "Private guest"


def test_csrf_and_guest_limits(workspace, admin_client, db):
    wedding, _, visitor = workspace
    from app.models import Plan
    plan = db.scalar(sa.select(Plan).where(Plan.name == "pro"))
    plan.guest_limit = 1
    db.commit()
    body = {"guest_name": "One", "max_attendees": 4}
    visitor.headers.pop("X-CSRF-Token")
    assert visitor.post(f"{API}/couple/guests", json=body).status_code == 403
    visitor.headers["X-CSRF-Token"] = visitor.get(f"{API}/auth/me").json()["csrf_token"]
    assert visitor.post(f"{API}/couple/guests", json=body).status_code == 201
    assert visitor.post(f"{API}/couple/guests", json={"guest_name": "Two"}).status_code == 409
    assert visitor.get(f"{API}/couple/guests").json()["limit"] == 1
    # Party size does not consume invitation capacity; guest answers remain private-link-only.
    assert visitor.patch(f"{API}/couple/wedding", json={"slug": "not-allowed"}).status_code == 405


def test_deleting_wedding_disables_account(workspace, admin_client):
    wedding, url, visitor = workspace
    base = f"{API}/admin/weddings/{wedding['id']}"
    assert admin_client.post(base + "/unpublish").status_code == 200
    assert admin_client.delete(base).status_code == 204
    assert visitor.get(f"{API}/auth/me").status_code == 401
    assert visitor.post(f"{API}/auth/login", json={"email": "couple@example.com", "password": PASSWORD}).status_code == 401


def test_existing_admin_cookie_without_version_still_works(admin_client):
    user = admin_client.get(f"{API}/auth/me").json()["user"]
    old = TestClient(app)
    old.cookies.set("wedding_session", _serializer().dumps({"uid": user["id"], "csrf": "old-csrf"}))
    assert old.get(f"{API}/admin/weddings").status_code == 200


def test_account_migration_preserves_admin_wedding_and_guest(db, admin_client, make_wedding):
    wedding = make_wedding(plan="pro")
    guest = admin_client.post(f"{API}/admin/weddings/{wedding['id']}/guests", json={"guest_name": "Existing"}).json()
    path = Path(__file__).parents[1] / "alembic" / "versions" / "0008_couple_accounts.py"
    spec = importlib.util.spec_from_file_location("couple_account_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with db.bind.begin() as connection:
        context = MigrationContext.configure(connection, opts={"target_metadata": Base.metadata})
        with Operations.context(context):
            migration.downgrade()
            migration.upgrade()
        assert connection.exec_driver_sql("SELECT is_active, session_version FROM users").one() == (1, 0)
        assert connection.exec_driver_sql("SELECT couple_user_id FROM weddings").scalar_one() is None
        assert connection.exec_driver_sql("SELECT guest_name FROM guests").scalar_one() == "Existing"
    assert admin_client.get(f"{API}/public/guests/{guest['token']}").status_code == 404  # still a draft
    assert admin_client.get(f"{API}/admin/weddings/{wedding['id']}/guests").json()["items"][0]["token"] == guest["token"]
