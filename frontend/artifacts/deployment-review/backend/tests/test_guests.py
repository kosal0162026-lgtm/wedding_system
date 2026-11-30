import pytest
from sqlalchemy import select

from app.models import Plan
from conftest import API


def guests_url(wedding: dict, suffix: str = "") -> str:
    return f"{API}/admin/weddings/{wedding['id']}/guests{suffix}"


def csv_file(text: str | bytes, encoding: str = "utf-8-sig") -> dict:
    data = text if isinstance(text, bytes) else text.encode(encoding)
    return {"file": ("guests.csv", data, "text/csv")}


@pytest.fixture()
def pro(make_wedding):
    return make_wedding(plan="pro", slug="pro-couple", publish=True)


# --- Plan rules -------------------------------------------------------------


def test_superadmin_can_use_guest_features_on_normal_plan(admin_client, make_wedding):
    normal = make_wedding(plan="normal")
    assert admin_client.get(guests_url(normal)).status_code == 200
    assert admin_client.post(guests_url(normal), json={"guest_name": "Chan"}).status_code == 201
    assert admin_client.post(guests_url(normal, "/import"), files=csv_file("Dara\n")).status_code == 200
    assert admin_client.get(guests_url(normal, "/export")).status_code == 200


def test_guest_routes_require_admin(client, pro):
    assert client.get(guests_url(pro)).status_code == 401
    assert client.post(guests_url(pro), json={"guest_name": "Chan"}).status_code == 401
    assert client.get(guests_url(pro, "/export")).status_code == 401


def test_cannot_move_a_wedding_with_guests_to_normal(admin_client, ids, pro):
    admin_client.post(guests_url(pro), json={"guest_name": "Chan"})
    response = admin_client.patch(
        f"{API}/admin/weddings/{pro['id']}", json={"plan_id": ids.plans["normal"]}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "guests_exist"


def test_guest_limit_is_enforced(admin_client, db, pro):
    plan = db.scalar(select(Plan).where(Plan.name == "pro"))
    plan.guest_limit = 2
    db.commit()

    assert admin_client.post(guests_url(pro), json={"guest_name": "One"}).status_code == 201
    assert admin_client.post(guests_url(pro), json={"guest_name": "Two"}).status_code == 201
    third = admin_client.post(guests_url(pro), json={"guest_name": "Three"})
    assert third.status_code == 409
    assert third.json()["error"]["code"] == "guest_limit_exceeded"

    listing = admin_client.get(guests_url(pro)).json()
    assert listing["total"] == 2 and listing["limit"] == 2


# --- Add, rename, delete ----------------------------------------------------


def test_add_guest_returns_a_private_link(admin_client, pro):
    response = admin_client.post(guests_url(pro), json={"guest_name": "  Lim   Sokha "})
    assert response.status_code == 201
    guest = response.json()
    assert guest["guest_name"] == "Lim Sokha"  # extra spaces are cleaned up
    assert len(guest["token"]) >= 20
    assert guest["link_path"] == f"/g/{guest['token']}"
    assert "token_hash" not in guest


def test_guest_tokens_are_unique(admin_client, pro):
    first = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    second = admin_client.post(guests_url(pro), json={"guest_name": "Bob"}).json()
    assert first["token"] != second["token"]


def test_list_shows_the_same_links_every_time(admin_client, pro):
    added = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    listed = admin_client.get(guests_url(pro)).json()["items"][0]
    assert listed["token"] == added["token"]


def test_khmer_names_are_supported(admin_client, pro):
    response = admin_client.post(guests_url(pro), json={"guest_name": "លោក សុខ សុភា"})
    assert response.status_code == 201
    assert response.json()["guest_name"] == "លោក សុខ សុភា"


def test_invalid_guest_names_are_rejected(admin_client, pro):
    for name in ("", "   ", "x" * 161, "bad\x00name"):
        response = admin_client.post(guests_url(pro), json={"guest_name": name})
        assert response.status_code == 422, repr(name)


def test_duplicate_names_are_rejected_ignoring_case(admin_client, pro):
    admin_client.post(guests_url(pro), json={"guest_name": "Chan Dara"})
    response = admin_client.post(guests_url(pro), json={"guest_name": "chan  DARA"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_guest"


def test_same_name_is_allowed_in_different_weddings(admin_client, make_wedding, pro):
    other = make_wedding(plan="pro", slug="other-pro")
    assert admin_client.post(guests_url(pro), json={"guest_name": "Chan"}).status_code == 201
    assert admin_client.post(guests_url(other), json={"guest_name": "Chan"}).status_code == 201


def test_rename_guest_keeps_the_link(admin_client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    response = admin_client.patch(guests_url(pro, f"/{guest['id']}"), json={"guest_name": "Alice Chan"})
    assert response.status_code == 200
    assert response.json()["guest_name"] == "Alice Chan"
    assert response.json()["token"] == guest["token"]


def test_rename_cannot_clash_with_another_guest(admin_client, pro):
    admin_client.post(guests_url(pro), json={"guest_name": "Alice"})
    bob = admin_client.post(guests_url(pro), json={"guest_name": "Bob"}).json()
    response = admin_client.patch(guests_url(pro, f"/{bob['id']}"), json={"guest_name": "ALICE"})
    assert response.status_code == 409


def test_delete_guest_breaks_their_link(admin_client, client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    assert client.get(f"{API}/public/guests/{guest['token']}").status_code == 200

    assert admin_client.delete(guests_url(pro, f"/{guest['id']}")).status_code == 204
    assert admin_client.get(guests_url(pro)).json()["total"] == 0
    assert client.get(f"{API}/public/guests/{guest['token']}").status_code == 404


def test_guest_from_another_wedding_is_not_found(admin_client, make_wedding, pro):
    other = make_wedding(plan="pro", slug="other-pro")
    guest = admin_client.post(guests_url(other), json={"guest_name": "Alice"}).json()
    path = guests_url(pro, f"/{guest['id']}")

    assert admin_client.patch(path, json={"guest_name": "Hacked"}).status_code == 404
    assert admin_client.delete(path).status_code == 404
    assert admin_client.post(f"{path}/rotate-link").status_code == 404
    # The guest is untouched.
    assert admin_client.get(guests_url(other)).json()["items"][0]["guest_name"] == "Alice"


def test_rotate_link_replaces_the_old_one(admin_client, client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    response = admin_client.post(guests_url(pro, f"/{guest['id']}/rotate-link"))
    assert response.status_code == 200
    new_token = response.json()["token"]
    assert new_token != guest["token"]

    assert client.get(f"{API}/public/guests/{guest['token']}").status_code == 404
    assert client.get(f"{API}/public/guests/{new_token}").status_code == 200
    # Listing shows the new link.
    assert admin_client.get(guests_url(pro)).json()["items"][0]["token"] == new_token


# --- CSV import and export --------------------------------------------------


def test_import_csv_with_header(admin_client, pro):
    rows = "guest_name\nសុខ សុភា\nDara\ndara\n\n" + ("x" * 200) + "\nVanna\n"
    response = admin_client.post(guests_url(pro, "/import"), files=csv_file(rows))
    assert response.status_code == 200
    result = response.json()
    assert result["created"] == 3  # Khmer name, Dara, Vanna
    assert result["skipped_duplicates"] == 1
    assert result["invalid_rows"] == 1
    assert len(result["errors"]) == 1 and "Row 6" in result["errors"][0]
    assert admin_client.get(guests_url(pro)).json()["total"] == 3


def test_import_csv_without_header_uses_first_column(admin_client, pro):
    response = admin_client.post(
        guests_url(pro, "/import"), files=csv_file("Alice,extra\nBob,extra\n")
    )
    assert response.json()["created"] == 2


def test_import_finds_the_name_column_by_header(admin_client, pro):
    response = admin_client.post(
        guests_url(pro, "/import"), files=csv_file("phone,Name\n012,Alice\n013,Bob\n")
    )
    assert response.json()["created"] == 2
    names = {g["guest_name"] for g in admin_client.get(guests_url(pro)).json()["items"]}
    assert names == {"Alice", "Bob"}


def test_import_skips_guests_that_already_exist(admin_client, pro):
    admin_client.post(guests_url(pro), json={"guest_name": "Alice"})
    result = admin_client.post(
        guests_url(pro, "/import"), files=csv_file("name\nalice\nBob\n")
    ).json()
    assert result["created"] == 1 and result["skipped_duplicates"] == 1


def test_import_is_all_or_nothing_when_over_the_limit(admin_client, db, pro):
    plan = db.scalar(select(Plan).where(Plan.name == "pro"))
    plan.guest_limit = 2
    db.commit()

    response = admin_client.post(
        guests_url(pro, "/import"), files=csv_file("name\nA one\nB two\nC three\n")
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "guest_limit_exceeded"
    assert admin_client.get(guests_url(pro)).json()["total"] == 0


def test_import_rejects_files_that_are_not_utf8(admin_client, pro):
    response = admin_client.post(
        guests_url(pro, "/import"), files=csv_file("name\nJosé\n", encoding="latin-1")
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_csv"


def test_import_rejects_large_files_and_too_many_rows(admin_client, pro):
    too_big = admin_client.post(guests_url(pro, "/import"), files=csv_file(b"a" * (1024 * 1024 + 10)))
    assert too_big.status_code == 413

    many = "name\n" + "\n".join(f"Guest {i}" for i in range(2001))
    too_many = admin_client.post(guests_url(pro, "/import"), files=csv_file(many))
    assert too_many.status_code == 422
    assert too_many.json()["error"]["code"] == "too_many_rows"


def test_export_contains_names_and_full_links(admin_client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "សុខ សុភា"}).json()
    response = admin_client.get(guests_url(pro, "/export"))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "pro-couple-guest-links.csv" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"\xef\xbb\xbf")  # BOM so Excel reads Khmer

    text = response.content.decode("utf-8-sig")
    assert text.splitlines()[0] == "guest_name,link,max_attendees,rsvp_status,attendee_count,rsvp_message,rsvp_updated_at"
    assert f"សុខ សុភា,https://invite.test/g/{guest['token']}" in text


def test_export_neutralises_spreadsheet_formulas(admin_client, pro):
    admin_client.post(guests_url(pro), json={"guest_name": "=HYPERLINK(1)"})
    text = admin_client.get(guests_url(pro, "/export")).content.decode("utf-8-sig")
    assert "'=HYPERLINK(1)" in text


# --- Public guest invitation -----------------------------------------------


def test_guest_link_shows_the_guest_name(admin_client, client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Lim Sokha"}).json()
    admin_client.post(guests_url(pro), json={"guest_name": "Someone Else"})
    admin_client.patch(f"{API}/admin/weddings/{pro['id']}", json={"guest_name_enabled": True})

    response = client.get(f"{API}/public/guests/{guest['token']}")
    assert response.status_code == 200
    body = response.json()
    assert body["guest_name"] == "Lim Sokha"
    assert body["slug"] == "pro-couple"
    assert "Someone Else" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-robots-tag"] == "noindex, nofollow"


def test_guest_link_hides_name_when_personalization_is_disabled(admin_client, client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Lim Sokha"}).json()
    response = client.get(f"{API}/public/guests/{guest['token']}")
    assert response.status_code == 200
    assert response.json()["guest_name"] is None


def test_normal_guest_link_is_publicly_personalized(admin_client, client, make_wedding):
    normal = make_wedding(plan="normal", slug="normal-couple", publish=True)
    guest = admin_client.post(guests_url(normal), json={"guest_name": "Dara Sokha"}).json()
    admin_client.patch(f"{API}/admin/weddings/{normal['id']}", json={"guest_name_enabled": True})

    response = client.get(f"{API}/public/guests/{guest['token']}")
    assert response.status_code == 200
    assert response.json()["guest_name"] == "Dara Sokha"


def test_guest_link_is_hidden_until_the_wedding_is_published(admin_client, client, make_wedding):
    draft = make_wedding(plan="pro", slug="draft-pro")
    guest = admin_client.post(guests_url(draft), json={"guest_name": "Alice"}).json()
    path = f"{API}/public/guests/{guest['token']}"

    assert client.get(path).status_code == 404
    admin_client.post(f"{API}/admin/weddings/{draft['id']}/publish")
    assert client.get(path).status_code == 200
    admin_client.post(f"{API}/admin/weddings/{draft['id']}/archive")
    assert client.get(path).status_code == 404


def test_invalid_tokens_reveal_nothing(client, admin_client, pro):
    guest = admin_client.post(guests_url(pro), json={"guest_name": "Alice"}).json()
    valid_looking_but_wrong = guest["token"][:-2] + ("AA" if guest["token"][-2:] != "AA" else "BB")

    responses = [
        client.get(f"{API}/public/guests/{token}")
        for token in ("short", "a" * 43, valid_looking_but_wrong, "!" * 30)
    ]
    for response in responses:
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "invitation_not_found"
    # Every failure looks the same, so a visitor cannot tell what exists.
    assert len({r.text for r in responses}) == 1
