"""Public pages: home (with market search), farmer registration, login, logout, listing photos."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse

from chashibondhu.web import repo
from chashibondhu.web.deps import (check_csrf, crop_ids, current_user, flash, login_session, render)
from chashibondhu.web.passwords import MIN_LENGTH, hash_password, verify_password
from chashibondhu.web.phone import normalize_phone

router = APIRouter(include_in_schema=False)
UPAZILA_RE = re.compile(r"^BD\d{8}$")


def home_for(user: dict | None) -> str:
    if not user:
        return "/"
    return {"farmer": "/farmer", "customer": "/customer"}.get(user.get("role", ""), "/")


def parse_decimal(raw: str | None, max_value: float = 1_000_000) -> Decimal | None:
    s = (raw or "").strip().translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
    if not s:
        return None
    try:
        d = Decimal(s)
    except InvalidOperation as e:
        raise ValueError("not a number") from e
    if d < 0 or d > Decimal(str(max_value)):
        raise ValueError("out of range")
    return d.quantize(Decimal("0.01"))


def area_codes(upazila_code: str | None) -> tuple[str | None, str | None]:
    """Upazila code BD20190009 -> (district BD2019, upazila BD20190009)."""
    code = (upazila_code or "").strip()
    if not UPAZILA_RE.match(code):
        return None, None
    return code[:6], code


LISTING_TYPES = {"available", "expected"}
LOGIN_ROLES = {"customer", "farmer", "admin"}


def market_filters(q: str, crop: str, type_: str) -> dict:
    """Clean the market search box values (anything unknown is ignored)."""
    query = " ".join((q or "").split())[:60]
    return {"q": query,
            "crop": crop if crop in crop_ids() else "",
            "type": type_ if type_ in LISTING_TYPES else ""}


@router.get("/")
def home(request: Request, q: str = "", crop: str = "",
         type: Annotated[str, Query(alias="type")] = ""):  # noqa: A002 - URL name stays "type"
    f = market_filters(q, crop, type)
    try:
        if f["q"] or f["crop"] or f["type"]:
            listings = repo.market_listings(f["q"], f["crop"] or None, f["type"] or None, limit=24)
        else:
            listings = repo.public_listings(12)
        counts = repo.public_counts()
    except Exception:  # noqa: BLE001 - home page still opens if the database is down
        listings, counts = [], None
    return render(request, "home.html", {"listings": listings, "counts": counts, "f": f})


@router.get("/login")
def login_page(request: Request, next: str = "", as_role: Annotated[str, Query(alias="as")] = "farmer"):
    if current_user(request):
        return RedirectResponse(home_for(current_user(request)), status_code=303)
    role = as_role if as_role in LOGIN_ROLES else "farmer"
    return render(request, "login.html", {"next": next if next.startswith("/") else "", "as_role": role})


@router.post("/login")
def login_submit(request: Request, phone: Annotated[str, Form()], password: Annotated[str, Form()],
                 csrf: Annotated[str, Form()] = "", next: Annotated[str, Form()] = "",
                 as_role: Annotated[str, Form()] = "farmer"):
    check_csrf(request, csrf)
    norm = normalize_phone(phone)
    user = repo.get_user_by_phone(norm) if norm else None
    error = None
    if not user:
        error = ("ফোন নম্বর বা পাসওয়ার্ড ভুল।", "Wrong phone number or password.")
    elif repo.is_locked(user):
        error = ("অনেকবার ভুল হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন।",
                 "Too many wrong tries. Please try again in 15 minutes.")
    elif not verify_password(password, user["password_hash"]):
        repo.record_login(user["id"], ok=False)
        error = ("ফোন নম্বর বা পাসওয়ার্ড ভুল।", "Wrong phone number or password.")
    elif user["status"] != "active":
        error = ("এই অ্যাকাউন্ট এখন বন্ধ আছে। অ্যাডমিনের সাথে যোগাযোগ করুন।",
                 "This account is not active. Please contact the admin.")
    if error:
        return render(request, "login.html", {"error": error, "phone": phone, "next": next,
                                              "as_role": as_role if as_role in LOGIN_ROLES else "farmer"},
                      status_code=400)
    repo.record_login(user["id"], ok=True)
    login_session(request, user)
    flash(request, "ok", f"স্বাগতম, {user['full_name']}!", f"Welcome, {user['full_name']}!")
    target = next if next.startswith("/") and not next.startswith("//") else home_for(user)
    return RedirectResponse(target, status_code=303)


@router.post("/logout")
def logout(request: Request, csrf: Annotated[str, Form()] = ""):
    check_csrf(request, csrf)
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@router.get("/register")
def register_page(request: Request):
    if current_user(request):
        return RedirectResponse(home_for(current_user(request)), status_code=303)
    return render(request, "register.html", {"form": {}})


@router.post("/register")
def register_submit(request: Request,
                    full_name: Annotated[str, Form()], phone: Annotated[str, Form()],
                    password: Annotated[str, Form()], password2: Annotated[str, Form()],
                    csrf: Annotated[str, Form()] = "", upazila_code: Annotated[str, Form()] = "",
                    upazila_label: Annotated[str, Form()] = "", land: Annotated[str, Form()] = "",
                    land_unit: Annotated[str, Form()] = "decimal",
                    main_crops: Annotated[list[str] | None, Form()] = None):
    check_csrf(request, csrf)
    form = {"full_name": full_name, "phone": phone, "upazila_code": upazila_code,
            "upazila_label": upazila_label, "land": land, "land_unit": land_unit,
            "main_crops": main_crops or []}
    errors = []
    name = " ".join(full_name.split())
    norm = normalize_phone(phone)
    if not 2 <= len(name) <= 100:
        errors.append(("নাম লিখুন।", "Please write your name."))
    if not norm:
        errors.append(("সঠিক মোবাইল নম্বর দিন (যেমন ০১৭১২৩৪৫৬৭৮)।", "Enter a valid mobile number (e.g. 01712345678)."))
    if len(password) < MIN_LENGTH:
        errors.append((f"পাসওয়ার্ড অন্তত {MIN_LENGTH} অক্ষরের হতে হবে।", f"Password must have at least {MIN_LENGTH} characters."))
    elif password != password2:
        errors.append(("দুইবার একই পাসওয়ার্ড লিখুন।", "The two passwords are not the same."))
    land_decimal, land_text = None, None
    try:
        amount = parse_decimal(land)
        if amount is not None:
            factor = {"decimal": Decimal("1"), "bigha": Decimal("33"), "acre": Decimal("100")}.get(land_unit)
            if factor is None:
                raise ValueError("unit")
            land_decimal = (amount * factor).quantize(Decimal("0.01"))
            land_text = f"{land.strip()} {land_unit}"
    except ValueError:
        errors.append(("জমির পরিমাণ সংখ্যায় লিখুন।", "Write the land size as a number."))
    crops_ok = [c for c in (main_crops or []) if c in crop_ids()]
    district_code, upa = area_codes(upazila_code)
    if norm and not errors and repo.get_user_by_phone(norm):
        errors.append(("এই নম্বরে আগেই অ্যাকাউন্ট আছে। লগইন করুন।", "An account with this number exists. Please log in."))
    if errors:
        return render(request, "register.html", {"form": form, "errors": errors}, status_code=400)
    user_id = repo.create_farmer(name, norm, hash_password(password), district_code, upa,
                                 land_decimal, land_text, crops_ok)
    login_session(request, {"id": user_id, "role": "farmer", "full_name": name})
    flash(request, "ok", "অ্যাকাউন্ট তৈরি হয়েছে। চাষীবন্ধুতে স্বাগতম!", "Account created. Welcome to ChashiBondhu!")
    return RedirectResponse("/farmer", status_code=303)


@router.get("/media/avatars/{name}")
def avatar_image(name: str):
    return _public_image("avatars", name)


@router.get("/media/listings/{name}")
def listing_image(name: str):
    return _public_image("listings", name)


def _public_image(folder: str, name: str):
    from chashibondhu.web.images import folder_dir
    if not re.fullmatch(r"[0-9a-f]{24}\.jpg", name):
        raise HTTPException(status_code=404)
    path = folder_dir(folder) / name
    if not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
