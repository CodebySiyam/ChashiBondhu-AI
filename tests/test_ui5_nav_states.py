"""UI-5: one phone menu (☰) for farmers and customers, and hover / selected / focus states that stay readable.

Offline: renders the real templates with Jinja and reads the real CSS / JS. The browser checks (320-1280px, light and
dark, mouse, touch and keyboard) were run separately with Playwright; these tests keep the rules from coming back.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
WEB = ROOT / "src" / "chashibondhu" / "web"
TPL = WEB / "templates"
CSS = "\n".join((WEB / "static" / n).read_text(encoding="utf-8") for n in ("cb.css", "cb-ui.css"))

FARMER_LINKS = ["/farmer", "/farmer/listings/new", "/farmer/listings", "/farmer/forecasts", "/farmer/orders",
                "/farmer/earnings", "/farmer/prices", "/assistant", "/farmer/farm", "/farmer/tips",
                "/farmer/complaints", "/farmer/drafts", "/farmer/profile"]
CUSTOMER_LINKS = ["/customer", "/market", "/shop-assistant", "/cart", "/customer/orders", "/customer/saved",
                  "/requests", "/customer/notifications", "/customer/complaints", "/customer/settings"]


@pytest.fixture(scope="module")
def page():
    pytest.importorskip("jinja2")
    from chashibondhu.web.deps import templates

    def render(role, active="", layout=None):
        user = None if role is None else {"id": 7, "role": role, "name": "রহিম"}
        ctx = dict(request=SimpleNamespace(session={}), user=user, active=active, csrf="tok", flashes=[])
        if layout == "farmer":
            src = '{% extends "farmer/_layout.html" %}{% block farmer_content %}PAGE{% endblock %}'
        elif layout == "customer":
            src = '{% extends "customer/_layout.html" %}{% block page %}PAGE{% endblock %}'
        else:
            src = '{% extends "base.html" %}{% block content %}PAGE{% endblock %}'
        return templates.env.from_string(src).render(**ctx)
    return render


def drawer(html):
    start = html.index('<nav class="cb-drawer"')
    return html[start:html.index("</nav>", start)]


def links(html):
    return re.findall(r'<a href="([^"]+)"', html)


# ---------------------------------------------------------------- one list for sidebar and phone menu
def test_menus_are_defined_once():
    menus = (TPL / "_role_menus.html").read_text(encoding="utf-8")
    assert "FARMER_MENU" in menus and "CUSTOMER_MENU" in menus
    side = (TPL / "farmer" / "_sidebar.html").read_text(encoding="utf-8")
    cust = (TPL / "customer" / "_layout.html").read_text(encoding="utf-8")
    base = (TPL / "base.html").read_text(encoding="utf-8")
    assert "import FARMER_MENU" in side and "{% set MENU" not in side
    assert "import CUSTOMER_MENU" in cust and "{% set MENU" not in cust
    assert "import FARMER_MENU, CUSTOMER_MENU" in base


def test_farmer_phone_menu_has_every_farmer_page_and_marks_the_current_one(page):
    d = drawer(page("farmer", "orders", "farmer"))
    got = links(d)
    assert got[:len(FARMER_LINKS)] == FARMER_LINKS
    assert len(got) == len(set(got))                                         # nothing twice
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', d) == ["/farmer/orders"]
    assert not any(h.startswith("/customer") or h in ("/cart", "/shop-assistant", "/admin") for h in got)
    assert "আমার খামার" in d and "লগআউট" in d


def test_customer_phone_menu_has_every_customer_page_and_no_farmer_pages(page):
    d = drawer(page("customer", "c_saved", "customer"))
    got = links(d)
    assert got[:len(CUSTOMER_LINKS)] == CUSTOMER_LINKS
    assert len(got) == len(set(got))
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', d) == ["/customer/saved"]
    assert not any(h.startswith("/farmer") or h.startswith("/assistant") or h == "/admin" for h in got)
    assert "আমার অ্যাকাউন্ট" in d


def test_sidebar_and_phone_menu_show_the_same_pages(page):
    for role, layout in (("farmer", "farmer"), ("customer", "customer")):
        html = page(role, "", layout)
        side = html[html.index('<nav class="cb-side"'):html.index("</nav>", html.index('<nav class="cb-side"'))]
        assert links(side) == links(drawer(html))[:len(links(side))]


def test_guest_and_admin_menus_are_unchanged_in_kind(page):
    g = drawer(page(None, "home"))
    assert "আমার খামার" not in g and "আমার অ্যাকাউন্ট" not in g
    assert links(g).count("/login") == 1 and links(g).count("/register") == 1
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', g) == ["/"]
    a = drawer(page("admin", "admin_dash"))
    assert "/admin" in links(a) and "/farmer" not in links(a) and "/customer" not in links(a)


def test_phone_hides_only_the_farmer_and_customer_tab_row():
    for name in ("farmer/_layout.html", "customer/_layout.html"):
        assert "cb-fdash cb-fdash-menu" in (TPL / name).read_text(encoding="utf-8"), name
    assert "cb-fdash-menu" not in (TPL / "admin" / "_layout.html").read_text(encoding="utf-8")
    block = re.search(r"@media \(max-width: 979px\) \{\s*\.cb-fdash-menu > \.cb-side \{ display: none; \}", CSS)
    assert block, "the sidebar row must be hidden below 980px"
    assert "@media (min-width: 980px) {\n  .cb-fdash { grid-template-columns: 250px" in CSS   # same breakpoint


def test_bottom_bar_stays_and_opens_the_same_menu(page):
    html = page("farmer", "dash", "farmer")
    bottom = html[html.index('<nav class="cb-bottom"'):]
    assert 'data-cb-burger aria-controls="cbDrawer"' in bottom
    assert links(bottom[:bottom.index("</nav>")]) == ["/farmer", "/farmer/listings/new", "/farmer/orders", "/assistant"]


# ---------------------------------------------------------------- menu behaviour (cb.js)
def test_menu_script_closes_on_outside_click_link_escape_and_wide_screens():
    js = (WEB / "static" / "cb.js").read_text(encoding="utf-8")
    assert 'setDrawer(!drawerOpen(), burger)' in js                          # same button opens and closes
    assert 'e.target.closest("#cbDrawer a")' in js and "if (!inMenu" in js   # outside click / chosen link closes
    assert 'setDrawer(false, "esc")' in js and "opener.focus()" in js        # Escape returns focus to ☰
    assert '"(min-width: 980px)"' in js and '"pageshow"' in js
    assert 'classList.toggle("cb-menu-open", open)' in js
    base = (TPL / "base.html").read_text(encoding="utf-8")
    assert 'aria-expanded="false" aria-controls="cbDrawer"' in base and "data-cb-scrim" in base


# ---------------------------------------------------------------- hover / selected states (the white-on-white bug)
def _rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        yield [s.strip() for s in sel.split(",")], body


def _base(sel):
    return re.sub(r"\b(a|button|li|span)(?=\.)", "", sel).strip()


def test_hover_never_repaints_the_selected_item():
    """Root cause of the bug: `.cb-side a:hover` came after `.cb-side a[aria-current="page"]` with the same specificity,
    so hovering the selected item made it near-white with white text. A hover rule for anything that has a selected
    state must skip the selected item (or be the same rule as the selected state)."""
    rules = list(_rules(CSS))
    selected = set()
    for sels, _ in rules:
        for s in sels:
            m = re.match(r"(.+?)\[aria-current[^\]]*\]$", _base(s))
            if m:
                selected.add(m.group(1).strip())
    assert {".cb-side a", ".cb-drawer a", ".cb-pg-num", ".cb-tabs a", ".cb-cat"} <= selected
    bad = []
    for sels, body in rules:
        if not re.search(r"(background|color)\s*:", body):
            continue
        for s in sels:
            b = _base(s)
            if b.endswith(":hover") and b[:-6].strip() in selected:
                together = any(_base(o).startswith(b[:-6].strip() + "[aria-current") for o in sels)
                if not together:
                    bad.append(s)
    assert not bad, bad


def test_selected_items_are_white_on_green_and_hover_is_soft_green():
    for sel in ('.cb-side a[aria-current="page"]', '.cb-drawer a[aria-current="page"]'):
        rule = re.search(re.escape(sel) + r" \{([^}]*)\}", CSS).group(1)
        assert "var(--cb-action)" in rule and "var(--cb-action-ink)" in rule, sel
    assert '.cb-side a:not([aria-current="page"]):hover' in CSS
    assert '.cb-drawer a:not([aria-current="page"]):hover { background: var(--cb-soft); }' in CSS
    assert "a.cb-pg-num:not([aria-current]):hover" in CSS


def test_disabled_buttons_look_disabled_and_do_not_light_up():
    assert ('.cb-btn:disabled, .cb-btn[aria-disabled="true"], .cb-mini:disabled, .cb-chip-btn:disabled '
            '{ opacity: .55; cursor: not-allowed; }') in CSS
    assert ".cb-btn-main:disabled:hover { background: var(--cb-action); }" in CSS


def test_keyboard_focus_shows_on_the_green_header_and_footer():
    assert ".cb-nav :focus-visible, .cb-foot-green :focus-visible { outline-color: #fff; }" in CSS
    assert ".cb-page :focus-visible { outline: 3px solid var(--cb-focus)" in CSS


# ---------------------------------------------------------------- phone header
def test_phone_header_keeps_logo_language_colour_and_menu():
    assert "@media (max-width: 979px) { .cb-tools > [data-cb-theme] { display: none; } }" not in CSS
    assert "@media (max-width: 359px) { .cb-tools > [data-cb-theme] { display: none; } }" in CSS
    assert ".cb-tools:has(.cb-net:not([hidden])) > [data-cb-theme] { display: none; }" in CSS   # farmer chip needs room
    base = (TPL / "base.html").read_text(encoding="utf-8")
    drawer_src = base[base.index('<nav class="cb-drawer"'):base.index("</nav>", base.index('<nav class="cb-drawer"'))]
    assert "data-cb-lang" in drawer_src and "data-cb-theme" in drawer_src   # always reachable in the menu too


def test_search_field_cannot_push_the_page_wider_on_small_phones():
    assert ".cb-search input { flex: 1; min-width: 0;" in CSS


def test_no_yellow_orange_or_gold_added():
    added = CSS[CSS.index("/* ===================== UI-5"):]
    for bad in ("#FFD", "#FFC", "#FB", "#F59E0B", "#EAB308", "orange", "gold", "yellow"):
        assert bad.lower() not in added.lower(), bad
