# -*- coding: utf-8 -*-
"""
ChashiBondhu: add the ready-made farming articles to the portal automatically.

It signs in as admin and fills your own admin form (/admin-content), exactly like a person would,
so every rule of the portal still applies (validation, audit log, publish flow). Nothing is written to the database directly.

  pip install requests
  python seed_news.py --base http://127.0.0.1:8000 --phone 01XXXXXXXXX
  python seed_news.py --base https://YOUR-SITE.onrender.com --phone 01XXXXXXXXX

Options:
  --draft      save the articles as drafts only (you publish them yourself after reading)
  --dry-run    show what would be added, change nothing
  --password   admin password (if left out you are asked; or set CB_ADMIN_PASSWORD)

Safe to run twice: articles whose title already exists are skipped.
"""
import argparse, datetime as dt, getpass, html, json, os, re, sys, time

try:
    import requests
except ImportError:
    sys.exit("Please run:  pip install requests")

HERE = os.path.dirname(os.path.abspath(__file__))


def csrf_of(page):
    m = re.search(r'name="csrf"\s+value="([^"]*)"', page) or re.search(r'value="([^"]*)"\s+name="csrf"', page)
    return m.group(1) if m else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--phone", required=True)
    ap.add_argument("--password", default=os.environ.get("CB_ADMIN_PASSWORD"))
    ap.add_argument("--file", default=os.path.join(HERE, "news_content.json"))
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    items = json.load(open(a.file, encoding="utf-8"))
    pw = a.password or getpass.getpass("Admin password: ")

    s = requests.Session()
    s.headers["User-Agent"] = "ChashiBondhu-seed/1.0"
    T = 40

    # 1) sign in (same form as the admin login page)
    r = s.get(base + "/admin", timeout=T)
    tok = csrf_of(r.text)
    r = s.post(base + "/login", data={"csrf": tok, "next": "", "as_role": "admin", "phone": a.phone, "password": pw}, timeout=T)
    r = s.get(base + "/admin-content", timeout=T)
    if r.status_code != 200 or 'name="as_role"' in r.text or "/admin-content/new" not in r.text:
        sys.exit("Sign-in failed. Check the phone number and password, and that this account may manage articles & news.")
    print("Signed in.")

    # 2) existing titles (so running twice never duplicates)
    existing = set()
    for page in range(1, 40):
        rr = s.get(base + "/admin-content", params={"page": page}, timeout=T)
        found = re.findall(r'<a href="/admin-content/(\d+)">(.*?)</a>', rr.text, flags=re.S)
        titles = {html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for _, t in found}
        if not titles or titles <= existing:
            break
        existing |= titles
    print(f"{len(existing)} articles already on the portal.")

    # 3) which <option> means "Article"
    form = s.get(base + "/admin-content/new", timeout=T).text
    kind = None
    for val, en, label in re.findall(r'<option value="([^"]*)"[^>]*data-en="([^"]*)"[^>]*>(.*?)</option>', form, flags=re.S):
        if val and (en.strip().lower() == "article" or val == "article"):
            kind = val
    if not kind:
        sys.exit("Could not find the 'Article' type in the admin form.")

    today = dt.date.today()
    added = skipped = failed = 0
    for it in items:
        title = it["title"].strip()
        if title in existing:
            print("  skip (already there):", title); skipped += 1; continue
        when = today - dt.timedelta(days=int(it.get("days_ago", 0)))
        if a.dry_run:
            print("  would add:", when, title); continue
        tok = csrf_of(s.get(base + "/admin-content/new", timeout=T).text)
        data = {"csrf": tok, "action": "save", "kind": kind, "title": title, "summary": it.get("summary", ""), "body": it["body"],
                "media_url": it.get("media_url", ""), "source_name": it.get("source_name", ""), "source_url": it.get("source_url", "")}
        r = s.post(base + "/admin-content/new", data=data, allow_redirects=False, timeout=T)
        m = re.search(r"/admin-content/(\d+)", r.headers.get("Location", "")) or re.search(r'action="/admin-content/(\d+)"', r.text)
        cid = m.group(1) if m else None
        if not cid:   # fall back: look the new title up in the list
            lst = s.get(base + "/admin-content", timeout=T).text
            for c, t in re.findall(r'<a href="/admin-content/(\d+)">(.*?)</a>', lst, flags=re.S):
                if html.unescape(re.sub(r"<[^>]+>", "", t)).strip() == title:
                    cid = c; break
        if not cid:
            err = re.findall(r'<div class="cb-errors".*?</div>', r.text, flags=re.S)
            print("  FAILED to save:", title, "|", html.unescape(re.sub(r"<[^>]+>", " ", err[0])).strip() if err else r.status_code)
            failed += 1; continue
        if not a.draft:
            page = s.get(f"{base}/admin-content/{cid}", timeout=T).text
            rr = s.post(f"{base}/admin-content/{cid}", data={"csrf": csrf_of(page) or tok, "action": "published", "published_at": when.isoformat()},
                        allow_redirects=True, timeout=T)
            ok = s.get(f"{base}/articles/{cid}", timeout=T).status_code == 200
            if not ok:   # some setups refuse back-dated days: publish with today's date
                s.post(f"{base}/admin-content/{cid}", data={"csrf": csrf_of(page) or tok, "action": "published", "published_at": ""}, timeout=T)
                ok = s.get(f"{base}/articles/{cid}", timeout=T).status_code == 200
            print(("  published #%s: " if ok else "  saved but NOT published #%s: ") % cid, title)
            if not ok: failed += 1; continue
        else:
            print("  saved draft #%s: %s" % (cid, title))
        added += 1
        time.sleep(0.3)
    print(f"\nDone. added={added} skipped={skipped} failed={failed}")


if __name__ == "__main__":
    main()
