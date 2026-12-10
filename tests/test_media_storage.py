"""Photos in Supabase Storage: images.py, storage.py, routes_media.py, scripts/setup_media_storage.py.

Runs offline: an in-memory fake answers the Storage HTTP calls (no real Supabase, no network).
"""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from chashibondhu.web import images, routes_media, storage

ROOT = Path(__file__).resolve().parents[1]
REF = "abcdefghijklmnopqrst"
URL = f"https://{REF}.supabase.co"
KEY = "sb_secret_test_only_key"
BASE = f"{URL}/storage/v1"


class FakeSupabase:
    """Just enough of the Supabase Storage HTTP API for these tests."""

    def __init__(self, bucket_public: bool | None = True, fail_uploads: int = 0):
        self.buckets = {} if bucket_public is None else {"media": {"public": bucket_public}}
        self.objects: dict[str, tuple[bytes, dict]] = {}
        self.fail_uploads = fail_uploads
        self.calls: list[tuple[str, str, dict]] = []

    def __call__(self, method, url, *, data=None, headers=None, timeout=20):
        headers = dict(headers or {})
        self.calls.append((method, url, headers))
        assert url.startswith(BASE), url
        rest = url[len(BASE):]
        if rest.startswith("/object/public/"):                     # anyone may read a public bucket
            bucket, path = rest[len("/object/public/"):].split("/", 1)
            ok = self.buckets.get(bucket, {}).get("public") and f"{bucket}/{path}" in self.objects
            return (200, b"") if ok else (400, b'{"statusCode":"404","error":"not_found","message":"Object not found"}')
        if headers.get("apikey") != KEY:
            return 401, b'{"message":"Invalid API key"}'
        if rest.startswith("/bucket/") and method == "GET":
            b = self.buckets.get(rest[len("/bucket/"):])
            return (200, json.dumps({"id": "media", **b}).encode()) if b else (400, b'{"error":"Bucket not found"}')
        if rest.startswith("/bucket/") and method == "PUT":
            self.buckets[rest[len("/bucket/"):]].update(json.loads(data))
            return 200, b'{"message":"Successfully updated"}'
        if rest == "/bucket" and method == "POST":
            body = json.loads(data)
            self.buckets[body["id"]] = {"public": body["public"], "sent": body}
            return 200, b'{"name":"media"}'
        if rest.startswith("/object/") and method == "POST":
            if self.fail_uploads:
                self.fail_uploads -= 1
                return 503, b"busy"
            key = rest[len("/object/"):]
            if key.split("/", 1)[0] not in self.buckets:
                return 400, b'{"error":"Bucket not found"}'
            self.objects[key] = (data, headers)
            return 200, b'{"Key":"ok"}'
        if rest.startswith("/object/") and method == "DELETE":
            self.objects.pop(rest[len("/object/"):], None)
            return 200, b"{}"
        return 404, b"unexpected call"


def jpeg(w: int = 300, h: int = 200, exif: bool = False) -> bytes:
    img = Image.new("RGB", (w, h), (40, 120, 60))
    buf = io.BytesIO()
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "PhoneMaker"                      # "Make" tag
        img.save(buf, "JPEG", exif=ex.tobytes())
    else:
        img.save(buf, "JPEG")
    return buf.getvalue()


@pytest.fixture
def disk(tmp_path, monkeypatch):
    def fake_uploads_dir(folder: str = "listings") -> Path:
        d = tmp_path / folder
        d.mkdir(parents=True, exist_ok=True)
        return d
    monkeypatch.setattr(images, "uploads_dir", fake_uploads_dir)
    return tmp_path


@pytest.fixture
def cloud(monkeypatch):
    """Supabase mode with the in-memory fake (env read from here, never from .env)."""
    fake = FakeSupabase()
    monkeypatch.setattr(storage, "_load_env", lambda: None)
    monkeypatch.setattr(storage, "enabled", lambda: True)
    monkeypatch.setattr(storage, "_request", fake)
    monkeypatch.setattr(storage.time, "sleep", lambda s: None)
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv("SUPABASE_SECRET_KEY", KEY)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("CB_MEDIA_BUCKET", raising=False)
    routes_media._seen.clear()
    return fake


# ---------------------------------------------------------------- images.py
def test_local_mode_saves_small_jpeg_on_disk(disk):
    name = images.save_listing_image(jpeg(3000, 1000))
    assert storage.NAME_RE.fullmatch(name)
    saved = disk / "listings" / name
    assert saved.read_bytes()[:2] == b"\xff\xd8"
    assert max(Image.open(saved).size) == images.MAX_SIDE      # physical check: 3000 px shrunk to 1600


def test_exif_is_removed(disk):
    name = images.save_listing_image(jpeg(exif=True))
    assert len(Image.open(io.BytesIO(jpeg(exif=True))).getexif()) == 1
    assert len(Image.open(disk / "listings" / name).getexif()) == 0


def test_supabase_mode_uploads_and_writes_nothing_locally(disk, cloud):
    name = images.save_image(jpeg(1200, 900), "avatars", max_side=512)
    data, headers = cloud.objects[f"media/avatars/{name}"]
    assert headers["Content-Type"] == "image/jpeg" and headers["x-upsert"] == "true"
    assert max(Image.open(io.BytesIO(data)).size) == 512
    assert not (disk / "avatars" / name).exists()


def test_store_failure_is_a_bad_image_after_one_retry(disk, cloud):
    cloud.fail_uploads = 5
    with pytest.raises(images.ImageStoreFailed) as err:
        images.save_listing_image(jpeg())
    assert isinstance(err.value, images.BadImage)
    assert sum(1 for c in cloud.calls if c[0] == "POST") == 2


def test_one_busy_answer_is_retried(disk, cloud):
    cloud.fail_uploads = 1
    name = images.save_listing_image(jpeg())
    assert f"media/listings/{name}" in cloud.objects


def test_complaint_photos_stay_local(disk, cloud):
    name = images.save_image(jpeg(), "complaints")
    assert (disk / "complaints" / name).is_file()
    assert not cloud.objects


def test_not_a_photo_is_still_bad_image(disk, cloud):
    with pytest.raises(images.BadImage):
        images.save_listing_image(b"not a picture")
    with pytest.raises(images.BadImage):
        images.save_listing_image(b"")
    assert not cloud.objects


# ---------------------------------------------------------------- storage.py settings
def test_url_from_db_user_and_public_link(cloud, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL")
    monkeypatch.setenv("SUPABASE_DB_USER", f"postgres.{REF}")
    assert storage.project_url() == URL
    name = "a" * 24 + ".jpg"
    assert storage.public_url("listings", name) == f"{URL}/storage/v1/object/public/media/listings/{name}"
    monkeypatch.setenv("SUPABASE_URL", URL + "/")
    assert storage.project_url() == URL


def test_bad_settings_are_clear_errors(cloud, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "http://example.com")
    with pytest.raises(storage.StorageError, match="https"):
        storage.project_url()
    monkeypatch.setenv("SUPABASE_URL", "http://127.0.0.1:54321")       # Supabase CLI on this PC is fine
    assert storage.project_url() == "http://127.0.0.1:54321"
    monkeypatch.delenv("SUPABASE_SECRET_KEY")
    with pytest.raises(storage.StorageError, match="SUPABASE_SECRET_KEY"):
        storage.settings()
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_publishable_abc")
    with pytest.raises(storage.StorageError, match="publishable"):
        storage.settings()
    monkeypatch.setenv("SUPABASE_SECRET_KEY", KEY)
    monkeypatch.setenv("CB_MEDIA_BUCKET", "Bad Bucket!")
    with pytest.raises(storage.StorageError, match="bucket"):
        storage.settings()


def test_key_headers_and_no_key_in_text():
    assert storage.auth_headers("sb_secret_x") == {"apikey": "sb_secret_x"}
    assert storage.auth_headers("eyJabc") == {"apikey": "eyJabc", "Authorization": "Bearer eyJabc"}
    assert "sb_secret" not in storage.key_kind("sb_secret_x")


def test_only_safe_names_and_folders():
    with pytest.raises(ValueError):
        storage.public_url("complaints", "a" * 24 + ".jpg")
    with pytest.raises(ValueError):
        storage.public_url("listings", "../../.env")


# ---------------------------------------------------------------- storage.py bucket
def test_bucket_created_public_when_missing(cloud):
    cloud.buckets.clear()
    assert storage.ensure_bucket() == "created"
    sent = cloud.buckets["media"]["sent"]
    assert sent["public"] is True and sent["allowed_mime_types"] == ["image/jpeg"]
    assert storage.ensure_bucket() == "exists"


def test_private_bucket_is_refused_unless_asked(cloud):
    cloud.buckets["media"]["public"] = False
    with pytest.raises(storage.StorageError, match="PRIVATE"):
        storage.ensure_bucket()
    assert storage.ensure_bucket(make_public=True) == "made_public"
    assert cloud.buckets["media"]["public"] is True


def test_wrong_key_is_reported(cloud, monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_wrong")
    with pytest.raises(storage.StorageError, match="refused the key"):
        storage.ensure_bucket()


# ---------------------------------------------------------------- routes_media.py
def media_client() -> TestClient:
    app = FastAPI()
    app.include_router(routes_media.router)
    return TestClient(app, follow_redirects=False)


def test_local_file_is_served(disk):
    name = images.save_listing_image(jpeg())
    r = media_client().get(f"/media/listings/{name}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"


def test_missing_local_file_is_404_when_storage_off(disk):
    assert media_client().get(f"/media/listings/{'b' * 24}.jpg").status_code == 404


def test_bad_names_and_private_folder_are_404(disk, cloud):
    c = media_client()
    assert c.get("/media/listings/abc.jpg").status_code == 404
    assert c.get(f"/media/complaints/{'c' * 24}.jpg").status_code == 404
    assert c.get("/media/listings/..%2F..%2F.env").status_code == 404


def test_stored_photo_redirects_to_supabase_and_is_cached(disk, cloud):
    name = images.save_listing_image(jpeg())
    c = media_client()
    r = c.get(f"/media/listings/{name}")
    assert r.status_code == 302
    assert r.headers["location"] == f"{URL}/storage/v1/object/public/media/listings/{name}"
    heads = sum(1 for m, *_ in cloud.calls if m == "HEAD")
    c.get(f"/media/listings/{name}")
    assert sum(1 for m, *_ in cloud.calls if m == "HEAD") == heads       # second visit: no new check


def test_lost_photo_shows_placeholder_not_broken_image(disk, cloud):
    r = media_client().get(f"/media/avatars/{'d' * 24}.jpg")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert r.headers["cache-control"] == "no-store"


def test_storage_on_but_not_set_up_shows_placeholder(disk, cloud, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL")
    monkeypatch.delenv("SUPABASE_DB_USER", raising=False)
    r = media_client().get(f"/media/listings/{'e' * 24}.jpg")
    assert r.status_code == 200 and "svg" in r.headers["content-type"]


def test_full_website_uses_the_new_media_route(disk, cloud):
    """In the real app, a photo that exists only in Supabase must redirect (the old route would give 404)."""
    from chashibondhu.web.app import mount_website
    app = FastAPI()
    mount_website(app)
    name = images.save_listing_image(jpeg())
    r = TestClient(app, follow_redirects=False).get(f"/media/listings/{name}")
    assert r.status_code == 302 and r.headers["location"].endswith(f"/media/listings/{name}")


# ---------------------------------------------------------------- scripts/setup_media_storage.py
def load_script():
    spec = importlib.util.spec_from_file_location("setup_media_storage", ROOT / "scripts" / "setup_media_storage.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.PAUSE = 0
    return mod


def test_setup_check_creates_bucket_and_cleans_test_photo(disk, cloud):
    cloud.buckets.clear()
    assert load_script().main(["--check"]) == 0
    assert cloud.buckets["media"]["public"] is True
    assert not cloud.objects                                   # the test photo was deleted again


def test_setup_copies_local_photos_once(disk, cloud, monkeypatch):
    monkeypatch.setattr(storage, "enabled", lambda: False)    # old photos were saved on this PC
    names = [images.save_listing_image(jpeg()), images.save_image(jpeg(), "avatars", max_side=512)]
    (disk / "listings" / "not-ours.jpg").write_bytes(b"x")    # ignored: not one of our names
    script = load_script()
    assert script.main(["--dry-run"]) == 0 and not cloud.objects
    assert script.main(["--limit", "1"]) == 0 and len(cloud.objects) == 1
    assert script.main([]) == 0
    assert set(cloud.objects) == {f"media/listings/{names[0]}", f"media/avatars/{names[1]}"}
    posts = sum(1 for m, *_ in cloud.calls if m == "POST")
    assert script.main([]) == 0                                # second run: already there, nothing copied
    assert sum(1 for m, *_ in cloud.calls if m == "POST") == posts + 1     # only the self-test upload


def test_setup_fails_clearly_for_private_bucket(disk, cloud):
    cloud.buckets["media"]["public"] = False
    assert load_script().main(["--check"]) == 1
