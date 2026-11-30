"""Photo upload size limits. Phone photos are large, so 15 MB must be accepted."""
import pytest

from app.core.config import settings
from conftest import API

MB = 1024 * 1024
JPEG_START = b"\xff\xd8\xff"


def _jpeg(size: int) -> bytes:
    """Not a viewable picture, but it has a real JPEG signature and the exact size."""
    return JPEG_START + b"\x00" * (size - len(JPEG_START))


@pytest.fixture()
def uploads_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_root", str(tmp_path))
    return tmp_path


def _upload(client, wedding_id: str, data: bytes, role: str = "gallery"):
    return client.post(
        f"{API}/admin/weddings/{wedding_id}/media?role={role}",
        files={"file": ("photo.jpg", data, "image/jpeg")},
    )


def test_default_limit_allows_at_least_15_mb():
    assert settings.upload_max_bytes >= 15 * MB


def test_the_limit_is_read_from_settings_and_served_to_the_form(admin_client, monkeypatch):
    monkeypatch.setattr(settings, "upload_max_mb", 30)
    response = admin_client.get(f"{API}/admin/uploads/limits")
    assert response.status_code == 200
    body = response.json()
    assert body["max_mb"] == 30
    assert body["max_bytes"] == 30 * MB
    assert "image/jpeg" in body["allowed_types"]


def test_limits_require_admin(client):
    assert client.get(f"{API}/admin/uploads/limits").status_code == 401


def test_a_15_mb_photo_is_accepted(admin_client, make_wedding, uploads_dir):
    wedding = make_wedding()
    response = _upload(admin_client, wedding["id"], _jpeg(15 * MB))
    assert response.status_code == 201, response.text
    assert response.json()["file_size"] == 15 * MB


def test_a_photo_over_the_limit_is_rejected_with_the_limit_in_the_message(
    admin_client, make_wedding, uploads_dir
):
    wedding = make_wedding()
    response = _upload(admin_client, wedding["id"], _jpeg(settings.upload_max_bytes + 1))
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "media_too_large"
    assert f"{settings.upload_max_bytes // MB} MB" in error["message"]


def test_a_file_that_is_not_an_image_is_rejected_even_if_small(
    admin_client, make_wedding, uploads_dir
):
    wedding = make_wedding()
    response = _upload(admin_client, wedding["id"], b"not an image at all")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_image"


def test_a_wedding_takes_ten_gallery_photos_in_order_and_rejects_the_eleventh(
    admin_client, make_wedding, uploads_dir
):
    wedding = make_wedding()
    for _ in range(10):
        response = _upload(admin_client, wedding["id"], _jpeg(1024))
        assert response.status_code == 201, response.text

    response = _upload(admin_client, wedding["id"], _jpeg(1024))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "media_limit_reached"

    items = admin_client.get(f"{API}/admin/weddings/{wedding['id']}/media").json()["items"]
    assert [item["sort_order"] for item in items if item["role"] == "gallery"] == list(range(1, 11))
