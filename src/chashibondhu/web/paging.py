"""Page numbers for public lists (the market): pure functions, no database, easy to test.

    p = pagination(total=48, page=2, per_page=16, base="/market", params={"q": "alu"}, anchor="products")
    p["first"], p["last"]  -> 17, 32          (1-based item range on this page; 0, 0 when empty)
    p["pages"]             -> 3
    p["items"]             -> [{"n": 1, "url": "/market?q=alu&page=1#products", "current": False}, {"n": 2, ...}, ...]
                              with {"gap": True} where page numbers are skipped (1 … 4 5 6 … 12)
    p["prev"], p["next"]   -> a URL, or None on the first / last page
"""
from __future__ import annotations

from urllib.parse import urlencode


def page_count(total: int, per_page: int) -> int:
    """At least 1, so an empty list still has 'page 1 of 1'."""
    return max(1, -(-max(0, int(total)) // per_page))


def parse_page(raw) -> int:
    """'2' -> 2. Anything else (empty, 'abc', '-3', '1e9') -> 1. Never raises."""
    try:
        n = int(str(raw or "1").strip())
    except ValueError:
        return 1
    return n if 1 <= n <= 100_000 else 1


def window(page: int, pages: int, around: int = 1) -> list[int | None]:
    """The page numbers to show: always the first and last, the current one and `around` on each side.
    None marks a gap (shown as …). A gap is never used to hide just one page."""
    keep = {1, pages, *range(page - around, page + around + 1)}
    out: list[int | None] = []
    prev = 0
    for n in sorted(k for k in keep if 1 <= k <= pages):
        if n - prev == 2:
            out.append(n - 1)              # 1 2 3, not 1 … 3
        elif n - prev > 2:
            out.append(None)
        out.append(n)
        prev = n
    return out


def page_url(base: str, params: dict, page: int, anchor: str = "") -> str:
    """The same filters, a different page. Page 1 has no `page=` (one address per page)."""
    keep = [(k, v) for k, v in sorted(params.items()) if k != "page" and v not in (None, "")]
    if page > 1:
        keep.append(("page", str(page)))
    url = base + ("?" + urlencode(keep) if keep else "")
    return url + ("#" + anchor if anchor else "")


def pagination(total: int, page: int, per_page: int, base: str, params: dict, anchor: str = "") -> dict:
    pages = page_count(total, per_page)
    page = max(1, min(page, pages))
    first = (page - 1) * per_page + 1 if total else 0
    last = min(total, page * per_page) if total else 0
    items = [{"gap": True} if n is None else {"n": n, "url": page_url(base, params, n, anchor), "current": n == page}
             for n in window(page, pages)]
    return {"page": page, "pages": pages, "total": total, "first": first, "last": last, "items": items,
            "prev": page_url(base, params, page - 1, anchor) if page > 1 else None,
            "next": page_url(base, params, page + 1, anchor) if page < pages else None}
