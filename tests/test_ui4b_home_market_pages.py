"""UI-4b: home preview of 2 rows (one market button, under the products) and market pages of 16.

Offline: the fakes of test_web_market. Database test (opt-in, CB_DB_TESTS=1): 40 real listings with the same time,
paged by the real SQL, must come back with no product missing and none twice.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("fastapi.testclient")
from fastapi.testclient import TestClient  # noqa: E402

from chashibondhu.web import paging, repo  # noqa: E402
from test_web_market import ROW, app  # noqa: E402,F401  (re-used fixture)

WEB = ROOT / "src" / "chashibondhu" / "web"
DB = os.environ.get("CB_DB_TESTS") == "1"


# ---------------------------------------------------------------- paging (pure)
@pytest.mark.parametrize("total,pages", [(0, 1), (1, 1), (16, 1), (17, 2), (32, 2), (33, 3), (48, 3), (49, 4)])
def test_page_count(total, pages):
    assert paging.page_count(total, 16) == pages


@pytest.mark.parametrize("raw,page", [(None, 1), ("", 1), ("2", 2), (" 3 ", 3), ("abc", 1), ("-1", 1), ("0", 1),
                                      ("2.5", 1), ("99999999", 1)])
def test_parse_page_never_fails(raw, page):
    assert paging.parse_page(raw) == page


def test_every_product_is_on_exactly_one_page():
    for total in (0, 1, 15, 16, 17, 40, 48, 49, 160):
        seen: list[int] = []
        for page in range(1, paging.page_count(total, 16) + 1):
            p = paging.pagination(total, page, 16, "/market", {})
            seen += list(range(p["first"], p["last"] + 1)) if total else []
        assert seen == list(range(1, total + 1)), total


def test_ranges_and_edges():
    p1 = paging.pagination(48, 1, 16, "/market", {"q": "alu"}, "products")
    assert (p1["first"], p1["last"], p1["pages"], p1["prev"]) == (1, 16, 3, None)
    assert p1["next"] == "/market?q=alu&page=2#products"
    p3 = paging.pagination(48, 3, 16, "/market", {"q": "alu"}, "products")
    assert (p3["first"], p3["last"], p3["next"]) == (33, 48, None)
    assert p3["prev"] == "/market?q=alu&page=2#products"
    assert [i["n"] for i in p3["items"]] == [1, 2, 3] and p3["items"][2]["current"]
    empty = paging.pagination(0, 1, 16, "/market", {})
    assert (empty["first"], empty["last"], empty["pages"], empty["next"]) == (0, 0, 1, None)


def test_window_shows_first_last_and_neighbours():
    assert paging.window(1, 1) == [1]
    assert paging.window(1, 5) == [1, 2, None, 5]
    assert paging.window(3, 5) == [1, 2, 3, 4, 5]                   # never "1 … 3" for one hidden page
    assert paging.window(6, 12) == [1, None, 5, 6, 7, None, 12]
    assert paging.window(12, 12) == [1, None, 11, 12]


def test_page_url_keeps_filters_and_drops_page_one():
    params = {"q": "আলু", "category": "vegetable", "page": "7", "min": ""}
    assert paging.page_url("/market", params, 1) == "/market?category=vegetable&q=%E0%A6%86%E0%A6%B2%E0%A7%81"
    assert paging.page_url("/market", params, 4, "products").endswith("&page=4#products")


# ---------------------------------------------------------------- market page
@pytest.fixture()
def shop(app, monkeypatch):  # noqa: F811 - pytest fixture from test_web_market
    state = {"total": 40, "pages": []}

    def search(f, known, page=1):
        state["pages"].append(page)
        state["f"] = f
        n = max(0, min(16, state["total"] - (page - 1) * 16))
        return [dict(ROW, id=1000 + (page - 1) * 16 + i) for i in range(n)], state["total"]

    monkeypatch.setattr(repo, "market_search", search)
    app.state_ = state
    return app


def test_market_shows_16_and_a_summary(shop):
    html = TestClient(shop).get("/market?q=alu&category=vegetable").text
    assert html.count('class="cb-card cb-card-link"') == 16
    assert "Showing <b>" in html and "মোট <b>" in html and 'id="products"' in html
    assert re.search(r'Showing <b><span class="lang-bn">১</span><span class="lang-en">1</span>–', html)
    start = html.index('class="cb-pager"')
    nav = html[start:html.index("</nav>", start)]
    assert 'aria-disabled="true"' in nav.split("cb-pg-nums")[0]                 # Previous is off on page 1
    assert 'href="/market?category=vegetable&amp;q=alu&amp;page=2#products" rel="next"' in nav
    assert nav.count('aria-current="page"') == 1


def test_last_page_and_middle_page(shop):
    c = TestClient(shop)
    last = c.get("/market?q=alu&page=3").text
    assert last.count('class="cb-card cb-card-link"') == 8                       # 40 = 16 + 16 + 8
    start = last.index('class="cb-pager"')
    nav = last[start:last.index("</nav>", start)]
    assert 'rel="prev"' in nav and 'rel="next"' not in nav
    assert nav.split("cb-pg-mini")[1].count('aria-disabled="true"') == 1        # Next is off on the last page
    mid = c.get("/market?page=2").text
    assert 'rel="prev"' in mid and 'rel="next"' in mid and 'href="/market#products" rel="prev"' in mid
    assert shop.state_["pages"] == [3, 2]


def test_too_high_or_broken_page_numbers(shop):
    c = TestClient(shop)
    r = c.get("/market?q=alu&page=9", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/market?q=alu&page=3#products"
    assert c.get("/market?page=abc").status_code == 200 and shop.state_["pages"][-1] == 1
    shop.state_["total"] = 5
    html = c.get("/market").text
    assert html.count('class="cb-card cb-card-link"') == 5 and 'class="cb-pager"' not in html   # one page: no pager


def test_filters_start_again_at_page_one(shop):
    html = TestClient(shop).get("/market?q=alu&page=2").text
    form = html[html.index('class="cb-mfilter"'):html.index("</form>", html.index('class="cb-mfilter"'))]
    assert 'name="page"' not in form                                                 # a new search = page 1
    tabs = html[html.index('class="cb-tabs-big"'):html.index("</nav>", html.index('class="cb-tabs-big"'))]
    assert "page=" not in tabs


def test_empty_results(shop):
    shop.state_["total"] = 0
    c = TestClient(shop)
    filtered = c.get("/market?q=zzz").text
    assert "কোনো পণ্য পাওয়া যায়নি।" in filtered and 'href="/market">' in filtered and "সব ফিল্টার মুছুন" in filtered
    assert 'class="cb-pager"' not in filtered and "Showing <b>" not in filtered
    assert "সব ফিল্টার মুছুন" not in c.get("/market").text                          # nothing to clear


def test_market_says_guests_can_buy(shop):
    html = TestClient(shop).get("/market").text
    assert "কিনতে ক্রেতা হিসেবে লগইন করুন" not in html and "দেখতে বা কিনতে অ্যাকাউন্ট লাগে না" in html


# ---------------------------------------------------------------- home page
@pytest.fixture()
def home(app, monkeypatch):  # noqa: F811
    calls = {}
    rows = [dict(ROW, id=i) for i in range(1, 13)]                                    # more than the preview
    monkeypatch.setattr(repo, "public_listings", lambda limit=8: calls.setdefault("public", limit) and rows)
    monkeypatch.setattr(repo, "market_listings", lambda q, crop, t, limit=24: calls.setdefault("search", (q, t, limit))
                        and rows)
    monkeypatch.setattr(repo, "public_counts", lambda: {"farmers": 1, "listings": 12, "districts": 1})
    app.calls = calls
    return app


def test_home_shows_two_rows_at_most(home):
    html = TestClient(home).get("/").text
    sec = html[html.index('id="market"'):]
    assert home.calls["public"] == 8 and sec.count('class="cb-card cb-card-link"') == 8
    assert 'class="cb-grid cb-grid-2rows"' in sec
    css = (WEB / "static" / "cb-ui.css").read_text(encoding="utf-8")
    assert "@media (max-width: 699px) { .cb-grid-2rows > :nth-child(n+5) { display: none; } }" in css      # 2 × 2
    assert ".cb-grid-2rows > :nth-child(n+7) { display: none; }" in css                                     # 2 × 3


def test_home_market_button_is_under_the_products_and_keeps_the_search(home):
    c = TestClient(home)
    html = c.get("/").text
    cta = html[html.index('class="cb-hero2-cta"'):html.index('id="ai-ask"')]
    assert 'href="/market"' not in cta                                             # no market button in the hero
    header = html[:html.index('class="cb-hero2')]
    assert 'href="/market"' in header                                              # the Market menu link stays
    sec = html[html.index('id="market"'):]
    assert sec.index('class="cb-market-more"') > sec.index('class="cb-grid cb-grid-2rows"')
    searched = c.get("/?q=alu&type=expected").text
    assert home.calls["search"] == ("alu", "expected", 8)
    assert 'href="/market?avail=preorder&amp;q=alu"' in searched
    assert 'href="/market"' in c.get("/?crop=potato").text.split('class="cb-market-more"')[1]   # no guessed filter


# ---------------------------------------------------------------- database (opt-in)
@pytest.mark.skipif(not DB, reason="set CB_DB_TESTS=1 to run database tests")
def test_db_pages_have_no_gaps_or_repeats():
    import secrets
    from chashibondhu.web.db import execute, fetch_one
    from chashibondhu.web.deps import crop_ids
    from chashibondhu.web.passwords import hash_password
    word = "Zq" + secrets.token_hex(3)
    fid = fetch_one("INSERT INTO users (role, full_name, phone, password_hash) VALUES ('farmer', 'Test pager', %s, %s) "
                    "RETURNING id", ("+88019" + f"{secrets.randbelow(10**8):08d}", hash_password("Shapla#2026x")))["id"]
    try:
        execute("INSERT INTO listings (farmer_id, title, unit, price_per_unit, quantity, category, created_at) "
                "SELECT %s, %s || ' ' || g, 'kg', 30, 10, CASE WHEN mod(g, 2) = 0 THEN 'vegetable' ELSE 'fruit' END, "
                "now() FROM generate_series(1, 40) g", (fid, word))            # same time: only l.id keeps the order
        for sort in ("best", "new"):
            f = {"q": word, "sort": sort}
            ids = []
            for page in (1, 2, 3):
                rows, total = repo.market_search(f, crop_ids(), page)
                assert total == 40 and len(rows) == (16 if page < 3 else 8)
                ids += [r["id"] for r in rows]
            assert len(ids) == len(set(ids)) == 40, sort
            assert repo.market_search(f, crop_ids(), 4)[0] == []
        rows, total = repo.market_search({"q": word, "category": "vegetable", "sort": "best"}, crop_ids(), 2)
        assert total == 20 and len(rows) == 4 and all(r["category"] == "vegetable" for r in rows)
    finally:
        execute("DELETE FROM listings WHERE farmer_id = %s", (fid,))
        execute("DELETE FROM users WHERE id = %s", (fid,))
