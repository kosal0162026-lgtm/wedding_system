from conftest import API


def test_create_wedding_defaults_to_draft_and_keeps_the_agreed_price(admin_client, make_wedding):
    wedding = make_wedding(plan="pro")
    assert wedding["status"] == "draft"
    assert wedding["published_at"] is None
    assert wedding["language"] == "bilingual"
    assert wedding["plan"]["name"] == "pro"
    assert wedding["template"]["template_key"] == "floral"
    assert wedding["plan_price_at_purchase"] == 45.0


def test_create_wedding_can_override_the_price(make_wedding):
    wedding = make_wedding(plan="pro", plan_price_at_purchase="39.50")
    assert wedding["plan_price_at_purchase"] == 39.5


def test_create_wedding_stores_flexible_content(make_wedding):
    wedding = make_wedding(
        content={
            "greeting": {"en": "Join us", "km": "សូមអញ្ជើញ"},
            "gallery": ["https://res.cloudinary.com/demo/image/upload/a.jpg"],
            "events": [{"title": {"en": "Ceremony"}, "starts_at": "2026-12-20T09:00:00Z"}],
        }
    )
    assert wedding["content"]["greeting"]["km"] == "សូមអញ្ជើញ"
    assert len(wedding["content"]["events"]) == 1


def test_duplicate_slug_is_rejected(admin_client, make_wedding, ids):
    first = make_wedding()
    response = admin_client.post(
        f"{API}/admin/weddings",
        json={
            "slug": first["slug"],
            "plan_id": ids.plans["normal"],
            "template_id": ids.templates["floral"],
            "couple_names": "Other Couple",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slug_taken"


def test_invalid_input_is_rejected(admin_client, ids):
    base = {
        "slug": "valid-slug",
        "plan_id": ids.plans["normal"],
        "template_id": ids.templates["floral"],
        "couple_names": "Sok & Dara",
    }
    bad_values = [
        {"slug": "Has Spaces"},
        {"slug": "ab"},
        {"slug": "-leading-dash"},
        {"couple_names": ""},
        {"map_url": "http://insecure.example.com"},
        {"map_url": "javascript:alert(1)"},
        {"language": "fr"},
        {"content": {"unknown_section": "x"}},
        {"content": {"hero_photo": "data:text/html,<script>"}},
    ]
    for change in bad_values:
        response = admin_client.post(f"{API}/admin/weddings", json={**base, **change})
        assert response.status_code == 422, change
        assert response.json()["error"]["code"] == "validation_error"


def test_wedding_needs_an_active_plan_and_template(admin_client, make_wedding, ids):
    template_id = ids.templates["minimal"]
    admin_client.patch(f"{API}/templates/{template_id}", json={"is_active": False})
    response = admin_client.post(
        f"{API}/admin/weddings",
        json={
            "slug": "needs-template",
            "plan_id": ids.plans["normal"],
            "template_id": template_id,
            "couple_names": "A & B",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_template"


def test_get_and_update_wedding(admin_client, make_wedding):
    wedding = make_wedding()
    url = f"{API}/admin/weddings/{wedding['id']}"

    assert admin_client.get(url).json()["couple_names"] == "Sok & Dara"

    response = admin_client.patch(
        url, json={"couple_names": "Sok & Dara Chan", "venue_name": None, "language": "km"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["couple_names"] == "Sok & Dara Chan"
    assert body["venue_name"] is None
    assert body["language"] == "km"
    # Fields that were not sent stay as they were.
    assert body["wedding_date"] == "2026-12-20"


def test_unknown_wedding_is_404(admin_client):
    response = admin_client.get(f"{API}/admin/weddings/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "wedding_not_found"


def test_slug_can_change_until_the_first_publish(admin_client, make_wedding):
    wedding = make_wedding()
    url = f"{API}/admin/weddings/{wedding['id']}"

    renamed = admin_client.patch(url, json={"slug": "new-link-name"})
    assert renamed.status_code == 200
    assert renamed.json()["slug"] == "new-link-name"

    admin_client.post(f"{url}/publish")
    locked = admin_client.patch(url, json={"slug": "another-name"})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "slug_locked"

    # Unpublishing does not unlock it: the link may already be shared.
    admin_client.post(f"{url}/unpublish")
    assert admin_client.patch(url, json={"slug": "another-name"}).status_code == 409


def test_cannot_take_another_weddings_slug(admin_client, make_wedding):
    first = make_wedding()
    second = make_wedding()
    response = admin_client.patch(
        f"{API}/admin/weddings/{second['id']}", json={"slug": first["slug"]}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slug_taken"


def test_publish_lists_missing_details(admin_client, make_wedding):
    wedding = make_wedding(wedding_date=None, venue_name=None)
    response = admin_client.post(f"{API}/admin/weddings/{wedding['id']}/publish")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "not_ready"
    assert {d["field"] for d in error["details"]} == {"wedding_date", "venue_name"}


def test_status_lifecycle(admin_client, make_wedding):
    wedding = make_wedding()
    url = f"{API}/admin/weddings/{wedding['id']}"

    published = admin_client.post(f"{url}/publish").json()
    assert published["status"] == "published"
    assert published["published_at"]
    # Read it back from the database: SQLite drops the time zone on reload, so
    # comparing against the publish response itself would not match.
    first_published_at = admin_client.get(url).json()["published_at"]

    assert admin_client.post(f"{url}/unpublish").json()["status"] == "draft"
    assert admin_client.post(f"{url}/archive").json()["status"] == "archived"
    assert admin_client.post(f"{url}/restore").json()["status"] == "draft"

    # Publishing again keeps the original publish time.
    again = admin_client.post(f"{url}/publish").json()
    assert again["published_at"] == first_published_at


def test_invalid_status_changes_are_rejected(admin_client, make_wedding):
    wedding = make_wedding()
    url = f"{API}/admin/weddings/{wedding['id']}"

    for action in ("unpublish", "restore"):
        response = admin_client.post(f"{url}/{action}")
        assert response.status_code == 409, action
        assert response.json()["error"]["code"] == "invalid_status_change"

    admin_client.post(f"{url}/publish")
    assert admin_client.post(f"{url}/publish").status_code == 409


def test_list_filters_and_pagination(admin_client, make_wedding):
    published = make_wedding(couple_names="Vanna & Sophea", slug="vanna-sophea")
    make_wedding(plan="pro", couple_names="Sok & Dara", slug="sok-dara")
    make_wedding(couple_names="Rith & Mony", slug="rith-mony")
    admin_client.post(f"{API}/admin/weddings/{published['id']}/publish")

    def listing(query: str = "") -> dict:
        response = admin_client.get(f"{API}/admin/weddings{query}")
        assert response.status_code == 200
        return response.json()

    assert listing()["total"] == 3
    assert listing("?plan=pro")["total"] == 1
    assert listing("?status=published")["items"][0]["slug"] == "vanna-sophea"
    assert listing("?status=archived")["total"] == 0
    assert [w["slug"] for w in listing("?q=rith")["items"]] == ["rith-mony"]

    page = listing("?limit=2&offset=0")
    assert len(page["items"]) == 2 and page["total"] == 3
    assert len(listing("?limit=2&offset=2")["items"]) == 1


def test_search_treats_wildcards_as_plain_text(admin_client, make_wedding):
    make_wedding(slug="plain-slug")
    assert admin_client.get(f"{API}/admin/weddings?q=%25").json()["total"] == 0
    assert admin_client.get(f"{API}/admin/weddings?q=_").json()["total"] == 0


def test_list_rejects_bad_parameters(admin_client):
    assert admin_client.get(f"{API}/admin/weddings?limit=0").status_code == 422
    assert admin_client.get(f"{API}/admin/weddings?limit=1000").status_code == 422
    assert admin_client.get(f"{API}/admin/weddings?status=deleted").status_code == 422


def test_dashboard_stats(admin_client, make_wedding):
    assert admin_client.get(f"{API}/admin/weddings/stats").json() == {
        "total": 0,
        "by_status": {"draft": 0, "published": 0, "archived": 0},
        "by_plan": {"normal": 0, "pro": 0},
    }

    make_wedding()
    make_wedding(plan="pro", publish=True)
    stats = admin_client.get(f"{API}/admin/weddings/stats").json()
    assert stats["total"] == 2
    assert stats["by_status"] == {"draft": 1, "published": 1, "archived": 0}
    assert stats["by_plan"] == {"normal": 1, "pro": 1}


# --- Public invitation ------------------------------------------------------


def test_public_invitation_only_shows_published_weddings(admin_client, client, make_wedding):
    wedding = make_wedding(slug="public-couple")
    url = f"{API}/admin/weddings/{wedding['id']}"
    public = f"{API}/public/weddings/public-couple"

    assert client.get(public).status_code == 404  # draft

    admin_client.post(f"{url}/publish")
    response = client.get(public)
    assert response.status_code == 200
    assert response.headers["x-robots-tag"] == "noindex, nofollow"

    admin_client.post(f"{url}/unpublish")
    assert client.get(public).status_code == 404

    admin_client.post(f"{url}/publish")
    admin_client.post(f"{url}/archive")
    assert client.get(public).status_code == 404


def test_public_invitation_exposes_only_invitation_fields(client, make_wedding):
    make_wedding(slug="shown-couple", publish=True)
    body = client.get(f"{API}/public/weddings/shown-couple").json()
    assert set(body) == {
        "slug",
        "template_key",
        "couple_names",
        "wedding_date",
        "venue_name",
        "venue_address",
        "map_url",
        "language",
        "content",
        "guest_name",
    }
    assert body["template_key"] == "floral"
    assert body["guest_name"] is None


def test_public_slug_lookup_ignores_case_and_hides_missing_weddings(client, make_wedding):
    make_wedding(slug="mixed-case", publish=True)
    assert client.get(f"{API}/public/weddings/MIXED-case").status_code == 200

    missing = client.get(f"{API}/public/weddings/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "invitation_not_found"
