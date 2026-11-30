import csv
import io

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from conftest import API
from app.db.base import Base


@pytest.fixture()
def invitation(admin_client, make_wedding):
    wedding = make_wedding(plan="pro", slug="rsvp-wedding", publish=True)
    base = f"{API}/admin/weddings/{wedding['id']}/guests"
    guest = admin_client.post(base, json={"guest_name": "Family", "max_attendees": 4}).json()
    return wedding, guest, base, f"{API}/public/guests/{guest['token']}/rsvp"


def test_submit_reopen_and_update_without_duplicates(client, admin_client, invitation):
    wedding, guest, base, url = invitation
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"max_attendees": 4, "status": "pending", "attendee_count": 0, "message": None, "updated_at": None}
    answer = {"status": "attending", "attendee_count": 3, "message": "  See you soon!  "}
    for _ in range(2):
        response = client.put(url, json=answer)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["message"] == "See you soon!"
        assert response.json()["updated_at"]
    assert client.get(url).json()["attendee_count"] == 3
    listing = admin_client.get(base).json()
    assert listing["total"] == 1
    assert listing["items"][0]["attendee_count"] == 3
    assert listing["items"][0]["rsvp_message"] == "See you soon!"
    # Public wedding/guest content does not expose RSVP messages or guest lists.
    assert "See you soon!" not in client.get(f"{API}/public/weddings/{wedding['slug']}").text
    assert "See you soon!" not in client.get(f"{API}/public/guests/{guest['token']}").text
    response = client.put(url, json={"status": "declined", "attendee_count": 0, "message": "Sorry!"})
    assert response.status_code == 200
    assert response.json()["attendee_count"] == 0
    assert client.put(url, json={"status": "attending", "attendee_count": 4}).json()["message"] is None


@pytest.mark.parametrize("body", [
    {"status": "attending", "attendee_count": 0},
    {"status": "attending", "attendee_count": 5},
    {"status": "attending", "attendee_count": -1},
    {"status": "attending", "attendee_count": 1.5},
    {"status": "attending", "attendee_count": True},
    {"status": "attending", "attendee_count": "2"},
    {"status": "declined", "attendee_count": 1},
    {"status": "pending", "attendee_count": 0},
    {"status": "attending", "attendee_count": 1, "message": "x" * 1001},
])
def test_invalid_responses_do_not_change_saved_answer(client, invitation, body):
    url = invitation[3]
    assert client.put(url, json=body).status_code == 422
    assert client.get(url).json()["status"] == "pending"


def test_capacity_edits_and_name_compatibility(client, admin_client, invitation):
    _, guest, base, url = invitation
    client.put(url, json={"status": "attending", "attendee_count": 3})
    path = f"{base}/{guest['id']}"
    assert admin_client.patch(path, json={"max_attendees": 2}).status_code == 409
    assert admin_client.patch(path, json={"max_attendees": 3}).status_code == 200
    renamed = admin_client.patch(path, json={"guest_name": "New family"}).json()
    assert renamed["token"] == guest["token"]
    assert renamed["max_attendees"] == 3
    for value in (0, -1, 1.5, True, None):
        assert admin_client.patch(path, json={"max_attendees": value}).status_code == 422
    assert admin_client.patch(path, json={}).status_code == 422
    assert admin_client.patch(path, json={"guest_name": None}).status_code == 422
    # Fresh response uses the current maximum, not an earlier page load's maximum.
    assert client.put(url, json={"status": "attending", "attendee_count": 4}).status_code == 422


def test_rotation_deletion_and_isolation(client, admin_client, make_wedding, invitation):
    _, guest, base, url = invitation
    client.put(url, json={"status": "attending", "attendee_count": 2})
    other = make_wedding(plan="pro", slug="other-rsvp", publish=True)
    assert admin_client.patch(f"{API}/admin/weddings/{other['id']}/guests/{guest['id']}", json={"max_attendees": 10}).status_code == 404
    replacement = admin_client.post(f"{base}/{guest['id']}/rotate-link").json()
    assert client.get(url).status_code == 404
    assert client.put(url, json={"status": "declined", "attendee_count": 0}).status_code == 404
    new_url = f"{API}/public/guests/{replacement['token']}/rsvp"
    assert client.get(new_url).json()["attendee_count"] == 2
    assert admin_client.delete(f"{base}/{guest['id']}").status_code == 204
    assert client.get(new_url).status_code == 404
    assert admin_client.get(base).json()["total"] == 0


def test_unpublished_and_invalid_links(client, admin_client, invitation):
    wedding, _, _, url = invitation
    for action in ("unpublish", "publish", "archive"):
        assert admin_client.post(f"{API}/admin/weddings/{wedding['id']}/{action}").status_code == 200
        expected = 200 if action == "publish" else 404
        assert client.get(url).status_code == expected
        assert client.put(url, json={"status": "declined", "attendee_count": 0}).status_code == expected
    for token in ("short", "!" * 30, "a" * 43):
        path = f"{API}/public/guests/{token}/rsvp"
        assert client.get(path).json()["error"]["code"] == "invitation_not_found"
        assert client.put(path, json={"status": "declined", "attendee_count": 0}).status_code == 404


def test_csv_defaults_and_private_export(client, admin_client, invitation):
    _, _, base, url = invitation
    response = admin_client.post(base + "/import", files={"file": ("guests.csv", b"guest_name\nAlice\nBob\n", "text/csv")})
    assert response.status_code == 200
    created = admin_client.post(base, json={"guest_name": "One person"}).json()
    assert created["max_attendees"] == 1 and created["rsvp_status"] == "pending"
    listing = admin_client.get(base).json()["items"]
    assert all(g["max_attendees"] == 1 for g in listing if g["guest_name"] != "Family")
    client.put(url, json={"status": "declined", "attendee_count": 0, "message": "=FORMULA()"})
    exported = admin_client.get(base + "/export")
    rows = list(csv.DictReader(io.StringIO(exported.content.decode("utf-8-sig"))))
    family = next(row for row in rows if row["guest_name"] == "Family")
    assert family["rsvp_message"] == "'=FORMULA()"
    assert family["rsvp_status"] == "declined"
    assert family["rsvp_updated_at"]
    assert client.get(base).status_code == 401
    assert client.get(base + "/export").status_code == 401


def test_migration_preserves_existing_guest_links():
    from pathlib import Path
    import importlib.util

    path = Path(__file__).parents[1] / "alembic" / "versions" / "0007_guest_rsvp.py"
    spec = importlib.util.spec_from_file_location("guest_rsvp_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE guests (id VARCHAR PRIMARY KEY, guest_name VARCHAR NOT NULL, token_hash VARCHAR NOT NULL)")
        connection.exec_driver_sql("INSERT INTO guests VALUES ('existing', 'Existing family', 'unchanged-token-hash')")
        context = MigrationContext.configure(connection, opts={"target_metadata": Base.metadata})
        with Operations.context(context):
            migration.upgrade()
        row = connection.execute(sa.text("SELECT * FROM guests")).mappings().one()
        assert row["token_hash"] == "unchanged-token-hash"
        assert row["max_attendees"] == 1
        assert row["rsvp_status"] == "pending" and row["attendee_count"] == 0
        assert row["rsvp_message"] is None and row["rsvp_updated_at"] is None
        with Operations.context(context):
            migration.downgrade()
        assert connection.exec_driver_sql("SELECT token_hash FROM guests").scalar_one() == "unchanged-token-hash"
    engine.dispose()
