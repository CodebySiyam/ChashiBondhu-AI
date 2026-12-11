"""SQL for guest checkout (UI-4, migration 013). Parameterised queries only.

The guest flow, and why it is safe for farmers:
  1. A guest places an order: one `orders` row, customer_id NULL, status 'pending_confirmation'. The cart lines are
     kept as a copy in orders.guest_lines. NO order_items rows are made, so no farmer page shows it yet.
  2. An admin phones the buyer. Only when the admin confirms (verify_order) are the order_items made, inside one
     transaction that re-checks every product (still for sale, enough stock, same price). Then farmers are notified.
  3. If the buyer cannot be reached or changes their mind, the admin (or the guest, from the tracking link) cancels.
Nothing here confirms an order by itself.
"""
from __future__ import annotations

import json
import os
from decimal import Decimal

from chashibondhu.web.db import connect, fetch_all, fetch_one
from chashibondhu.web.repo import EFFECTIVE_PRICE, line_problem

DUPLICATE_MINUTES = 30            # same phone + same products within this time = the same order sent twice
OPEN_PER_PHONE = 3                # unconfirmed guest orders one phone number may have at a time

LINE_COLS = f"""l.id, l.title, l.unit, l.price_per_unit, l.discount_price, {EFFECTIVE_PRICE} AS price_now,
               l.quantity AS stock, l.min_order, l.status, l.listing_type, l.image_path, l.farmer_id,
               u.full_name AS farmer_name, u.status AS farmer_status"""


def open_limit() -> int:
    """Most unconfirmed guest orders the admins should have to phone at once (CB_GUEST_OPEN_MAX, default 100)."""
    try:
        return max(5, min(10000, int(os.environ.get("CB_GUEST_OPEN_MAX", "100"))))
    except ValueError:
        return 100


def cart_lines(wanted: dict[int, Decimal]) -> list[dict]:
    """The guest's session cart with TODAY's price and stock (the session holds only ids and quantities)."""
    if not wanted:
        return []
    rows = fetch_all(f"SELECT {LINE_COLS} FROM listings l JOIN users u ON u.id = l.farmer_id "
                     "WHERE l.id = ANY(%s) ORDER BY u.full_name, l.id", (list(wanted),))
    for r in rows:
        r["want"] = wanted[r["id"]]
    return rows


def check_line(listing_id: int, qty: Decimal) -> str:
    """'ok' or why this quantity of this product cannot go in a guest cart now."""
    line = fetch_one(f"SELECT {LINE_COLS} FROM listings l JOIN users u ON u.id = l.farmer_id WHERE l.id = %s",
                     (listing_id,))
    if not line:
        return "unavailable"
    return line_problem(line, qty) or "ok"


def _snapshot(lines: list[dict]) -> list[dict]:
    out = []
    for ln in lines:
        total = (ln["price_now"] * ln["want"]).quantize(Decimal("0.01"))
        out.append({"listing_id": ln["id"], "farmer_id": ln["farmer_id"], "title": ln["title"], "unit": ln["unit"],
                    "unit_price": str(ln["price_now"]), "quantity": str(ln["want"]), "line_total": str(total)})
    return out


def _same_lines(a: list[dict], b: list[dict]) -> bool:
    key = lambda x: sorted((int(i["listing_id"]), Decimal(str(i["quantity"]))) for i in x)  # noqa: E731
    return key(a) == key(b)


def place_guest_order(wanted: dict[int, Decimal], name: str, phone: str, address: str, note: str | None,
                      delivery_fee: Decimal, token_hash: str) -> dict:
    """One transaction. Prices and stock are re-read from the database (never from the browser).
    -> {"ok": True, "order_number"} | {"ok": False, "problems": [(title, reason)]}
       | {"ok": False, "duplicate": order_number} | {"ok": False, "limit": "phone" | "busy"}"""
    with connect() as conn:
        # one guest checkout per phone number at a time, so two quick clicks cannot both pass the checks below
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('guest_order:' || %s))", (phone,))
        lines = conn.execute(f"SELECT {LINE_COLS} FROM listings l JOIN users u ON u.id = l.farmer_id "
                             "WHERE l.id = ANY(%s) ORDER BY l.id FOR SHARE OF l", (list(wanted),)).fetchall()
        if not lines:
            return {"ok": False, "problems": [("", "empty")]}
        for ln in lines:
            ln["want"] = wanted[ln["id"]]
        problems = [(ln["title"], why) for ln in lines if (why := line_problem(ln, ln["want"]))]
        if len(lines) < len(wanted):
            problems.append(("", "unavailable"))
        if problems:
            return {"ok": False, "problems": problems}
        snap = _snapshot(lines)
        recent = conn.execute(
            "SELECT order_number, guest_lines FROM orders WHERE customer_id IS NULL AND phone = %s "
            "AND status = 'pending_confirmation' AND created_at > now() - make_interval(mins => %s) "
            "ORDER BY id DESC", (phone, DUPLICATE_MINUTES)).fetchall()
        for r in recent:
            if _same_lines(r["guest_lines"] or [], snap):
                return {"ok": False, "duplicate": r["order_number"]}
        open_n = conn.execute("SELECT count(*) AS n FROM orders WHERE customer_id IS NULL AND phone = %s "
                              "AND status = 'pending_confirmation'", (phone,)).fetchone()["n"]
        if open_n >= OPEN_PER_PHONE:
            return {"ok": False, "limit": "phone"}
        all_open = conn.execute("SELECT count(*) AS n FROM orders "
                                "WHERE status = 'pending_confirmation'").fetchone()["n"]
        if all_open >= open_limit():
            return {"ok": False, "limit": "busy"}
        subtotal = sum((Decimal(s["line_total"]) for s in snap), Decimal("0"))
        order = conn.execute(
            "INSERT INTO orders (customer_id, status, payment_method, subtotal, delivery_fee, total, delivery_address, "
            "phone, note, guest_name, guest_token_hash, guest_lines) "
            "VALUES (NULL, 'pending_confirmation', 'cod', %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING order_number",
            (subtotal, delivery_fee, subtotal + delivery_fee, address, phone, note, name, token_hash,
             json.dumps(snap, ensure_ascii=False))).fetchone()
        return {"ok": True, "order_number": order["order_number"]}


def tracked_order(token_hash: str) -> dict | None:
    """A guest order by the hash of its secret link. Items come from order_items once an admin confirmed it."""
    o = fetch_one("SELECT id, order_number, status, payment_method, payment_status, subtotal, delivery_fee, total, "
                  "delivery_address, phone, note, guest_name, guest_lines, verified_at, created_at FROM orders "
                  "WHERE guest_token_hash = %s AND customer_id IS NULL", (token_hash,))
    if not o:
        return None
    items = fetch_all("SELECT title, unit, unit_price, quantity, line_total, farmer_status FROM order_items "
                      "WHERE order_id = %s ORDER BY id", (o["id"],))
    o["items"] = items or [{**s, "farmer_status": None} for s in (o["guest_lines"] or [])]
    return o


def guest_cancel(token_hash: str) -> str:
    """The guest may cancel only while the order still waits for the phone check. 'ok' | 'too_late' | 'not_found'."""
    with connect() as conn:
        o = conn.execute("SELECT id, status FROM orders WHERE guest_token_hash = %s AND customer_id IS NULL FOR UPDATE",
                         (token_hash,)).fetchone()
        if not o:
            return "not_found"
        if o["status"] != "pending_confirmation":
            return "too_late"
        conn.execute("UPDATE orders SET status = 'cancelled', cancel_reason = 'cancelled by the buyer (guest link)' "
                     "WHERE id = %s", (o["id"],))
        return "ok"


def line_checks(conn_or_none, lines: list[dict]) -> list[dict]:
    """Each guest line with its problem today (None = still OK): gone, not enough stock, or a different price."""
    rows = {}
    ids = [int(s["listing_id"]) for s in lines]
    if ids:
        sql = (f"SELECT {LINE_COLS} FROM listings l JOIN users u ON u.id = l.farmer_id WHERE l.id = ANY(%s) "
               "ORDER BY l.id")
        if conn_or_none is None:
            found = fetch_all(sql, (ids,))
        else:
            found = conn_or_none.execute(sql + " FOR UPDATE OF l", (ids,)).fetchall()
        rows = {r["id"]: r for r in found}
    out = []
    for s in lines:
        cur = rows.get(int(s["listing_id"]))
        qty = Decimal(str(s["quantity"]))
        if not cur:
            why = "unavailable"
        else:
            why = line_problem(cur, qty)
            if not why and cur["price_now"] != Decimal(str(s["unit_price"])):
                why = "price_changed"
        out.append({**s, "problem": why, "stock_now": cur["stock"] if cur else None,
                    "price_today": cur["price_now"] if cur else None})
    return out


def verify_order(actor_id: int, order_id: int, note: str | None) -> dict:
    """The admin phoned the buyer and confirms. Makes the order_items now, re-checking every product.
    -> {"ok": True} | {"ok": False, "code": "not_allowed"} | {"ok": False, "code": "problems", "problems": [...]}"""
    from chashibondhu.web.repo_admin import _audit
    with connect() as conn:
        o = conn.execute("SELECT * FROM orders WHERE id = %s FOR UPDATE", (order_id,)).fetchone()
        if not o or o["customer_id"] is not None or o["status"] != "pending_confirmation":
            return {"ok": False, "code": "not_allowed"}
        checked = line_checks(conn, o["guest_lines"] or [])
        bad = [(c["title"], c["problem"]) for c in checked if c["problem"]]
        if not checked or bad:
            return {"ok": False, "code": "problems", "problems": bad or [("", "empty")]}
        farmers = set()
        for c in checked:
            conn.execute("INSERT INTO order_items (order_id, listing_id, farmer_id, title, unit, unit_price, quantity, "
                         "line_total) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                         (order_id, int(c["listing_id"]), int(c["farmer_id"]), c["title"], c["unit"],
                          Decimal(str(c["unit_price"])), Decimal(str(c["quantity"])), Decimal(str(c["line_total"]))))
            farmers.add(int(c["farmer_id"]))
        for fid in farmers:
            conn.execute("INSERT INTO notifications (user_id, kind, title, body, link, dedupe_key) VALUES "
                         "(%s, 'order', 'নতুন অর্ডার এসেছে / New order', %s, '/farmer/orders', %s) "
                         "ON CONFLICT (user_id, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING",
                         (fid, o["order_number"], f"neworder:{order_id}"))
        conn.execute("UPDATE orders SET status = 'pending', verified_at = now(), verified_by = %s, verify_note = %s "
                     "WHERE id = %s AND status = 'pending_confirmation'", (actor_id, note, order_id))
        _audit(conn, actor_id, "order.verify", "order", order_id, reason=note,
               meta={"guest": True, "items": len(checked), "farmers": sorted(farmers)})
        return {"ok": True}


def awaiting_count() -> int:
    return int(fetch_one("SELECT count(*) AS n FROM orders WHERE status = 'pending_confirmation'")["n"])
