"""Guest order tracking (UI-4). The secret link is the only key: only its SHA-256 hash is stored.

  GET  /order/track/{secret}          the order, its status and items (no login)
  POST /order/track/{secret}/cancel   the guest cancels, only while the order still waits for the phone check
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from chashibondhu.web import repo_guest
from chashibondhu.web.deps import check_csrf, flash, render
from chashibondhu.web.identity import token_hash

router = APIRouter(include_in_schema=False)
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"}


def _secret_ok(secret: str) -> bool:
    from chashibondhu.web.routes_market import TRACK_RE
    return bool(TRACK_RE.fullmatch(secret or ""))


def masked_phone(phone: str | None) -> str:
    """+8801712345678 -> 017••••••78 (the full number is shown only to admins)."""
    p = (phone or "").replace("+880", "0")
    return p[:3] + "•" * max(0, len(p) - 5) + p[-2:] if len(p) >= 6 else "••"


@router.get("/order/track/{secret}")
def track_page(request: Request, secret: str):
    if not _secret_ok(secret):
        raise HTTPException(status_code=404)
    o = repo_guest.tracked_order(token_hash(secret))
    if not o:
        raise HTTPException(status_code=404)
    resp = render(request, "market/track.html", {"o": o, "phone_masked": masked_phone(o["phone"]),
                                                  "secret": secret, "active": "market"})
    resp.headers.update(PRIVATE)
    return resp


@router.post("/order/track/{secret}/cancel")
def track_cancel(request: Request, secret: str, csrf: Annotated[str, Form()] = ""):
    check_csrf(request, csrf)
    if not _secret_ok(secret):
        raise HTTPException(status_code=404)
    res = repo_guest.guest_cancel(token_hash(secret))
    if res == "not_found":
        raise HTTPException(status_code=404)
    if res == "ok":
        flash(request, "ok", "অর্ডার বাতিল হয়েছে।", "The order is cancelled.")
    else:
        flash(request, "bad", "অর্ডারটি ইতিমধ্যে নিশ্চিত হয়েছে, তাই এখান থেকে বাতিল করা যায় না। আমাদের ফোন করুন।",
              "The order is already confirmed, so it cannot be cancelled here. Please call us.")
    return RedirectResponse(f"/order/track/{secret}", status_code=303)
