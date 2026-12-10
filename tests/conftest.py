"""Shared test setup: tests never upload photos to the real Supabase Storage.

Even when .env says CB_MEDIA_STORAGE=supabase, photos in tests go to the temporary folders the tests choose,
and any real Storage HTTP call fails the test. A test that checks the Supabase path switches it on itself
with a fake uploader.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(autouse=True)
def _no_real_photo_storage(monkeypatch):
    from chashibondhu.web import storage

    def blocked(*args, **kwargs):
        raise AssertionError("a test tried to call the real Supabase Storage")

    monkeypatch.setattr(storage, "enabled", lambda: False)
    monkeypatch.setattr(storage, "_request", blocked)
