import hashlib

from app.core.config import settings
from conftest import API


def test_list_templates_returns_the_seeded_active_templates(admin_client):
    response = admin_client.get(f"{API}/templates")
    assert response.status_code == 200
    assert {t["template_key"] for t in response.json()} == {
        "traditional",
        "floral",
        "minimal",
        "blue_invitation",
        "pink_invitation",
        "crimson_invitation",
    }


def test_create_template_with_an_existing_key_conflicts(admin_client):
    # Every supported key is seeded, and template_key is unique.
    response = admin_client.post(
        f"{API}/templates",
        json={"name": "Minimal two", "slug": "minimal-two", "template_key": "minimal"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "template_exists"


def test_create_template_rejects_unknown_key_and_bad_urls(admin_client):
    unknown = admin_client.post(
        f"{API}/templates", json={"name": "X", "slug": "x-template", "template_key": "luxury"}
    )
    assert unknown.status_code == 422

    bad_url = admin_client.post(
        f"{API}/templates",
        json={
            "name": "X",
            "slug": "x-template",
            "template_key": "minimal",
            "preview_image": "javascript:alert(1)",
        },
    )
    assert bad_url.status_code == 422


def test_deactivated_templates_are_hidden_unless_requested(admin_client):
    template_id = _template_id(admin_client, "floral")
    response = admin_client.patch(f"{API}/templates/{template_id}", json={"is_active": False})
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    active = {t["template_key"] for t in admin_client.get(f"{API}/templates").json()}
    assert "floral" not in active
    everything = {
        t["template_key"] for t in admin_client.get(f"{API}/templates?include_inactive=true").json()
    }
    assert "floral" in everything


def test_update_unknown_template_is_404(admin_client):
    response = admin_client.patch(
        f"{API}/templates/00000000-0000-0000-0000-000000000000", json={"name": "Nope"}
    )
    assert response.status_code == 404


def test_list_plans(admin_client):
    response = admin_client.get(f"{API}/admin/plans")
    assert response.status_code == 200
    plans = {p["name"]: p for p in response.json()}
    assert set(plans) == {"normal", "pro"}
    assert plans["normal"]["guest_limit"] is None
    assert plans["pro"]["guest_limit"] == 200


def test_upload_signing_reports_when_cloudinary_is_not_configured(admin_client):
    response = admin_client.post(f"{API}/admin/uploads/sign")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "uploads_not_configured"


def test_upload_signing_requires_admin(client):
    assert client.post(f"{API}/admin/uploads/sign").status_code == 401


def test_upload_signature_is_correct_and_hides_the_secret(admin_client, monkeypatch):
    monkeypatch.setattr(settings, "cloudinary_cloud_name", "demo-cloud")
    monkeypatch.setattr(settings, "cloudinary_api_key", "12345")
    monkeypatch.setattr(settings, "cloudinary_api_secret", "super-secret")

    response = admin_client.post(f"{API}/admin/uploads/sign")
    assert response.status_code == 200
    body = response.json()

    expected = hashlib.sha1(
        (
            f"allowed_formats={body['allowed_formats']}&folder={body['folder']}"
            f"&timestamp={body['timestamp']}super-secret"
        ).encode()
    ).hexdigest()
    assert body["signature"] == expected
    assert body["upload_url"] == "https://api.cloudinary.com/v1_1/demo-cloud/image/upload"
    assert body["allowed_formats"] == "jpg,jpeg,png,webp"
    assert "super-secret" not in response.text


def _template_id(client, key: str) -> str:
    templates = client.get(f"{API}/templates?include_inactive=true").json()
    return next(t["id"] for t in templates if t["template_key"] == key)
