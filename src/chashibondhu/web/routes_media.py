"""Public photos: /media/listings/<file> and /media/avatars/<file>.

app.py adds this router BEFORE routes_public, so these routes answer first
(the older /media routes in routes_public.py are no longer reached and can be removed later).

  1. The file is on this machine (data/uploads/...)  -> send it (old photos on your PC, and tests).
  2. CB_MEDIA_STORAGE=supabase:
       the photo is in the Supabase bucket          -> send the browser there (survives Render restarts)
       the photo is lost (e.g. wiped by Render)     -> a plain "no photo" picture instead of a broken image
       Supabase cannot be checked right now         -> send the browser there anyway
  3. Otherwise                                      -> 404 (same as before)
"""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, Response

from chashibondhu.web import storage
from chashibondhu.web.images import folder_dir

log = logging.getLogger("chashibondhu.web.media")

router = APIRouter(include_in_schema=False)

FOUND_TTL = 24 * 3600          # a stored photo never changes (random names), so remember "found" for a day
MISSING_TTL = 600              # re-check a missing photo after 10 minutes
_MAX_CACHE = 5000
_seen: dict[str, tuple[bool, float]] = {}

PLACEHOLDER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" width="400" height="300">'
    '<g fill="none" stroke="#8a9a8a" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" opacity=".55">'
    '<rect x="150" y="105" width="100" height="80" rx="10"/>'
    '<path d="M158 175l28-30 20 20 14-14 22 24"/><circle cx="222" cy="128" r="8"/></g></svg>'
)


def _in_bucket(folder: str, name: str) -> bool | None:
    key = f"{folder}/{name}"
    now = time.monotonic()
    hit = _seen.get(key)
    if hit and hit[1] > now:
        return hit[0]
    found = storage.exists(folder, name)
    if found is not None:
        if len(_seen) >= _MAX_CACHE:
            _seen.clear()
        _seen[key] = (found, now + (FOUND_TTL if found else MISSING_TTL))
    return found


def placeholder() -> Response:
    return Response(PLACEHOLDER_SVG, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@router.get("/media/{folder}/{name}")
def media_file(folder: str, name: str):
    if folder not in storage.PUBLIC_FOLDERS or not storage.NAME_RE.fullmatch(name):
        raise HTTPException(status_code=404)
    path = folder_dir(folder) / name
    if path.is_file():
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    if not storage.enabled():
        raise HTTPException(status_code=404)
    try:
        url = storage.public_url(folder, name)
    except storage.StorageError as e:
        log.error("photos: Supabase Storage is switched on but not set up: %s", e)
        return placeholder()
    if _in_bucket(folder, name) is False:
        return placeholder()
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "public, max-age=3600"})
