"""Photos: check, shrink and re-save as JPEG (this also removes EXIF/GPS data).

  listings/    product photos, public at /media/listings/<file>
  avatars/     profile photos, public at /media/avatars/<file>
  complaints/  complaint photos, PRIVATE (served only to the owner by a checked route)

Where the files go:
  CB_MEDIA_STORAGE=supabase -> listings/ and avatars/ go to the public Supabase Storage bucket (web/storage.py),
                               so your PC and Render see the same photos and a Render restart loses nothing.
  otherwise                 -> data/uploads/<folder>/ on this machine (git-ignored), as before.
Complaint photos always stay in data/uploads/complaints/ for now (private; moving them is a separate step).

The stored name and the /media/... link are the same in both cases, so the database does not change.
web/routes_media.py serves /media/... from the local file or sends the browser to the Supabase copy.
"""
from __future__ import annotations

import io
import logging
import secrets
from pathlib import Path

from chashibondhu.web import storage

log = logging.getLogger("chashibondhu.web.images")

MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1600


class BadImage(ValueError):
    pass


class ImageStoreFailed(BadImage):
    """The photo is fine, but it could not be stored right now (e.g. Supabase Storage not reachable)."""


FOLDERS = ("listings", "avatars", "complaints")


def uploads_dir(folder: str = "listings") -> Path:
    if folder not in FOLDERS:
        raise ValueError(f"unknown upload folder: {folder}")
    from chashibondhu.web.db import _root
    d = _root() / "data" / "uploads" / folder
    d.mkdir(parents=True, exist_ok=True)
    return d


def folder_dir(folder: str) -> Path:
    """Folder for a photo kind. Product photos use plain uploads_dir() (same call as before,
    so older code and tests that replace uploads_dir() keep working)."""
    return uploads_dir() if folder == "listings" else uploads_dir(folder)


def save_listing_image(data: bytes) -> str:
    """Product photo. Returns the stored file name. Raises BadImage."""
    return save_image(data, "listings")


def save_image(data: bytes, folder: str, max_side: int = MAX_SIDE) -> str:
    """Returns the stored file name (24 hex chars + .jpg).
    Raises BadImage (not a usable photo) or ImageStoreFailed (a BadImage: could not store it now)."""
    if folder not in FOLDERS:
        raise ValueError(f"unknown upload folder: {folder}")
    if not data:
        raise BadImage("empty file")
    if len(data) > MAX_BYTES:
        raise BadImage("photo is larger than 8 MB")
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(data))
        img.verify()
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as e:  # noqa: BLE001 - any decode problem means "not a usable photo"
        raise BadImage("not a valid photo") from e
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, optimize=True)        # no EXIF written
    jpeg = buf.getvalue()
    name = f"{secrets.token_hex(12)}.jpg"
    if folder in storage.PUBLIC_FOLDERS and storage.enabled():
        try:
            storage.upload(folder, name, jpeg)
        except storage.StorageError as e:
            log.error("photo upload to Supabase Storage failed: %s", e)
            raise ImageStoreFailed("could not store the photo") from e
        return name
    (folder_dir(folder) / name).write_bytes(jpeg)
    return name
