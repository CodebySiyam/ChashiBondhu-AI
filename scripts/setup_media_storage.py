"""Set up Supabase Storage for public photos, test it, and copy the old photos from this PC into it.

Usage (PowerShell, from D:\\Github\\ChashiBondhu-AI with .venv active):
  python scripts/setup_media_storage.py --check          # settings + bucket + one test upload; copies nothing
  python scripts/setup_media_storage.py --dry-run        # list the local photos that would be copied
  python scripts/setup_media_storage.py --limit 2        # copy only 2 photos (quick test)
  python scripts/setup_media_storage.py                  # create the bucket if needed and copy all photos
  python scripts/setup_media_storage.py --refresh        # copy again even if a photo is already there
  python scripts/setup_media_storage.py --make-public    # the bucket exists but is private: make it public

Needs in .env: SUPABASE_SECRET_KEY, plus SUPABASE_URL (or SUPABASE_DB_USER=postgres.<project-ref>).
Copies data/uploads/listings/ and data/uploads/avatars/. Complaint photos are private and are NOT copied.
Photos that were uploaded on Render and already wiped cannot be recovered: the farmer uploads them again.
"""
from __future__ import annotations

import argparse
import io
import logging
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from chashibondhu.web import storage  # noqa: E402
from chashibondhu.web.images import folder_dir  # noqa: E402

log = logging.getLogger("setup_media_storage")
PAUSE = 0.1     # polite pause between uploads


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Set up Supabase Storage for ChashiBondhu photos.")
    p.add_argument("--check", action="store_true", help="only check settings, bucket and one test upload")
    p.add_argument("--dry-run", action="store_true", help="list what would be copied, copy nothing")
    p.add_argument("--limit", type=int, default=0, help="copy at most N photos (0 = all)")
    p.add_argument("--refresh", action="store_true", help="copy again even if the photo is already in the bucket")
    p.add_argument("--make-public", action="store_true", help="make an existing private bucket public")
    a = p.parse_args(argv)
    if a.limit < 0:
        p.error("--limit must be 0 or more")
    return a


def tiny_jpeg() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), (90, 140, 90)).save(buf, "JPEG")
    return buf.getvalue()


def self_test() -> bool:
    """Upload a tiny test photo, open it through the public link, then delete it."""
    path = f"healthcheck/{secrets.token_hex(8)}.jpg"
    storage.put_object(path, tiny_jpeg())
    seen = storage.head_public(path, timeout=15)
    try:
        storage.delete_object(path)
    except storage.StorageError as e:
        log.warning("test photo could not be deleted (harmless): %s", e)
    if seen is True:
        log.info("self-test OK: upload works and the public link opens")
        return True
    log.error("self-test FAILED: the upload worked, but the public link does not open (%s). "
              "Is the bucket public?", "no answer" if seen is None else "not found")
    return False


def local_photos(limit: int) -> list[tuple[str, Path]]:
    found = []
    for folder in storage.PUBLIC_FOLDERS:
        found += [(folder, p) for p in sorted(folder_dir(folder).glob("*.jpg")) if storage.NAME_RE.fullmatch(p.name)]
    return found[:limit] if limit else found


def copy_photos(args: argparse.Namespace) -> tuple[int, int, int]:
    copied = skipped = failed = 0
    photos = local_photos(args.limit)
    log.info("local photos to check: %d", len(photos))
    for folder, path in photos:
        if not args.refresh and storage.exists(folder, path.name) is True:
            skipped += 1
            continue
        if args.dry_run:
            log.info("would copy %s/%s", folder, path.name)
            copied += 1
            continue
        try:
            storage.upload(folder, path.name, path.read_bytes())
            copied += 1
            log.info("copied %s/%s", folder, path.name)
        except storage.StorageError as e:
            failed += 1
            log.warning("FAILED %s/%s: %s", folder, path.name, e)
        time.sleep(PAUSE)
    return copied, skipped, failed


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    try:
        s = storage.settings()
        log.info("project: %s | bucket: %s | key: %s", s.url, s.bucket, storage.key_kind(s.key))
        result = storage.ensure_bucket(make_public=args.make_public)
        log.info("bucket '%s': %s", s.bucket, result)
        if not self_test():
            return 1
        if not storage.enabled():
            log.warning("CB_MEDIA_STORAGE=supabase is not set yet: the website still saves photos on this disk")
        if args.check:
            log.info("check finished (nothing copied)")
            return 0
        copied, skipped, failed = copy_photos(args)
    except storage.StorageError as e:
        log.error("%s", e)
        return 1
    log.info("summary: %s=%d skipped_already_there=%d failed=%d",
             "would_copy" if args.dry_run else "copied", copied, skipped, failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
