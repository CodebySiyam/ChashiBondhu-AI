"""Public photos in Supabase Storage (product photos and profile photos).

Why: the website's own disk is not shared between your PC and Render, and Render's free plan wipes it
at every restart, sleep or deploy. A public Supabase Storage bucket is one place that both can use and
that keeps the files.

.env (never commit) and Render -> Environment:
  CB_MEDIA_STORAGE=supabase          switch on (missing or anything else = old behaviour: data/uploads/)
  SUPABASE_SECRET_KEY=sb_secret_...  Supabase -> Project Settings -> API Keys -> Secret key
                                     (a legacy service_role key in SUPABASE_SERVICE_ROLE_KEY also works)
  SUPABASE_URL=https://<project-ref>.supabase.co
                                     optional: taken from SUPABASE_DB_USER=postgres.<project-ref> when missing
  CB_MEDIA_BUCKET=media              optional, default "media" (the bucket must be PUBLIC)

Run once: python scripts/setup_media_storage.py   (creates the bucket, checks it, copies old photos)

Only public photos use this module. Complaint photos are private and stay on the local disk for now.
The secret key is used only by the server. It is never sent to a browser and never written to a log.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

log = logging.getLogger("chashibondhu.web.storage")

PUBLIC_FOLDERS = ("listings", "avatars")
NAME_RE = re.compile(r"[0-9a-f]{24}\.jpg")
BUCKET_RE = re.compile(r"[a-z0-9][a-z0-9._-]{1,62}")
MAX_OBJECT_BYTES = 5 * 1024 * 1024        # our JPEGs are at most 1600 px, far below this
TIMEOUT = 20
CHECK_TIMEOUT = 5

_env_loaded = False


class StorageError(RuntimeError):
    """Supabase Storage is not set up, or a request to it failed."""


@dataclass(frozen=True)
class Settings:
    url: str
    key: str
    bucket: str


# ---------------------------------------------------------------- settings
def _load_env() -> None:
    """Read .env once per process (Render has no .env; there the values come from its Environment page)."""
    global _env_loaded
    if _env_loaded:
        return
    from chashibondhu.assistant.llm.gemini import load_dotenv_if_present
    from chashibondhu.web.db import _root
    load_dotenv_if_present(_root())
    _env_loaded = True


def enabled() -> bool:
    _load_env()
    return os.environ.get("CB_MEDIA_STORAGE", "").strip().lower() == "supabase"


def project_url() -> str:
    _load_env()
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    if not url:
        user = os.environ.get("SUPABASE_DB_USER", "").strip()
        ref = user.split(".", 1)[1] if user.startswith("postgres.") else ""
        if re.fullmatch(r"[a-z0-9]{10,40}", ref):
            url = f"https://{ref}.supabase.co"
    local = url.startswith(("http://127.0.0.1", "http://localhost"))     # Supabase CLI on this PC
    if not (url.startswith("https://") or local):
        raise StorageError("SUPABASE_URL is missing or not https (example: https://<project-ref>.supabase.co)")
    return url


def bucket_name() -> str:
    _load_env()
    bucket = (os.environ.get("CB_MEDIA_BUCKET") or "media").strip()
    if not BUCKET_RE.fullmatch(bucket):
        raise StorageError(f"CB_MEDIA_BUCKET is not a valid bucket name: {bucket!r}")
    return bucket


def settings() -> Settings:
    _load_env()
    key = (os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not key:
        raise StorageError("SUPABASE_SECRET_KEY is missing (.env on your PC, Environment page on Render)")
    if key.startswith("sb_publishable_"):
        raise StorageError("SUPABASE_SECRET_KEY holds the publishable key; use the secret key (sb_secret_...)")
    return Settings(project_url(), key, bucket_name())


def key_kind(key: str) -> str:
    """For logs: what kind of key it is, never the key itself."""
    if key.startswith("sb_secret_"):
        return "secret key"
    if key.startswith("eyJ"):
        return "legacy service_role key"
    return "unknown key format"


def auth_headers(key: str) -> dict[str, str]:
    """New secret keys (sb_secret_...) go only in the apikey header (they are not JWTs).
    A legacy service_role key is a JWT, so it also goes in Authorization."""
    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    return headers


def describe() -> tuple[bool, str]:
    """(is_ok, text) for the start-up log. No network call."""
    if not enabled():
        return True, ("local disk (data/uploads/). On Render these photos are lost at every restart: "
                      "set CB_MEDIA_STORAGE=supabase")
    try:
        s = settings()
    except StorageError as e:
        return False, f"Supabase Storage is switched on but NOT set up: {e}"
    return True, f"Supabase Storage, bucket '{s.bucket}' at {s.url} ({key_kind(s.key)})"


# ---------------------------------------------------------------- HTTP
def _request(method: str, url: str, *, data: bytes | None = None, headers: dict[str, str] | None = None,
             timeout: float = TIMEOUT) -> tuple[int, bytes]:
    """One HTTP call. Returns (status, body) for any HTTP answer.
    Raises StorageError only when the server cannot be reached."""
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": "chashibondhu-web", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:  # noqa: BLE001 - the status code is what matters
            body = b""
        return e.code, body
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise StorageError(f"cannot reach Supabase Storage: {e}") from e


def _short(body: bytes) -> str:
    return body[:200].decode("utf-8", "replace").strip()


def _ok(status: int) -> bool:
    return 200 <= status < 300


def _not_found(status: int, body: bytes) -> bool:
    """Supabase Storage answers some 'not found' cases with HTTP 400 and the words in the body."""
    return status == 404 or (status == 400 and b"not found" in body.lower())


def _check(folder: str, name: str) -> None:
    if folder not in PUBLIC_FOLDERS:
        raise ValueError(f"not a public photo folder: {folder}")
    if not NAME_RE.fullmatch(name):
        raise ValueError(f"bad photo name: {name!r}")


# ---------------------------------------------------------------- objects
def public_path_url(path: str) -> str:
    return f"{project_url()}/storage/v1/object/public/{bucket_name()}/{path}"


def public_url(folder: str, name: str) -> str:
    """Where a browser can open the photo. Works only when the bucket is public."""
    _check(folder, name)
    return public_path_url(f"{folder}/{name}")


def put_object(path: str, data: bytes, content_type: str = "image/jpeg") -> None:
    """Upload (or replace) one object. One retry for network errors and 5xx. Raises StorageError."""
    s = settings()
    url = f"{s.url}/storage/v1/object/{s.bucket}/{path}"
    headers = {**auth_headers(s.key), "Content-Type": content_type, "x-upsert": "true",
               "cache-control": "max-age=31536000"}       # names are random and never reused
    problem = ""
    for attempt in (1, 2):
        try:
            status, body = _request("POST", url, data=data, headers=headers)
        except StorageError as e:
            problem = str(e)
        else:
            if _ok(status):
                return
            problem = f"HTTP {status}: {_short(body)}"
            if status < 500:                               # wrong key, missing bucket...: a retry will not help
                break
        if attempt == 1:
            time.sleep(1)
    raise StorageError(f"upload of {path} failed: {problem}")


def upload(folder: str, name: str, data: bytes) -> None:
    _check(folder, name)
    put_object(f"{folder}/{name}", data, "image/jpeg")


def head_public(path: str, timeout: float = CHECK_TIMEOUT) -> bool | None:
    """True = the public link works, False = no such photo (or the bucket is private), None = unknown."""
    try:
        status, _ = _request("HEAD", public_path_url(path), timeout=timeout)
    except StorageError:
        return None
    if status == 200:
        return True
    if status in (400, 404):
        return False
    return None


def exists(folder: str, name: str) -> bool | None:
    _check(folder, name)
    return head_public(f"{folder}/{name}")


def delete_object(path: str) -> None:
    s = settings()
    status, body = _request("DELETE", f"{s.url}/storage/v1/object/{s.bucket}/{path}", headers=auth_headers(s.key))
    if not (_ok(status) or _not_found(status, body)):
        raise StorageError(f"delete of {path} failed: HTTP {status}: {_short(body)}")


# ---------------------------------------------------------------- bucket
def ensure_bucket(make_public: bool = False) -> str:
    """Create the public bucket when it is missing.
    Returns 'created', 'exists' or 'made_public'. Raises StorageError (e.g. bucket exists but is private)."""
    s = settings()
    headers = auth_headers(s.key)
    status, body = _request("GET", f"{s.url}/storage/v1/bucket/{s.bucket}", headers=headers)
    if _ok(status):
        try:
            info = json.loads(body or b"{}")
        except ValueError:
            info = {}
        if info.get("public") is True:
            return "exists"
        if not make_public:
            raise StorageError(f"bucket '{s.bucket}' exists but is PRIVATE, so photos would not show. "
                               "Run the setup script again with --make-public")
        st, b = _request("PUT", f"{s.url}/storage/v1/bucket/{s.bucket}", data=json.dumps({"public": True}).encode(),
                         headers={**headers, "Content-Type": "application/json"})
        if not _ok(st):
            raise StorageError(f"cannot make bucket '{s.bucket}' public: HTTP {st}: {_short(b)}")
        return "made_public"
    if status in (401, 403):
        raise StorageError(f"Supabase refused the key (HTTP {status}). Check SUPABASE_SECRET_KEY: {_short(body)}")
    if not _not_found(status, body):
        raise StorageError(f"cannot read bucket '{s.bucket}': HTTP {status}: {_short(body)}")
    payload = {"id": s.bucket, "name": s.bucket, "public": True,
               "file_size_limit": MAX_OBJECT_BYTES, "allowed_mime_types": ["image/jpeg"]}
    st, b = _request("POST", f"{s.url}/storage/v1/bucket", data=json.dumps(payload).encode(),
                     headers={**headers, "Content-Type": "application/json"})
    if _ok(st):
        return "created"
    raise StorageError(f"cannot create bucket '{s.bucket}': HTTP {st}: {_short(b)}")
