"""Marketplace (public browsing) + cart + checkout.

/market                 search, filters, two sections (fresh products / tools & equipment)
/market/suggest         autocomplete JSON (only words that match real active listings)
/market/{id}            product details + related products
/cart, /checkout        customers (cart in the database) and guests (UI-4: cart in the signed session, order waits
                        for an admin's phone check, see repo_guest.py); farmers and admins cannot buy.
                        Prices and stock are always re-checked on the server.
"""
from __future__ import annotations

import os
import re
import secrets
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from chashibondhu.web import paging, repo, repo_auth, repo_guest
from chashibondhu.web.deps import check_csrf, crop_ids, current_user, flash, render, require_any_role
from chashibondhu.web.identity import new_link_token, rate_key, token_hash
from chashibondhu.web.phone import normalize_phone
from chashibondhu.web.routes_farmer import CATEGORIES
from chashibondhu.web.routes_public import parse_decimal

router = APIRouter(include_in_schema=False)
SORTS = ("best", "new", "price_asc", "price_desc")
BUYER = ("customer",)

PROBLEM_MSG = {
    "unavailable": ("পণ্যটি এখন বিক্রি হচ্ছে না", "no longer for sale"),
    "preorder": ("এটি আগাম ফসল — এখন কেনা যায় না", "this is a pre-harvest item, not for sale yet"),
    "below_min": ("সর্বনিম্ন অর্ডারের চেয়ে কম", "below the minimum order"),
    "no_stock": ("এত পরিমাণ নেই", "not enough stock"),
    "own": ("নিজের পণ্য কেনা যায় না", "you cannot buy your own product"),
    "empty": ("কার্ট খালি", "the cart is empty"),
    "full": ("কার্টে সর্বোচ্চ ২০টি পণ্য রাখা যায়", "a cart can hold up to 20 products"),
    "price_changed": ("দাম বদলেছে", "the price has changed"),
}
GUEST_CART, GUEST_ORDERS = "gcart", "guest_orders"       # session keys (the session cookie is signed)
GUEST_CART_MAX = 20
GUEST_ORDERS_PER_IP_DAY = 10                             # guest orders one IP address may place in 24 hours


def delivery_fee() -> Decimal:
    """Flat delivery charge per order from .env (CB_DELIVERY_FEE, taka). 0 when not set."""
    try:
        v = Decimal(os.environ.get("CB_DELIVERY_FEE", "0"))
        return v if v >= 0 else Decimal("0")
    except ArithmeticError:
        return Decimal("0")


def _num(raw) -> Decimal | None:
    try:
        return parse_decimal(str(raw or ""))
    except ValueError:
        return None


def market_filters(params: dict, districts: list[str]) -> dict:
    """Clean every filter value; anything unknown is ignored."""
    f = {"q": " ".join(str(params.get("q") or "").split())[:80],
         "section": params.get("section") if params.get("section") in ("fresh", "tools") else "",
         "category": params.get("category") if params.get("category") in CATEGORIES else "",
         "district": params.get("district") if params.get("district") in districts else "",
         "min": _num(params.get("min")), "max": _num(params.get("max")),
         "avail": params.get("avail") if params.get("avail") in ("now", "preorder") else "",
         "organic": params.get("organic") == "1",
         "sort": params.get("sort") if params.get("sort") in SORTS else "best"}
    if f["min"] is not None and f["max"] is not None and f["min"] > f["max"]:
        f["min"], f["max"] = f["max"], f["min"]
    return f


@router.get("/market")
def market(request: Request):
    """Search and filters first, then pages of repo.PAGE_SIZE (16) in the database (LIMIT / OFFSET).
    A new search or filter has no `page`, so it always starts at page 1."""
    try:
        districts = repo.market_districts()
    except Exception:  # noqa: BLE001 - page still opens if the database is down
        districts = []
    f = market_filters(dict(request.query_params), districts)
    page = paging.parse_page(request.query_params.get("page"))
    qs = {k: v for k, v in request.query_params.items() if k != "page"}
    try:
        rows, total = repo.market_search(f, set(crop_ids()), page)
        db_ok = True
    except Exception:  # noqa: BLE001
        rows, total, db_ok = [], 0, False
    pages = paging.page_count(total, repo.PAGE_SIZE)
    if db_ok and page > pages:                     # e.g. an old link after products were sold: go to the last page
        return RedirectResponse(paging.page_url("/market", qs, pages, "products"), status_code=303)
    pg = paging.pagination(total, page, repo.PAGE_SIZE, "/market", qs, anchor="products")
    filtered = any(f[k] for k in ("q", "section", "category", "district", "avail", "organic")) or \
        f["min"] is not None or f["max"] is not None
    return render(request, "market/market.html", {"rows": rows, "total": total, "f": f, "page": pg["page"],
                                                  "pages": pages, "pg": pg, "filtered": filtered,
                                                  "districts": districts, "categories": CATEGORIES, "qs": qs,
                                                  "db_ok": db_ok, "active": "market"})


@router.get("/market/suggest")
def market_suggest(q: str = ""):
    q = q.strip()[:40]
    if not q:
        return {"items": []}
    try:
        return {"items": repo.suggest(q, set(crop_ids()))}
    except Exception:  # noqa: BLE001
        return JSONResponse({"items": [], "detail": "unavailable"}, status_code=503)


@router.get("/market/{listing_id}")
def product_page(request: Request, listing_id: int):
    item = repo.get_market_listing(listing_id)
    if not item:
        raise HTTPException(status_code=404)
    user = current_user(request)
    is_customer = bool(user and user.get("role") == "customer")
    from chashibondhu.web import repo_market_b1
    extras = repo_market_b1.product_extras(user["id"] if is_customer else None, item["id"], item["farmer_id"])
    return render(request, "market/product.html", {
        "item": item, "related": repo.related_listings(item), "x": extras,
        "in_compare": item["id"] in (request.session.get("compare") or []),
        "can_buy": is_customer, "guest_buy": user is None, "active": "market"})


# ================================================================ cart
def _buyer(request: Request) -> tuple[str, dict | None]:
    """("customer", user) or ("guest", None). Farmers and admins get 403, as before."""
    if current_user(request) is None:
        return "guest", None
    return "customer", require_any_role(request, BUYER)


def guest_cart(request: Request) -> dict[int, Decimal]:
    """The guest cart from the session: {listing_id: quantity}. Anything broken is dropped, never trusted."""
    raw = request.session.get(GUEST_CART)
    out: dict[int, Decimal] = {}
    if isinstance(raw, dict):
        for k, v in list(raw.items())[:GUEST_CART_MAX]:
            try:
                lid, q = int(k), Decimal(str(v))
                if lid > 0 and q > 0:
                    out[lid] = q
            except (ValueError, ArithmeticError):
                continue
    return out


def _save_guest_cart(request: Request, cart: dict[int, Decimal]) -> None:
    if cart:
        request.session[GUEST_CART] = {str(k): str(v) for k, v in cart.items()}
    else:
        request.session.pop(GUEST_CART, None)


def _guest_set(request: Request, listing_id: int, qty: Decimal, add: bool = False) -> str:
    cart = guest_cart(request)
    if listing_id not in cart and len(cart) >= GUEST_CART_MAX:
        return "full"
    want = qty + cart.get(listing_id, Decimal("0")) if add else qty
    res = repo_guest.check_line(listing_id, want)
    if res == "ok":
        cart[listing_id] = want
        _save_guest_cart(request, cart)
    return res


@router.post("/cart/add")
def cart_add(request: Request, listing_id: Annotated[int, Form()], qty: Annotated[str, Form()],
             csrf: Annotated[str, Form()] = ""):
    kind, user = _buyer(request)
    check_csrf(request, csrf)
    q = _num(qty)
    if not (q and q > 0):
        res = "below_min"
    else:
        res = repo.cart_set(user["id"], listing_id, q, add=True) if kind == "customer" else \
            _guest_set(request, listing_id, q, add=True)
    if res == "ok":
        flash(request, "ok", "কার্টে যোগ হয়েছে।", "Added to cart.")
        return RedirectResponse("/cart", status_code=303)
    flash(request, "bad", *PROBLEM_MSG.get(res, PROBLEM_MSG["unavailable"]))
    return RedirectResponse(f"/market/{listing_id}", status_code=303)


@router.post("/cart/update")
def cart_update(request: Request, listing_id: Annotated[int, Form()], qty: Annotated[str, Form()],
                csrf: Annotated[str, Form()] = ""):
    kind, user = _buyer(request)
    check_csrf(request, csrf)
    q = _num(qty)
    if not (q and q > 0):
        res = "below_min"
    elif kind == "customer":
        res = repo.cart_set(user["id"], listing_id, q)
    else:
        res = _guest_set(request, listing_id, q) if listing_id in guest_cart(request) else "unavailable"
    if res != "ok":
        flash(request, "bad", *PROBLEM_MSG.get(res, PROBLEM_MSG["unavailable"]))
    return RedirectResponse("/cart", status_code=303)


@router.post("/cart/remove")
def cart_remove(request: Request, listing_id: Annotated[int, Form()], csrf: Annotated[str, Form()] = ""):
    kind, user = _buyer(request)
    check_csrf(request, csrf)
    if kind == "customer":
        repo.cart_remove(user["id"], listing_id)
    else:
        cart = guest_cart(request)
        cart.pop(listing_id, None)
        _save_guest_cart(request, cart)
    return RedirectResponse("/cart", status_code=303)


def _view(lines: list[dict]) -> dict:
    for ln in lines:
        ln["problem"] = repo.line_problem(ln, ln["want"])
        ln["line_total"] = (ln["price_now"] * ln["want"]).quantize(Decimal("0.01"))
        ln["saving"] = ((ln["price_per_unit"] - ln["price_now"]) * ln["want"]).quantize(Decimal("0.01"))
    subtotal = sum((ln["line_total"] for ln in lines), Decimal("0"))
    discount = sum((ln["saving"] for ln in lines), Decimal("0"))
    fee = delivery_fee() if lines else Decimal("0")
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "fee": fee, "total": subtotal + fee,
            "blocked": any(ln["problem"] for ln in lines), "farmers": len({ln["farmer_id"] for ln in lines})}


def _cart_view(user_id: int) -> dict:
    return _view(repo.cart(user_id))


def _guest_view(request: Request) -> dict:
    cart = guest_cart(request)
    lines = repo_guest.cart_lines(cart)
    if len(lines) < len(cart):                       # a product was deleted: drop it from the session cart
        _save_guest_cart(request, {ln["id"]: cart[ln["id"]] for ln in lines})
    return {**_view(lines), "guest": True, "my_guest_orders": guest_orders(request)}


def guest_orders(request: Request) -> list[dict]:
    """This browser's recent guest orders (number + secret link), newest first."""
    raw = request.session.get(GUEST_ORDERS)
    out = []
    for x in raw if isinstance(raw, list) else []:
        if isinstance(x, list) and len(x) == 2 and all(isinstance(v, str) for v in x) and TRACK_RE.fullmatch(x[1]):
            out.append({"number": x[0][:20], "link": f"/order/track/{x[1]}"})
    return out[:5]


@router.get("/cart")
def cart_page(request: Request):
    kind, user = _buyer(request)
    view = _cart_view(user["id"]) if kind == "customer" else _guest_view(request)
    return render(request, "market/cart.html", {**view, "active": "cart"})


@router.get("/checkout")
def checkout_page(request: Request):
    kind, user = _buyer(request)
    view = _cart_view(user["id"]) if kind == "customer" else _guest_view(request)
    if not view["lines"]:
        return RedirectResponse("/cart", status_code=303)
    token = secrets.token_urlsafe(16)
    request.session["checkout_token"] = token          # one order per checkout page (double click safe)
    me = (repo.get_customer(user["id"]) or {}) if kind == "customer" else {}
    return render(request, "market/checkout.html", {**view, "me": me, "token": token, "active": "cart"})


@router.post("/checkout")
def checkout_submit(request: Request, delivery_address: Annotated[str, Form()], phone: Annotated[str, Form()],
                    full_name: Annotated[str, Form()] = "", note: Annotated[str, Form()] = "",
                    payment: Annotated[str, Form()] = "cod", token: Annotated[str, Form()] = "",
                    csrf: Annotated[str, Form()] = ""):
    kind, user = _buyer(request)
    check_csrf(request, csrf)
    if not token or token != request.session.get("checkout_token"):
        flash(request, "bad", "এই অর্ডারটি আগেই জমা হয়েছে বা পাতাটি পুরনো। আমার অর্ডার দেখুন।",
              "This order was already sent or the page is old. Check My orders.")
        return RedirectResponse("/customer/orders" if kind == "customer" else "/cart", status_code=303)
    address = " ".join(delivery_address.split())[:300]
    norm = normalize_phone(phone)
    name = " ".join(full_name.split())[:100]
    errors = []
    if kind == "guest" and len(name) < 2:
        errors.append(("আপনার নাম লিখুন।", "Write your name."))
    if len(address) < 5:
        errors.append(("ডেলিভারির ঠিকানা লিখুন (যেমন: লটাখোলা, দোহার, ঢাকা)।", "Write the delivery location (e.g. Lotakhole, Dohar, Dhaka)."))
    if not norm:
        errors.append(("সঠিক মোবাইল নম্বর দিন।", "Enter a valid mobile number."))
    if payment != "cod":                                 # only Cash on Delivery is live
        errors.append(("এখন শুধু ক্যাশ অন ডেলিভারি চালু আছে।", "Only Cash on Delivery is available now."))
    if errors:
        for e in errors:
            flash(request, "bad", *e)
        return RedirectResponse("/checkout", status_code=303)
    if kind == "guest":
        return _guest_checkout(request, name, address, norm, note.strip()[:500] or None)
    if 2 <= len(name) and name != user.get("name"):
        me = repo.get_customer(user["id"]) or {}
        repo.update_customer(user["id"], name, me.get("district_code"), me.get("upazila_code"), me.get("address"))
        request.session["user"] = {**user, "name": name}
    result = repo.place_order(user["id"], address, norm, note.strip()[:500] or None, delivery_fee())
    if not result["ok"]:
        for title, why in result["problems"]:
            bn, en = PROBLEM_MSG.get(why, PROBLEM_MSG["unavailable"])
            flash(request, "bad", f"{title}: {bn}" if title else bn, f"{title}: {en}" if title else en)
        return RedirectResponse("/cart", status_code=303)
    request.session.pop("checkout_token", None)
    flash(request, "ok", f"অর্ডার হয়েছে! নম্বর: {result['order_number']}", f"Order placed! Number: {result['order_number']}")
    return RedirectResponse(f"/customer/orders/{result['order_number']}", status_code=303)


TRACK_RE = re.compile(r"[A-Za-z0-9_-]{43}")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _guest_checkout(request: Request, name: str, address: str, phone: str, note: str | None):
    """Guest order: waits for an admin's phone check before any farmer sees it (repo_guest.place_guest_order)."""
    if not repo_auth.rate_hit(rate_key("guest_order_ip", _client_ip(request)), GUEST_ORDERS_PER_IP_DAY, 24 * 60):
        flash(request, "bad", "আজ এই সংযোগ থেকে অনেক অর্ডার হয়েছে। কাল আবার চেষ্টা করুন বা ক্রেতা অ্যাকাউন্ট খুলুন।",
              "Too many orders from this connection today. Try tomorrow or create a customer account.")
        return RedirectResponse("/cart", status_code=303)
    secret = new_link_token()
    result = repo_guest.place_guest_order(guest_cart(request), name, phone, address, note, delivery_fee(),
                                          token_hash(secret))
    if not result["ok"]:
        if result.get("duplicate"):
            flash(request, "bad", f"এই অর্ডারটি আগেই জমা হয়েছে (নম্বর {result['duplicate']})। আমরা শীঘ্রই ফোন করব।",
                  f"This order was already placed (number {result['duplicate']}). We will call you soon.")
        elif result.get("limit") == "phone":
            flash(request, "bad", "এই নম্বরে এখনো নিশ্চিত না হওয়া ৩টি অর্ডার আছে। আমরা ফোন করার পর আবার অর্ডার দিন।",
                  "This number already has 3 orders waiting for our call. Please order again after we call.")
        elif result.get("limit") == "busy":
            flash(request, "bad", "এখন অনেক অর্ডার নিশ্চিতের অপেক্ষায় আছে। একটু পরে চেষ্টা করুন বা ক্রেতা অ্যাকাউন্ট খুলুন।",
                  "Many orders are waiting for confirmation now. Try later or create a customer account.")
        for title, why in result.get("problems") or []:
            bn, en = PROBLEM_MSG.get(why, PROBLEM_MSG["unavailable"])
            flash(request, "bad", f"{title}: {bn}" if title else bn, f"{title}: {en}" if title else en)
        return RedirectResponse("/cart", status_code=303)
    request.session.pop("checkout_token", None)
    request.session.pop(GUEST_CART, None)
    older = [x for x in (request.session.get(GUEST_ORDERS) or []) if isinstance(x, list)]
    request.session[GUEST_ORDERS] = ([[result["order_number"], secret]] + older)[:5]
    flash(request, "ok", f"অর্ডার জমা হয়েছে! নম্বর: {result['order_number']}। আমাদের টিম ফোন করে নিশ্চিত করবে।",
          f"Order received! Number: {result['order_number']}. Our team will call you to confirm it.")
    return RedirectResponse(f"/order/track/{secret}", status_code=303)


# Phase B1 (saved items, favourite farmers, alerts, reviews, farmer page) lives in routes_market_b1.py
from chashibondhu.web.routes_market_b1 import router as _b1_router  # noqa: E402

router.include_router(_b1_router)

# Phase B2 (product comparison) lives in routes_market_b2.py
from chashibondhu.web.routes_market_b2 import router as _b2_router  # noqa: E402

router.include_router(_b2_router)

# Phase B3 (customer shopping assistant) lives in routes_shop_ai.py
from chashibondhu.web.routes_shop_ai import router as _shop_ai_router  # noqa: E402

router.include_router(_shop_ai_router)

# UI-4: guest order tracking link lives in routes_guest.py
from chashibondhu.web.routes_guest import router as _guest_router  # noqa: E402

router.include_router(_guest_router)
