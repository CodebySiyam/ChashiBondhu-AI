"""UI-4: guest checkout. A guest can order without an account; the order waits as 'pending_confirmation' until an
ADMIN phones the buyer and confirms. Only then are the order items made, so only then can a farmer see it.

Offline tests use the fakes of test_web_market (no database). Database tests run only when asked:
    $env:CB_DB_TESTS="1"; python -m pytest -q tests/test_ui4_guest_checkout.py
They need migrations 001-013 and delete their own rows afterwards (audit rows stay, by design).
"""
from __future__ import annotations

import hashlib
import os
import re
import secrets
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("fastapi.testclient")
from fastapi.testclient import TestClient  # noqa: E402

from chashibondhu.web import repo, repo_auth, repo_guest  # noqa: E402
from test_web_market import ROW, app, login  # noqa: E402,F401  (re-used fixture)

DB = os.environ.get("CB_DB_TESTS") == "1"
db_only = pytest.mark.skipif(not DB, reason="set CB_DB_TESTS=1 to run database tests")
LINE = {"id": 1, "title": "Diamond Alu", "unit": "kg", "price_per_unit": Decimal("40"), "discount_price": Decimal("35"),
        "price_now": Decimal("35"), "stock": Decimal("100"), "min_order": Decimal("1"), "status": "active",
        "listing_type": "available", "image_path": None, "farmer_id": 7, "farmer_name": "Rahim",
        "farmer_status": "active"}
FORM = {"full_name": "করিম উদ্দিন", "phone": "০১৮১২-৩৪৫৬৭৮", "delivery_address": "লটাখোলা, দোহার, ঢাকা",
        "note": "বিকেলে দিলে ভালো", "payment": "cod"}


@pytest.fixture()
def shop(app, monkeypatch):  # noqa: F811 - pytest fixture from test_web_market
    """The market app + fake guest SQL. app.guest records every call."""
    g: dict = {"checked": [], "placed": [], "cancel": [], "hits": 0}

    def check_line(lid, qty):
        g["checked"].append((lid, qty))
        return "ok" if lid == 1 and qty <= LINE["stock"] else ("no_stock" if lid == 1 else "unavailable")

    def place(wanted, name, phone, address, note, fee, token_hash):
        g["placed"].append({"wanted": dict(wanted), "name": name, "phone": phone, "address": address, "note": note,
                            "hash": token_hash})
        return g.get("place_result") or {"ok": True, "order_number": "CB261211-00042"}

    def rate_hit(key, limit, minutes):
        g["hits"] += 1
        return g.get("rate_ok", True)

    monkeypatch.setenv("WEB_SESSION_SECRET", "x" * 40)            # rate keys are HMACs with this secret
    m = monkeypatch.setattr
    m(repo_guest, "check_line", check_line)
    m(repo_guest, "cart_lines", lambda wanted: [{**LINE, "want": q} for lid, q in wanted.items() if lid == 1])
    m(repo_guest, "place_guest_order", place)
    m(repo_guest, "guest_cancel", lambda h: g["cancel"].append(h) or "ok")
    m(repo_auth, "rate_hit", rate_hit)
    app.guest = g
    return app


def csrf_of(html: str) -> str:
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m, "csrf missing"
    return m.group(1)


def add(c, qty="2", lid=1):
    tok = csrf_of(c.get("/market/1").text)
    return c.post("/cart/add", data={"csrf": tok, "listing_id": lid, "qty": qty}, follow_redirects=False)


def checkout(c, **over):
    page = c.get("/checkout").text
    form = {**FORM, "csrf": csrf_of(page), "token": re.search(r'name="token" value="([^"]+)"', page).group(1), **over}
    return c.post("/checkout", data=form, follow_redirects=False), form


# ---------------------------------------------------------------- product page + session cart
def test_guest_sees_buy_form_and_login_link(shop):
    html = TestClient(shop).get("/market/1").text
    assert 'action="/cart/add"' in html and "/login?as=customer&next=/market/1" in html
    assert "অ্যাকাউন্ট ছাড়াই অর্ডার দিতে পারবেন" in html
    assert 'action="/market/1/save"' not in html                      # saving / following stays for customers


def test_guest_cart_lives_in_the_session(shop):
    c = TestClient(shop)
    r = add(c, "2")
    assert r.status_code == 303 and r.headers["location"] == "/cart"
    assert add(c, "1.5").headers["location"] == "/cart"
    assert shop.guest["checked"][-1] == (1, Decimal("3.5"))           # "add" adds to what is already there
    page = c.get("/cart").text
    assert "Diamond Alu" in page and 'href="/checkout"' in page and "/cart/later" not in page
    assert re.search(r'href="/cart"[^>]*>.*?\(<span class="lang-bn">১</span>', page, re.S)   # header shows 1 product
    tok = csrf_of(page)
    c.post("/cart/update", data={"csrf": tok, "listing_id": 1, "qty": "5"})
    assert shop.guest["checked"][-1] == (1, Decimal("5"))
    c.post("/cart/remove", data={"csrf": tok, "listing_id": 1})
    assert "কার্ট খালি" in c.get("/cart").text


def test_guest_cart_refuses_bad_values(shop):
    c = TestClient(shop)
    assert add(c, "abc").headers["location"] == "/market/1"            # not a number
    assert add(c, "500").headers["location"] == "/market/1"            # more than the stock
    assert add(c, "2", lid=99).headers["location"] == "/market/99"     # not for sale
    assert "কার্ট খালি" in c.get("/cart").text
    tok = csrf_of(c.get("/login").text)
    c.post("/cart/update", data={"csrf": tok, "listing_id": 1, "qty": "3"})    # cannot update what is not in the cart
    assert "কার্ট খালি" in c.get("/cart").text


def test_guest_cart_holds_at_most_20_products(shop, monkeypatch):
    monkeypatch.setattr(repo_guest, "check_line", lambda lid, q: "ok")
    c = TestClient(shop)
    for lid in range(1, 21):
        add(c, "1", lid=lid)
    r = add(c, "1", lid=21)
    assert r.headers["location"] == "/market/21"
    assert "২০টি" in c.get("/market/1").text                           # the flash message says why


def test_farmers_still_cannot_buy(shop):
    f, tok = login(shop, "01711111111", "secret1")
    r = f.post("/cart/add", data={"csrf": tok, "listing_id": 1, "qty": "2"}, follow_redirects=False)
    assert r.status_code == 403 and not shop.guest["checked"]


# ---------------------------------------------------------------- guest checkout
def test_guest_checkout_page_explains_the_phone_check(shop):
    c = TestClient(shop)
    add(c)
    page = c.get("/checkout").text
    assert "ফোনে নিশ্চিত হওয়ার আগে অর্ডার কৃষকের কাছে যাবে না।" in page
    assert 'name="full_name"' in page and 'value="cod"' in page and 'value="bkash"' not in page
    assert "/login?as=customer&amp;next=/checkout" in page


@pytest.mark.parametrize("over,why", [({"full_name": " "}, "নাম"), ({"phone": "12345"}, "মোবাইল"),
                                      ({"delivery_address": "x"}, "ঠিকানা"), ({"payment": "bkash"}, "ক্যাশ")])
def test_guest_checkout_validation(shop, over, why):
    c = TestClient(shop)
    add(c)
    r, _ = checkout(c, **over)
    assert r.headers["location"] == "/checkout" and not shop.guest["placed"]
    assert why in c.get("/checkout").text


def test_guest_order_goes_to_the_tracking_link(shop):
    c = TestClient(shop)
    add(c, "2")
    r, form = checkout(c)
    loc = r.headers["location"]
    assert r.status_code == 303 and re.fullmatch(r"/order/track/[A-Za-z0-9_-]{43}", loc)
    (p,) = shop.guest["placed"]
    secret = loc.rsplit("/", 1)[1]
    assert p["hash"] == hashlib.sha256(secret.encode()).hexdigest() and secret not in p["hash"]   # only the hash
    assert p["phone"] == "+8801812345678" and p["name"] == "করিম উদ্দিন" and p["wanted"] == {1: Decimal("2")}
    cart = c.get("/cart").text
    assert "কার্ট খালি" in cart and "CB261211-00042" in cart and loc in cart       # cart emptied, link remembered
    again = c.post("/checkout", data=form, follow_redirects=False)                  # double click / back button
    assert again.headers["location"] == "/cart" and len(shop.guest["placed"]) == 1


@pytest.mark.parametrize("result,text", [({"ok": False, "duplicate": "CB261211-00007"}, "CB261211-00007"),
                                         ({"ok": False, "limit": "phone"}, "৩টি অর্ডার"),
                                         ({"ok": False, "limit": "busy"}, "অনেক অর্ডার"),
                                         ({"ok": False, "problems": [("Diamond Alu", "no_stock")]}, "এত পরিমাণ নেই")])
def test_guest_checkout_refusals(shop, result, text):
    shop.guest["place_result"] = result
    c = TestClient(shop)
    add(c)
    r, _ = checkout(c)
    assert r.headers["location"] == "/cart"
    assert text in c.get("/cart").text


def test_guest_orders_per_ip_are_limited(shop):
    shop.guest["rate_ok"] = False
    c = TestClient(shop)
    add(c)
    r, _ = checkout(c)
    assert r.headers["location"] == "/cart" and not shop.guest["placed"] and shop.guest["hits"] == 1


def test_login_moves_the_guest_cart_into_the_account(shop, monkeypatch):
    moved = []
    monkeypatch.setattr(repo, "cart_set", lambda cid, lid, q, add=False: moved.append((cid, lid, q, add)) or "ok")
    c = TestClient(shop)
    add(c, "2")
    tok = csrf_of(c.get("/login").text)
    from fake_auth import role_of
    from test_web_market import USERS
    c.post("/login", data={"csrf": tok, "phone": "01733333333", "password": "buyer12",
                           "as_role": role_of(USERS, "01733333333")})
    assert moved == [(9, 1, Decimal("2"), True)]


# ---------------------------------------------------------------- tracking link
ORDER = {"id": 5, "order_number": "CB261211-00042", "status": "pending_confirmation", "payment_method": "cod",
         "payment_status": "unpaid", "subtotal": Decimal("70"), "delivery_fee": Decimal("0"), "total": Decimal("70"),
         "delivery_address": "Dohar, Dhaka", "phone": "+8801812345678", "note": None, "guest_name": "Karim",
         "guest_lines": [], "verified_at": None, "created_at": "2026-12-11 16:40",
         "items": [{"title": "Diamond Alu", "unit": "kg", "unit_price": "35", "quantity": "2", "line_total": "70",
                    "farmer_status": None}]}


def test_tracking_page_is_private_and_honest(shop, monkeypatch):
    seen = []
    monkeypatch.setattr(repo_guest, "tracked_order", lambda h: seen.append(h) or dict(ORDER))
    secret = secrets.token_urlsafe(32)
    c = TestClient(shop)
    r = c.get(f"/order/track/{secret}")
    assert r.status_code == 200 and seen == [hashlib.sha256(secret.encode()).hexdigest()]
    assert r.headers["cache-control"] == "no-store" and r.headers["referrer-policy"] == "no-referrer"
    assert "noindex" in r.headers["x-robots-tag"] and 'name="robots" content="noindex' in r.text
    assert "ফোনে নিশ্চিতের অপেক্ষায়" in r.text and "Diamond Alu" in r.text
    assert "+8801812345678" not in r.text and "01812345678" not in r.text and "018" in r.text   # phone masked
    assert f'action="/order/track/{secret}/cancel"' in r.text                                 # can still cancel
    monkeypatch.setattr(repo_guest, "tracked_order", lambda h: {**ORDER, "status": "pending"})
    assert "/cancel" not in c.get(f"/order/track/{secret}").text                               # too late after the call


def test_tracking_link_rejects_wrong_or_unknown_secrets(shop, monkeypatch):
    monkeypatch.setattr(repo_guest, "tracked_order", lambda h: None)
    c = TestClient(shop)
    for bad in ("x", "a" * 42, "a" * 44, "../../etc"):
        assert c.get(f"/order/track/{bad}", headers={"accept": "text/html"}).status_code == 404
    assert c.get(f"/order/track/{secrets.token_urlsafe(32)}", headers={"accept": "text/html"}).status_code == 404


def test_guest_cancel_uses_the_hash(shop):
    secret = secrets.token_urlsafe(32)
    c = TestClient(shop)
    tok = csrf_of(c.get("/login").text)
    r = c.post(f"/order/track/{secret}/cancel", data={"csrf": tok}, follow_redirects=False)
    assert r.headers["location"] == f"/order/track/{secret}"
    assert shop.guest["cancel"] == [hashlib.sha256(secret.encode()).hexdigest()]
    assert c.post(f"/order/track/{secret}/cancel", data={"csrf": "bad"}).status_code == 400


def test_masked_phone():
    from chashibondhu.web.routes_guest import masked_phone
    assert masked_phone("+8801812345678") == "018••••••78" and masked_phone(None) == "••"


# ---------------------------------------------------------------- admin phone check
def test_admin_steps_for_a_waiting_guest_order():
    from chashibondhu.web.repo_admin_a2 import allowed_steps
    assert allowed_steps({"status": "pending_confirmation", "payment_status": "unpaid", "order_items": []}) == \
        ["verify", "cancel"]


@pytest.fixture()
def admin_app(shop, monkeypatch):
    from chashibondhu.web import repo_admin_a2 as r2, routes_admin_a2
    calls: list = []
    monkeypatch.setattr(routes_admin_a2, "require_perm", lambda req, perm: {"id": 3, "perms": {"orders"}})
    monkeypatch.setattr(r2, "order_detail", lambda n: {"id": 5, "order_number": n, "status": "pending_confirmation"})
    monkeypatch.setattr(repo_guest, "verify_order", lambda aid, oid, note: calls.append((aid, oid, note)) or
                        shop.guest.get("verify_result", {"ok": True}))
    shop.verify_calls = calls
    return shop


def test_admin_must_tick_the_phone_box(admin_app):
    c = TestClient(admin_app)
    tok = csrf_of(c.get("/login").text)
    url = "/admin-orders/CB261211-00042/step"
    c.post(url, data={"csrf": tok, "step": "verify"}, follow_redirects=False)
    assert admin_app.verify_calls == []                                     # no tick: nothing happens
    c.post(url, data={"csrf": tok, "step": "verify", "called": "1", "reason": "called at 4 pm"}, follow_redirects=False)
    assert admin_app.verify_calls == [(3, 5, "called at 4 pm")]


def test_admin_sees_why_a_guest_order_cannot_be_confirmed(admin_app):
    admin_app.guest["verify_result"] = {"ok": False, "code": "problems", "problems": [("Diamond Alu", "price_changed")]}
    c = TestClient(admin_app)
    tok = csrf_of(c.get("/login").text)
    c.post("/admin-orders/CB261211-00042/step", data={"csrf": tok, "step": "verify", "called": "1"},
           follow_redirects=False)
    assert "কৃষক দাম বদলেছেন" in c.get("/login").text                      # the flash is shown on the next page


def test_migration_013_matches_the_code():
    sql = (ROOT / "supabase" / "migrations" / "013_guest_checkout.sql").read_text(encoding="utf-8")
    assert "ALTER COLUMN customer_id DROP NOT NULL" in sql and "'pending_confirmation'" in sql
    assert "orders_confirmation_guest_only" in sql and "length(guest_token_hash) = 64" in sql
    assert sql.count("IF NEW.customer_id IS NULL THEN RETURN NEW") == 1 and "IF o.customer_id IS NULL" in sql
    assert "uq_orders_guest_token" in sql and "BEGIN;" in sql and "COMMIT;" in sql


# ================================================================ database (opt-in)
def _phone():
    return "+88019" + f"{secrets.randbelow(10**8):08d}"


@pytest.fixture
def world():
    from chashibondhu.web.db import execute, fetch_one
    from chashibondhu.web.passwords import hash_password
    ids: dict = {"orders": []}
    for key, role in (("boss", "admin"), ("farmer", "farmer")):
        ids[key] = fetch_one("INSERT INTO users (role, full_name, phone, password_hash) VALUES (%s, %s, %s, %s) "
                             "RETURNING id", (role, f"Test {key}", _phone(), hash_password("Shapla#2026x")))["id"]
    execute("INSERT INTO admin_staff (user_id, is_super) VALUES (%s, true)", (ids["boss"],))
    ids["l1"] = fetch_one("INSERT INTO listings (farmer_id, title, unit, price_per_unit, quantity) VALUES "
                          "(%s, 'Test Guest Alu', 'kg', 40, 100) RETURNING id", (ids["farmer"],))["id"]
    yield ids
    users = [ids["boss"], ids["farmer"]]
    execute("DELETE FROM farmer_ledger WHERE farmer_id = ANY(%s)", (users,))
    execute("DELETE FROM orders WHERE id = ANY(%s) OR guest_lines @> %s::jsonb",
            (ids["orders"], f'[{{"listing_id": {ids["l1"]}}}]'))
    execute("DELETE FROM admin_staff WHERE user_id = ANY(%s)", (users,))
    execute("DELETE FROM listings WHERE farmer_id = ANY(%s)", (users,))
    execute("DELETE FROM users WHERE id = ANY(%s)", (users,))


def _place(w, qty="2", phone=None, secret=None):
    from chashibondhu.web.identity import token_hash
    secret = secret or secrets.token_urlsafe(32)
    res = repo_guest.place_guest_order({w["l1"]: Decimal(qty)}, "Guest Karim", phone or w.setdefault("phone", _phone()),
                                       "Dohar, Dhaka", None, Decimal("50"), token_hash(secret))
    if res.get("ok"):
        from chashibondhu.web.db import fetch_one
        w["orders"].append(fetch_one("SELECT id FROM orders WHERE order_number = %s", (res["order_number"],))["id"])
    return res, secret


@db_only
def test_db_guest_order_reaches_the_farmer_only_after_the_phone_check(world):
    from chashibondhu.web import repo_admin_a2 as r2
    from chashibondhu.web.db import fetch_all, fetch_one
    from chashibondhu.web.identity import token_hash
    res, secret = _place(world)
    assert res["ok"]
    oid = world["orders"][-1]
    o = fetch_one("SELECT * FROM orders WHERE id = %s", (oid,))
    assert (o["status"], o["customer_id"], o["total"]) == ("pending_confirmation", None, Decimal("130.00"))
    assert fetch_all("SELECT 1 FROM order_items WHERE order_id = %s", (oid,)) == []
    assert repo.farmer_order_items(world["farmer"]) == []                          # the farmer sees nothing yet
    assert repo.farmer_stats(world["farmer"])["new_orders"] == 0
    t = repo_guest.tracked_order(token_hash(secret))
    assert t["status"] == "pending_confirmation" and t["items"][0]["title"] == "Test Guest Alu"
    again, _ = _place(world)
    assert again == {"ok": False, "duplicate": o["order_number"]}                  # same phone, same products
    assert r2.order_detail(o["order_number"])["next"] == ["verify", "cancel"]
    assert repo_guest.verify_order(world["boss"], oid, "called 4 pm") == {"ok": True}
    assert repo_guest.verify_order(world["boss"], oid, None) == {"ok": False, "code": "not_allowed"}   # once only
    o = fetch_one("SELECT * FROM orders WHERE id = %s", (oid,))
    assert o["status"] == "pending" and o["verified_by"] == world["boss"] and o["verify_note"] == "called 4 pm"
    (item,) = repo.farmer_order_items(world["farmer"])
    assert item["customer_name"] == "Guest Karim" and item["quantity"] == Decimal("2")
    assert fetch_one("SELECT count(*) AS n FROM notifications WHERE user_id = %s AND dedupe_key = %s",
                     (world["farmer"], f"neworder:{oid}"))["n"] == 1
    assert repo_guest.guest_cancel(token_hash(secret)) == "too_late"
    # the whole normal flow works without a customer account (notification triggers skip guests)
    assert repo.set_item_farmer_status(world["farmer"], item["id"], "accepted") == "ok"
    assert r2.order_step(world["boss"], oid, "confirm", None) == "ok"
    for step in ("packed", "handed_over"):
        assert repo.set_item_farmer_status(world["farmer"], item["id"], step) == "ok"
    assert r2.order_step(world["boss"], oid, "ship", None) == "ok"
    assert r2.order_step(world["boss"], oid, "deliver", None) == "ok"
    assert r2.payment_step(world["boss"], oid, "paid", None) == "ok"
    assert fetch_one("SELECT sum(amount) AS s FROM farmer_ledger WHERE farmer_id = %s", (world["farmer"],))["s"] == 80
    assert fetch_one("SELECT quantity FROM listings WHERE id = %s", (world["l1"],))["quantity"] == 98
    assert [h["action"] for h in r2.order_detail(o["order_number"])["history"]][-1] == "order.verify"


@db_only
def test_db_cancelled_before_the_call_never_reaches_a_farmer(world):
    from chashibondhu.web import repo_admin_a2 as r2
    from chashibondhu.web.identity import token_hash
    res, secret = _place(world)
    oid = world["orders"][-1]
    assert r2.order_step(world["boss"], oid, "cancel", "buyer did not answer") == "ok"
    assert repo_guest.verify_order(world["boss"], oid, None)["code"] == "not_allowed"
    assert repo.farmer_order_items(world["farmer"]) == []
    res2, secret2 = _place(world, qty="3")
    assert repo_guest.guest_cancel(token_hash(secret2)) == "ok"
    assert repo_guest.tracked_order(token_hash(secret2))["status"] == "cancelled"
    assert repo_guest.guest_cancel(token_hash(secrets.token_urlsafe(32))) == "not_found"


@db_only
def test_db_changed_price_blocks_the_confirmation(world):
    from chashibondhu.web.db import execute, fetch_one
    _place(world)
    oid = world["orders"][-1]
    execute("UPDATE listings SET price_per_unit = 45 WHERE id = %s", (world["l1"],))
    res = repo_guest.verify_order(world["boss"], oid, None)
    assert res == {"ok": False, "code": "problems", "problems": [("Test Guest Alu", "price_changed")]}
    assert fetch_one("SELECT status FROM orders WHERE id = %s", (oid,))["status"] == "pending_confirmation"
    assert fetch_one("SELECT count(*) AS n FROM order_items WHERE order_id = %s", (oid,))["n"] == 0


@db_only
def test_db_limits_and_checks(world):
    from chashibondhu.web.db import execute
    for q in ("1", "2", "3"):
        assert _place(world, qty=q)[0]["ok"]
    assert _place(world, qty="4")[0] == {"ok": False, "limit": "phone"}             # 3 open orders per phone
    assert _place(world, qty="500", phone=_phone())[0]["problems"] == [("Test Guest Alu", "no_stock")]
    with pytest.raises(Exception):                                                   # only guests may wait
        execute("INSERT INTO orders (customer_id, status, subtotal, total, delivery_address, phone) "
                "VALUES (%s, 'pending_confirmation', 1, 1, 'x', 'y')", (world["farmer"],))
    with pytest.raises(Exception):                                                   # a guest order needs its data
        execute("INSERT INTO orders (customer_id, subtotal, total, delivery_address, phone) "
                "VALUES (NULL, 1, 1, 'x', 'y')")
