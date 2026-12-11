"""UI-2: one Login button in the header, one sign-in page and one sign-up page with a farmer / customer switch,
and Bangladesh phone numbers in any common format stored as one E.164 number.

Offline: uses the in-memory fakes of test_web_farmer (no database, no network).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chashibondhu.web.phone import PHONE_INVALID, local_format, normalize_phone, phone_problem  # noqa: E402
from test_web_farmer import client, csrf_of  # noqa: E402,F401  (re-used fixture)

E164 = "+8801712345678"


# ---------------------------------------------------------------- phone numbers
@pytest.mark.parametrize("raw", ["01712345678", "+8801712345678", "8801712345678", "008801712345678", "1712345678",
                                 "০১৭১২৩৪৫৬৭৮", "+৮৮০১৭১২৩৪৫৬৭৮", "৮৮০১৭১২৩৪৫৬৭৮", "+880 1712-345678",
                                 "(017) 1234-5678", "017.1234.5678", " 01712 345678 "])
def test_every_common_format_becomes_one_number(raw):
    assert normalize_phone(raw) == E164


@pytest.mark.parametrize("raw", ["", None, "0171234567", "017123456789", "01212345678", "+880174094118",
                                 "+8811712345678", "+4401712345678", "abc", "০১৭১২৩", "1" * 40])
def test_wrong_or_incomplete_numbers_are_refused(raw):
    assert normalize_phone(raw) is None


def test_phone_messages_and_local_format():
    assert phone_problem("01712345678") is None
    assert phone_problem("  ")[1] == "Mobile number is required."
    assert phone_problem("017") == PHONE_INVALID and "১১ সংখ্যা" in PHONE_INVALID[0]
    assert local_format(E164) == "01712345678" and local_format(None) == ""


def test_valid_is_not_verified():
    """A well-formed number is not a verified number: nothing in phone.py may claim ownership was proved."""
    src = (ROOT / "src" / "chashibondhu" / "web" / "phone.py").read_text(encoding="utf-8")
    assert "NOT verified" in src and not re.search(r"verified\s*=\s*True", src)


def _register(c, phone, name="রহিম মিয়া"):
    tok = csrf_of(c.get("/register").text)
    return c.post("/register", data={"csrf": tok, "full_name": name, "phone": phone, "password": "secret12",
                                     "password2": "secret12"}, follow_redirects=False)


@pytest.mark.parametrize("typed", ["+880 1712-345678", "০১৭১২৩৪৫৬৭৮", "1712345678", "008801712345678"])
def test_registration_stores_e164_whatever_was_typed(client, typed):
    r = _register(client, typed)
    assert r.status_code == 303 and r.headers["location"] == "/farmer"
    (user,) = client.db.users.values()
    assert user["phone"] == E164


def test_same_number_in_another_format_is_the_same_account(client):
    _register(client, "01712345678")
    client.post("/logout", data={"csrf": csrf_of(client.get("/farmer").text)})
    again = _register(client, "+৮৮০ ১৭১২-৩৪৫৬৭৮")
    assert again.status_code == 400 and len(client.db.users) == 1


def test_bad_number_gets_a_clear_message(client):
    r = _register(client, "+880174094118")                    # one digit short
    assert r.status_code == 400 and "১১ সংখ্যা" in r.text and not client.db.users


def test_minimal_farmer_signup_needs_no_farm_details(client):
    r = _register(client, "01712345678")                      # no area, land or crops
    assert r.status_code == 303
    (uid, user), = client.db.users.items()
    assert client.db.profiles[uid]["main_crops"] == [] and client.db.profiles[uid]["land_decimal"] is None


# ---------------------------------------------------------------- header + menu
def _header(html):
    return html[html.index('<header class="cb-nav"'):html.index("</header>")]


def test_guest_header_has_one_login_button(client):
    head = _header(client.get("/").text)
    assert head.count('href="/login"') == 1 and 'class="cb-login-btn' in head
    assert "/login?as=" not in head and "/register" not in head and "cb-menu" not in head
    nav = head[head.index('<ul class="cb-links">'):]
    for label in ("হোম", "বাজার", "কৃষি খবর", "AI সহায়তা"):
        assert label in nav


def test_guest_menu_and_footer_have_no_duplicate_logins(client):
    html = client.get("/").text
    drawer = html[html.index('<nav class="cb-drawer"'):html.index("</nav>", html.index('<nav class="cb-drawer"'))]
    assert drawer.count('href="/login"') == 1 and drawer.count('href="/register"') == 1 and "/login?as=" not in drawer
    foot = html[html.index("<footer"):html.index("</footer>")]
    assert "/login?as=" not in foot and "/register/customer" not in foot


def test_logged_in_farmer_sees_account_menu_not_login(client):
    _register(client, "01712345678")
    head = _header(client.get("/farmer").text)
    assert 'class="cb-login-btn' not in head and "cb-menu" in head


# ---------------------------------------------------------------- sign-in page
def test_login_page_switches_role_in_place(client):
    farmer = client.get("/login").text
    customer = client.get("/login?as=customer").text
    for html in (farmer, customer):
        assert 'class="cb-roletabs"' in html and "cb-switch" not in html and "cb-portal" not in html
        assert html.count('aria-current="true"') == 1
    assert 'id="phone"' in farmer and 'id="email"' not in farmer and 'href="/register?as=farmer"' in farmer
    assert 'id="email"' in customer and 'href="/register?as=customer"' in customer


# ---------------------------------------------------------------- sign-up page
def test_one_signup_page_for_both_roles(client):
    farmer = client.get("/register").text
    customer = client.get("/register?as=customer").text
    old = client.get("/register/customer").text
    assert 'action="/register"' in farmer and 'name="main_crops"' in farmer and 'name="email"' not in farmer
    assert 'action="/register/customer"' in customer and 'name="email"' in customer
    assert 'name="land"' not in customer and 'name="main_crops"' not in customer      # no farmer fields for buyers
    assert 'action="/register/customer"' in old                                       # the old link still works
    for html in (farmer, customer):
        assert 'href="/register?as=farmer"' in html and 'href="/register?as=customer"' in html


def test_farm_details_are_optional_and_folded(client):
    html = client.get("/register").text
    more = html[html.index('<details class="cb-fs cb-fs-more"'):html.index("</details>")]
    assert 'name="land"' in more and 'name="main_crops"' in more and " open" not in more.split(">")[0]
    form = html[html.index('action="/register"'):]
    req = re.findall(r'<input[^>]*name="([a-z_0-9]+)"[^>]*required', form)
    assert sorted(set(req)) == ["full_name", "password", "password2", "phone"]


def _rows_close_before(html, hint_id):
    """True when the help text comes after its row is closed (so it cannot push one input lower than the other)."""
    hint = html.index(f'id="{hint_id}"')
    row = html.rindex('<div class="cb-row2">', 0, hint)
    seg = html[row:hint]
    return seg.count("<div") == seg.count("</div>")


@pytest.mark.parametrize("url", ["/register", "/register?as=customer"])
def test_help_text_sits_under_the_whole_row(client, url):
    html = client.get(url).text
    assert _rows_close_before(html, "phoneHint") and _rows_close_before(html, "pwHint")
    assert 'aria-describedby="phoneHint"' in html and html.count('aria-describedby="pwHint"') == 2


def test_signup_and_login_mark_the_bottom_bar(client):
    for url in ("/login", "/register"):
        bar = client.get(url).text.split('<nav class="cb-bottom"')[1]
        assert '<a href="/login" aria-current="page">' in bar
