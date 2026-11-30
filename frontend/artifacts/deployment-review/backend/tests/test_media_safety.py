"""Failed edits must leave existing photos and their order intact."""
import uuid

import pytest
from sqlalchemy.orm import Session

from app.models import MediaAsset, Wedding
from app.services.storage import wedding_dir
from conftest import API


@pytest.fixture()
def media_root(tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "upload_root", str(tmp_path))
    return tmp_path


def upload(client, wedding, data=b"\xff\xd8\xfforiginal", role="gallery"):
    response = client.post(f"{API}/admin/weddings/{wedding['id']}/media?role={role}",
                           files={"file": ("photo.jpg", data, "image/jpeg")})
    assert response.status_code == 201, response.text
    return response.json()


def test_invalid_cover_replacement_preserves_original(admin_client, make_wedding, media_root):
    wedding = make_wedding()
    asset = upload(admin_client, wedding, role="cover")
    path = wedding_dir(wedding["slug"]) / asset["filename"]
    response = admin_client.post(f"{API}/admin/weddings/{wedding['id']}/media?role=cover",
                                 files={"file": ("bad.jpg", b"invalid", "image/jpeg")})
    assert response.status_code == 422
    assert path.read_bytes() == b"\xff\xd8\xfforiginal"
    items = admin_client.get(f"{API}/admin/weddings/{wedding['id']}/media").json()["items"]
    assert items == [asset]


@pytest.mark.parametrize("role", ["gallery", "gift_qr", "cover"])
def test_replacement_preserves_identity_order_and_other_photos(admin_client, make_wedding, media_root, role):
    wedding = make_wedding()
    first = upload(admin_client, wedding, role=role)
    second = upload(admin_client, wedding, role=role) if role != "cover" else None
    data = b"\xff\xd8\xffreplacement"
    response = admin_client.put(f"{API}/admin/weddings/{wedding['id']}/media/{first['id']}",
                                files={"file": ("new.jpg", data, "image/jpeg")})
    assert response.status_code == 200, response.text
    replaced = response.json()
    assert (replaced["id"], replaced["sort_order"]) == (first["id"], first["sort_order"])
    assert replaced["url"] != first["url"]
    assert admin_client.get(replaced["url"]).content == data
    assert not (wedding_dir(wedding["slug"]) / first["filename"]).exists()
    assert (wedding_dir(wedding["slug"]) / replaced["filename"]).read_bytes() == data
    items = admin_client.get(f"{API}/admin/weddings/{wedding['id']}/media").json()["items"]
    assert items == ([replaced, second] if second else [replaced])


def test_failed_database_commit_keeps_original_and_removes_staged_file(
    admin_client, make_wedding, media_root, monkeypatch, db
):
    wedding = make_wedding()
    asset = upload(admin_client, wedding)
    folder = wedding_dir(wedding["slug"])
    def fail_media_commit(session):
        raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(Session, "commit", fail_media_commit)
    with pytest.raises(RuntimeError, match="simulated commit failure"):
        admin_client.put(f"{API}/admin/weddings/{wedding['id']}/media/{asset['id']}",
                         files={"file": ("new.jpg", b"\xff\xd8\xffnew", "image/jpeg")})
    assert [path.name for path in folder.iterdir()] == [asset["filename"]]
    assert (folder / asset["filename"]).read_bytes() == b"\xff\xd8\xfforiginal"
    assert db.get(MediaAsset, uuid.UUID(asset["id"])).filename == asset["filename"]


def test_rejected_slug_edit_keeps_photo_folder(admin_client, make_wedding, media_root, ids):
    wedding = make_wedding()
    asset = upload(admin_client, wedding)
    response = admin_client.patch(f"{API}/admin/weddings/{wedding['id']}",
                                  json={"slug": "rejected-new-slug", "template_id": str(uuid.uuid4())})
    assert response.status_code == 422
    assert (wedding_dir(wedding["slug"]) / asset["filename"]).is_file()
    assert not wedding_dir("rejected-new-slug").exists()


def test_failed_slug_commit_restores_folder(admin_client, make_wedding, media_root, monkeypatch, db):
    wedding = make_wedding()
    asset = upload(admin_client, wedding)
    original_commit = Session.commit

    def fail_renamed_commit(session):
        if any(isinstance(item, Wedding) and item.slug == "failed-commit-slug" for item in session.identity_map.values()):
            raise RuntimeError("simulated commit failure")
        return original_commit(session)

    monkeypatch.setattr(Session, "commit", fail_renamed_commit)
    with pytest.raises(RuntimeError, match="simulated commit failure"):
        admin_client.patch(f"{API}/admin/weddings/{wedding['id']}", json={"slug": "failed-commit-slug"})
    assert (wedding_dir(wedding["slug"]) / asset["filename"]).is_file()
    assert not wedding_dir("failed-commit-slug").exists()
    assert db.get(Wedding, uuid.UUID(wedding["id"])).slug == wedding["slug"]


def test_deleting_middle_photo_keeps_surviving_files_and_urls(admin_client, make_wedding, media_root):
    wedding = make_wedding()
    assets = [upload(admin_client, wedding) for _ in range(3)]
    response = admin_client.delete(f"{API}/admin/weddings/{wedding['id']}/media/{assets[1]['id']}")
    assert response.status_code == 204
    items = admin_client.get(f"{API}/admin/weddings/{wedding['id']}/media").json()["items"]
    assert [item["filename"] for item in items] == [assets[0]["filename"], assets[2]["filename"]]
    assert [item["sort_order"] for item in items] == [1, 2]
    for item in items:
        assert (wedding_dir(wedding["slug"]) / item["filename"]).is_file()


def test_replacement_cannot_access_another_weddings_asset(admin_client, make_wedding, media_root):
    first, other = make_wedding(), make_wedding()
    asset = upload(admin_client, first)
    response = admin_client.put(f"{API}/admin/weddings/{other['id']}/media/{asset['id']}",
                                files={"file": ("new.jpg", b"\xff\xd8\xffnew", "image/jpeg")})
    assert response.status_code == 404
    assert (wedding_dir(first["slug"]) / asset["filename"]).read_bytes() == b"\xff\xd8\xfforiginal"
