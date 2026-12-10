"""UI-1 design system: colours, contrast, fonts, icons, theme, phone bottom bar, offline cache list.

Offline: reads the CSS / templates and renders one template with Jinja. No database, no network.
"""
from __future__ import annotations

import colorsys
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
WEB = ROOT / "src" / "chashibondhu" / "web"
STATIC, TPL = WEB / "static", WEB / "templates"
CSS = (STATIC / "cb.css").read_text(encoding="utf-8")


def _files():
    return (list(TPL.rglob("*.html")) + [p for p in STATIC.glob("*.css")] + [p for p in STATIC.glob("*.js")])


# ---------------------------------------------------------------- colours
def _is_yellow_orange(hex6: str) -> bool:
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, light, sat = colorsys.rgb_to_hls(r, g, b)
    return sat > 0.35 and 25 <= h * 360 <= 65 and light > 0.25


def test_no_yellow_gold_or_orange_anywhere():
    bad = []
    for f in _files():
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            bad += [f"{f.name}:{n} #{h}" for h in re.findall(r"#([0-9A-Fa-f]{6})\b", line) if _is_yellow_orange(h)]
            if re.search(r"rgba?\(\s*2[0-9]{2},\s*(1[5-9][0-9]|2[0-9]{2}),\s*[0-9]{1,2}\b", line):
                bad.append(f"{f.name}:{n} rgb yellow")
    assert bad == [], bad


def _tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"(--cb-[a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", block))


def _theme_tokens():
    light_block = CSS[CSS.index(":root {"):CSS.index(":root[data-theme=\"dark\"] {")]
    dark_block = CSS[CSS.index(":root[data-theme=\"dark\"] {"):CSS.index("/* language switch")]
    light = _tokens(light_block)
    return light, {**light, **_tokens(dark_block)}


def _lum(hex6: str) -> float:
    def ch(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    h = hex6.lstrip("#")
    r, g, b = (ch(h[i:i + 2]) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [  # (text, background, minimum)  WCAG 2.2 AA: 4.5 text, 3.0 for borders / focus rings
    ("--cb-ink", "--cb-bg", 7.0), ("--cb-ink", "--cb-surface-2", 7.0), ("--cb-ink-2", "--cb-bg", 4.5),
    ("--cb-ink-2", "--cb-surface", 4.5), ("--cb-ink-2", "--cb-surface-2", 4.5), ("--cb-paddy", "--cb-surface", 4.5),
    ("--cb-action-ink", "--cb-action", 4.5), ("--cb-action-ink", "--cb-action-hover", 4.5),
    ("--cb-bad", "--cb-bad-bg", 4.5), ("--cb-bad", "--cb-surface", 4.5), ("--cb-ok", "--cb-soft", 4.5),
    ("--cb-line-strong", "--cb-surface", 3.0), ("--cb-focus", "--cb-bg", 3.0), ("--cb-focus", "--cb-surface", 3.0),
]


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_token_contrast_meets_wcag_aa(theme):
    light, dark = _theme_tokens()
    tok = light if theme == "light" else dark
    low = [(a, b, round(contrast(tok[a], tok[b]), 2)) for a, b, need in PAIRS if contrast(tok[a], tok[b]) < need]
    assert low == [], low


def test_brief_palette_is_used():
    light, dark = _theme_tokens()
    assert (light["--cb-brand"], light["--cb-action"], light["--cb-bg"], light["--cb-ink"]) == \
        ("#14532D", "#15803D", "#FFFFFF", "#17231B")
    assert (dark["--cb-bg"], dark["--cb-surface"], dark["--cb-ink"], dark["--cb-action"]) == \
        ("#101C15", "#1C2B21", "#FFFFFF", "#247A42")


def test_no_tiny_text():
    for name in ("cb.css", "cb-ui.css"):
        sizes = [float(x) for x in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", (STATIC / name).read_text(encoding="utf-8"))]
        assert min(sizes) >= 13, (name, min(sizes))       # 13px only for chart axis labels
    assert re.search(r"\.cb-page \{[^}]*font-size: 18px", CSS)                     # body text 18px


# ---------------------------------------------------------------- fonts + icons (self-hosted)
def test_no_font_or_icon_cdn():
    for f in TPL.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        assert "fonts.googleapis.com" not in text and "cdnjs.cloudflare.com" not in text, f.name


def test_font_files_exist_and_are_preloaded():
    fonts_css = (STATIC / "fonts" / "fonts.css").read_text(encoding="utf-8")
    for url in re.findall(r"url\((/static/fonts/[^)]+)\)", fonts_css):
        assert (WEB / url.lstrip("/")).is_file(), url
    assert "Noto Sans Bengali" in fonts_css and "Inter" in fonts_css
    base = (TPL / "base.html").read_text(encoding="utf-8")
    for url in re.findall(r'href="(/static/fonts/[^"?]+)', base):
        assert (WEB / url.lstrip("/")).is_file(), url
    assert '"Inter", "Noto Sans Bengali"' in CSS


def _build_icons():
    spec = importlib.util.spec_from_file_location("build_icons", ROOT / "scripts" / "build_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_icon_in_use_is_in_the_icon_subset():
    """Fails when a template uses a new icon: run scripts/build_icons.py again."""
    icons_css = (STATIC / "icons" / "icons.css").read_text(encoding="utf-8")
    have = set(re.findall(r"\.fa-([a-z0-9-]+)::before", icons_css))
    solid, regular = _build_icons().used_icons(_build_icons().source_files())
    missing = sorted(solid - have)
    assert missing == [], f"run: python scripts/build_icons.py --fa-dir <font-awesome-free>  (missing {missing})"
    for f in ("fa-solid.woff2", "icons.css"):
        assert (STATIC / "icons" / f).is_file()
    if regular:
        assert (STATIC / "icons" / "fa-regular.woff2").is_file()


# ---------------------------------------------------------------- theme
def test_light_is_the_default_theme():
    for name in ("base.html", "assistant.html"):
        text = (TPL / name).read_text(encoding="utf-8")
        assert "prefers-color-scheme" not in text, name                 # OS dark mode does not override
        assert 'th !== "dark"' in text or 'savedTheme === "dark"' in text, name


def test_theme_switch_is_labelled_in_the_menu():
    base = (TPL / "base.html").read_text(encoding="utf-8")
    drawer = base[base.index('<nav class="cb-drawer"'):base.index("</nav>", base.index('<nav class="cb-drawer"'))]
    assert "data-cb-theme" in drawer and "data-cb-theme-txt" in drawer and "অন্ধকার রং" in drawer
    assert 'class="cb-skip" href="#main"' in base and 'id="main"' in base


# ---------------------------------------------------------------- phone bottom bar
@pytest.fixture
def bottom():
    from chashibondhu.web.deps import templates

    def render(role, active=""):
        return templates.env.get_template("_bottom_nav.html").render(role=role, active=active, ai_ok=role in (None, "farmer", "admin"))
    return render


def _links(html):
    return re.findall(r'<a href="([^"]+)"', html)


def test_bottom_bar_per_role(bottom):
    farmer, customer, guest, admin = (bottom(r) for r in ("farmer", "customer", None, "admin"))
    assert _links(farmer) == ["/farmer", "/farmer/listings/new", "/farmer/orders", "/assistant"]
    assert _links(customer) == ["/", "/market", "/cart", "/customer/orders"]
    assert _links(guest) == ["/", "/market", "/assistant", "/login"]
    assert "/admin" in _links(admin)
    assert "/farmer" not in " ".join(_links(customer)) and "/admin" not in " ".join(_links(customer) + _links(farmer))
    for html in (farmer, customer, guest, admin):
        assert "data-cb-burger" in html and "মেনু" in html               # the 5th button opens the full menu
        assert len(re.findall(r"<(a|button) ", html)) <= 5                # never more than 5 places


def test_bottom_bar_marks_the_current_page(bottom):
    html = bottom("farmer", "add")
    assert re.search(r'<a href="/farmer/listings/new" aria-current="page">', html)
    assert html.count('aria-current="page"') == 1
    assert 'aria-current' not in bottom("customer", "c_settings")


def test_bottom_bar_does_not_cover_the_page():
    assert ".cb-has-bottom .cb-foot { padding-bottom: calc(var(--cb-bottom-h)" in CSS
    assert "inset: var(--cb-nav-h) 0 var(--cb-bottom-h) 0" in CSS                   # menu ends above the bar
    ai = (STATIC / "ai_chat.css").read_text(encoding="utf-8")
    assert "height: calc(100dvh - var(--cb-bottom-h))" in ai                        # chat box stays visible


# ---------------------------------------------------------------- offline cache (service worker)
def test_service_worker_caches_the_files_base_html_loads():
    sw = (STATIC / "sw.js").read_text(encoding="utf-8")
    shell = re.findall(r'"(/static/[^"]+)"', sw[sw.index("SHELL_URLS"):sw.index("];", sw.index("SHELL_URLS"))])
    base = (TPL / "base.html").read_text(encoding="utf-8")
    for url in re.findall(r'(?:href|src)="(/static/(?:cb|cb-ui|fonts/fonts|icons/icons)\.(?:css|js)\?v=\d+)"', base):
        assert url in shell, url
    for url in shell:
        assert (WEB / url.split("?")[0].lstrip("/")).is_file(), url
