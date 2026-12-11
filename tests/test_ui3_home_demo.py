"""UI-3: home hero buttons, market section (green "full market" button, bigger search), guest AI demo.

Guest demo rules checked here: 3 SUCCESSFUL text answers per browser, failed / empty / unclear questions are not
counted, a per-demo-id counter in the database (an old copied cookie gives nothing new), per-IP and site-wide
daily caps, a cap on all tries, guests only, no history saved, never called a verified diagnosis, no keys in the page.

Offline: uses the in-memory fakes of test_web_farmer plus a fake rate table (no database, no network, no AI).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chashibondhu.web import ai_demo, repo_auth, routes_ai  # noqa: E402
from test_web_farmer import client, csrf_of, register  # noqa: E402,F401  (re-used fixture)

WEB = ROOT / "src" / "chashibondhu" / "web"
JS = (WEB / "static" / "ai-demo.js").read_text(encoding="utf-8")
SAFETY = "ওষুধ বা সার কেনা ও দেওয়ার আগে স্থানীয় কৃষি অফিসে নিশ্চিত হোন।"
ANSWER = {"status": "verified_and_advice", "answer": "পাতা ভালো করে দেখুন।\n" + SAFETY,
          "lines": [{"part": "advice", "blk": "p", "new": True, "text": "পাতা ভালো করে দেখুন।"}],
          "sources": [{"n": 1, "source": "BARI Krishi Projukti Hatboi, 10th ed.", "source_id": "b",
                       "printed_page": 35, "pdf_page": 60, "excerpt": "..."}], "model": "fake"}


class Brain:
    """Fake Fosholi: answers with whatever the test sets next."""

    def __init__(self):
        self.next, self.asked = dict(ANSWER), []

    def ask(self, q):
        self.asked.append(q)
        if isinstance(self.next, Exception):
            raise self.next
        return dict(self.next)


@pytest.fixture()
def demo(client, monkeypatch):  # noqa: F811 - pytest fixture from test_web_farmer
    """client + a fake auth_rate_events table + a fake assistant."""
    events: dict[str, int] = {}

    def rate_hit(key, limit, minutes):
        n = events.get(key, 0)
        events[key] = n + 1
        return n < limit

    def rate_add(*keys):
        for k in keys:
            events[k] = events.get(k, 0) + 1

    monkeypatch.setattr(repo_auth, "rate_hit", rate_hit)
    monkeypatch.setattr(repo_auth, "rate_counts", lambda keys, minutes: {k: events.get(k, 0) for k in keys})
    monkeypatch.setattr(repo_auth, "rate_add", rate_add)
    brain = Brain()
    monkeypatch.setattr(routes_ai, "load_assistant", lambda: brain)
    from chashibondhu.web import routes_ai_hub
    monkeypatch.setattr(routes_ai_hub, "_warm_up", lambda: None)   # no background loading of the real handbook
    monkeypatch.delenv("CB_DEMO_IP_DAILY", raising=False)
    monkeypatch.delenv("CB_DEMO_GLOBAL_DAILY", raising=False)
    client.brain, client.events = brain, events
    return client


def token(c) -> str:
    m = re.search(r'data-demo data-state="[a-z0-9]+" data-csrf="([^"]+)"', c.get("/").text)
    assert m, "demo csrf missing"
    return m.group(1)


def ask(c, q="ধানের পাতায় হলুদ দাগ কেন হচ্ছে?", tok=None):
    return c.post("/app/demo/ask", json={"question": q}, headers={"X-CSRF-Token": tok or token(c)})


def state(c) -> str:
    return re.search(r'data-demo data-state="([a-z0-9]+)"', c.get("/").text).group(1)


# ---------------------------------------------------------------- hero + market section
def test_guest_hero_buttons_and_the_question_box(demo):
    """UI-4b: the hero's "বাজার দেখুন" button is gone (one market button, under the products)."""
    html = demo.get("/").text
    cta = html[html.index('class="cb-hero2-cta"'):html.index('id="ai-ask"')]
    links = re.findall(r'<a class="cb-btn [^"]+" href="([^"]+)"', cta)
    assert links == ["/register?as=farmer", "#ai-ask"]
    assert '<a class="cb-btn cb-btn-main" href="/register?as=farmer">' in cta
    for text in ("কৃষক হিসেবে যোগ দিন", "AI সহায়তা"):
        assert text in cta
    assert "বাজার দেখুন" not in cta
    assert 'id="heroQ"' in html and 'action="/assistant"' in html          # the input is kept
    assert ai_demo.NOTICE["default"][0] in html
    assert "/static/ai-demo.js?v=1" in html


def test_farmer_hero_and_no_demo(demo):
    register(demo)
    html = demo.get("/").text
    cta = html[html.index('class="cb-hero2-cta"'):html.index('id="ai-ask"')]
    assert re.findall(r'href="([^"]+)"', cta) == ["/farmer", "/assistant"]
    assert "data-demo " not in html and "ai-demo.js" not in html and 'id="heroQ"' in html


def test_market_section_has_green_full_market_button(demo):
    html = demo.get("/").text
    whole = html[html.index('id="market"'):html.index("<!-- ai -->") if "<!-- ai -->" in html else None]
    sec = html[html.index('id="market"'):html.index('class="cb-cats cb-cats-center"')]
    assert "কৃষকের মাঠ থেকে" in sec and "দাম ঠিক করেন কৃষক নিজে।" in sec
    assert "→" not in sec and 'style="color' not in sec                             # the old inline link is gone
    # UI-4b: the one green button sits under the products
    assert whole.index('class="cb-market-more"') > whole.index('class="cb-cats cb-cats-center"')
    assert re.search(r'<a class="cb-btn cb-btn-main cb-market-all" href="/market">', whole)
    assert whole.count("পুরো বাজার দেখুন") == 1
    form = sec[sec.index("<form"):sec.index("</form>")]
    assert 'class="cb-filter cb-filter-xl"' in form and 'action="/#market"' in form
    assert set(re.findall(r'name="([a-z]+)"', form)) == {"q", "type"}               # same filter names as before
    assert 'data-en="Available now"' in form and "/ Available" not in form          # one language per option


def test_bigger_phone_friendly_controls():
    css = (WEB / "static" / "cb-ui.css").read_text(encoding="utf-8")
    ui3 = css[css.index("UI-3:"):]
    assert re.search(r"\.cb-filter-xl \.cb-search \{[^}]*min-height: 56px", ui3)
    assert re.search(r"\.cb-filter-xl \.cb-select \{[^}]*min-height: 56px", ui3)
    assert re.search(r"\.cb-filter-xl \.cb-btn \{[^}]*min-height: 56px", ui3)
    assert re.search(r"\.cb-cats-center \.cb-cat \{[^}]*min-height: 52px", ui3)
    for h in re.findall(r"min-height: (\d+)px", ui3):
        assert int(h) >= 52, h                                                       # buttons / fields 52px+


def test_home_filters_still_reach_the_market_search(demo, monkeypatch):
    seen = {}
    from chashibondhu.web import repo
    monkeypatch.setattr(repo, "market_listings", lambda q, crop, t, limit=24: seen.update(q=q, crop=crop, t=t) or [])
    r = demo.get("/?q=আলু&type=available&crop=potato")
    assert r.status_code == 200 and seen == {"q": "আলু", "crop": "potato", "t": "available"}
    assert 'value="available" data-en="Available now" selected' in r.text


# ---------------------------------------------------------------- demo flow
def test_three_successful_questions_then_finished(demo):
    tok = token(demo)
    assert state(demo) == "default"
    r = demo.post("/app/demo/start", headers={"X-CSRF-Token": tok})
    assert r.status_code == 200 and r.json() == {"left": 3}
    assert state(demo) == "on"
    lefts = [ask(demo, tok=tok).json()["left"] for _ in range(3)]
    assert lefts == [2, 1, 0]
    r = ask(demo, tok=tok)
    assert r.status_code == 429 and r.json() == {"detail": "demo_used", "left": 0}
    assert len(demo.brain.asked) == 3                                  # the 4th question never reached the AI
    html = demo.get("/").text
    assert 'data-state="after"' in html and ai_demo.NOTICE["after"][0] in html
    assert re.search(r'href="/login\?as=farmer&amp;next=/assistant" data-demo-login>', html)   # Login button shown


def test_counter_texts_follow_the_server(demo):
    tok = token(demo)
    ask(demo, tok=tok)
    html = demo.get("/").text
    assert 'data-state="left2"' in html
    shown = re.search(r'<span data-notice="left2">(.*?)</span>\s*\n', html).group(1)
    assert ai_demo.NOTICE["left2"][0] in shown


def test_answer_shape_has_no_verified_label_and_no_history(demo):
    r = ask(demo)
    d = r.json()
    assert r.status_code == 200 and d["counted"] is True and d["left"] == 2
    assert set(d) == {"counted", "left", "lines", "answer", "sources", "safety"}      # no "status": never "verified"
    assert d["sources"] == [{"n": 1, "source": "BARI Krishi Projukti Hatboi, 10th ed.", "page": 35}]
    assert d["safety"] == SAFETY and r.headers["cache-control"] == "no-store"
    assert demo.db.messages == {}                                      # nothing saved
    assert demo.brain.asked == ["ধানের পাতায় হলুদ দাগ কেন হচ্ছে?"]


@pytest.mark.parametrize("q", ["", " ", "a", "x" * 501])
def test_empty_or_bad_questions_do_not_count(demo, q):
    r = ask(demo, q)
    assert r.status_code == 422 and r.json()["left"] == 3 and demo.brain.asked == []


def test_unclear_answer_is_shown_but_not_counted(demo):
    demo.brain.next = {"status": "need_more_info", "answer": "প্রশ্নটা আরেকটু খুলে বলবেন?", "sources": []}
    d = ask(demo).json()
    assert d["counted"] is False and d["left"] == 3 and "খুলে বলবেন" in d["answer"]
    assert state(demo) == "on"


@pytest.mark.parametrize("brain_next,status,code", [
    ({"status": "rate_limited", "answer": "busy"}, 429, "ai_busy"),
    ({"status": "error", "answer": "x"}, 502, "ai_error"),
    ({"status": "verified", "answer": "   "}, 200, None),
])
def test_failed_answers_do_not_count(demo, brain_next, status, code):
    demo.brain.next = brain_next
    r = ask(demo)
    assert r.status_code == status and r.json()["left"] == 3
    if code:
        assert r.json()["detail"] == code
    else:
        assert r.json()["counted"] is False
    assert not any(v for k, v in demo.events.items() if k != ai_demo.rate_key("demo_try_ip", "testclient"))


def test_ai_errors_do_not_count(demo, monkeypatch):
    from chashibondhu.assistant.llm.gemini import LLMError
    demo.brain.next = LLMError("down")
    r = ask(demo)
    assert r.status_code == 502 and r.json() == {"detail": "ai_error", "left": 3}
    monkeypatch.setattr(routes_ai, "load_assistant", lambda: (_ for _ in ()).throw(RuntimeError("no index")))
    r = ask(demo)
    assert r.status_code == 503 and r.json() == {"detail": "ai_down", "left": 3}
    assert state(demo) == "on"


# ---------------------------------------------------------------- limits
def test_copied_old_cookie_does_not_reset_the_counter(demo):
    tok = token(demo)
    demo.post("/app/demo/start", headers={"X-CSRF-Token": tok})
    old = dict(demo.cookies)                                           # signed cookie with 0 answers
    for _ in range(3):
        assert ask(demo, tok=tok).status_code == 200
    demo.cookies.clear()
    for k, v in old.items():
        demo.cookies.set(k, v)
    r = ask(demo, tok=tok)
    assert r.status_code == 429 and r.json()["detail"] == "demo_used" and len(demo.brain.asked) == 3


def test_per_ip_daily_cap(demo, monkeypatch):
    monkeypatch.setenv("CB_DEMO_IP_DAILY", "3")
    for _ in range(3):
        assert ask(demo).status_code == 200
        demo.cookies.clear()                                           # a "new browser" each time
    r = ask(demo)
    assert r.status_code == 429 and r.json() == {"detail": "demo_limit", "left": 3}
    assert len(demo.brain.asked) == 3


def test_global_daily_cap(demo, monkeypatch):
    monkeypatch.setenv("CB_DEMO_IP_DAILY", "1000")
    monkeypatch.setenv("CB_DEMO_GLOBAL_DAILY", "3")
    demo.events[ai_demo.rate_key("demo_ok_all", "all")] = 3            # 3 answers already given today, site-wide
    r = ask(demo)
    assert r.status_code == 429 and r.json()["detail"] == "demo_limit" and demo.brain.asked == []


def test_cap_on_all_tries_stops_endless_failing_questions(demo, monkeypatch):
    monkeypatch.setenv("CB_DEMO_IP_DAILY", "3")                        # -> 9 tries per IP per day
    demo.brain.next = {"status": "need_more_info", "answer": "আরও বলুন", "sources": []}
    codes = [ask(demo).status_code for _ in range(10)]
    assert codes == [200] * 9 + [429] and len(demo.brain.asked) == 9


def test_database_down_means_no_demo(demo, monkeypatch):
    def down(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(repo_auth, "rate_counts", down)
    r = ask(demo)
    assert r.status_code == 503 and r.json()["detail"] == "demo_unavailable" and demo.brain.asked == []


def test_one_question_at_a_time(demo, monkeypatch):
    monkeypatch.setattr(ai_demo, "_demo_id", lambda request: "s" * 20)
    ai_demo._running.add("s" * 20)
    try:
        r = ask(demo)
        assert r.status_code == 409 and r.json()["detail"] == "busy"
    finally:
        ai_demo._running.discard("s" * 20)
    assert ask(demo).status_code == 200


def test_broken_counter_value_gives_no_extra_questions():
    class R:
        session = {ai_demo.SESSION_N: "lots"}
    assert ai_demo.used(R()) == ai_demo.DEMO_QUESTIONS


# ---------------------------------------------------------------- who may use it
def test_logged_in_users_use_the_real_assistant(demo):
    register(demo)
    tok = csrf_of(demo.get("/farmer").text)
    for url in ("/app/demo/start", "/app/demo/ask"):
        r = demo.post(url, json={"question": "ধান?"}, headers={"X-CSRF-Token": tok})
        assert r.status_code == 403 and r.json()["detail"] == "guests_only"
    assert demo.brain.asked == []


def test_csrf_is_required(demo):
    demo.get("/")
    r = demo.post("/app/demo/ask", json={"question": "ধান?"}, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 400 and demo.brain.asked == []


def test_text_only_no_photo(demo):
    r = demo.post("/app/demo/ask", files={"image": ("a.jpg", b"\xff\xd8", "image/jpeg")},
                  headers={"X-CSRF-Token": token(demo)})
    assert r.status_code == 422 and demo.brain.asked == []
    assert "photo.hidden = live()" in JS                               # camera button hidden while the demo is on


# ---------------------------------------------------------------- texts + safety
def test_notice_texts_are_exactly_the_agreed_ones():
    n = ai_demo.NOTICE
    assert n["default"][0] == "সম্পূর্ণ কৃষি সহায়তা পেতে কৃষক হিসেবে লগইন করুন (বিনামূল্যে)।"
    assert n["on"][0] == "আপনি অতিথি হিসেবে ৩টি প্রশ্ন করে AI সহায়তা পরীক্ষা করতে পারবেন।"
    assert n["left2"][0] == "আপনার ৩টির মধ্যে ২টি প্রশ্ন বাকি আছে।"
    assert n["done"][0] == "আপনার ফ্রি AI ডেমো শেষ হয়েছে। সম্পূর্ণ কৃষি সহায়তা পেতে কৃষক হিসেবে লগইন করুন।"
    assert n["after"][0] == "আপনার AI ডেমো শেষ হয়েছে। আরও সহায়তার জন্য কৃষক হিসেবে লগইন করুন।"
    assert ai_demo.EXAMPLES == ("ধানের পাতায় হলুদ দাগ কেন হচ্ছে?", "টমেটো গাছের পাতা কুঁকড়ে যাচ্ছে, কী করব?",
                                "আলু চাষের জন্য কোন সার ব্যবহার করব?")


def test_page_never_calls_the_answer_a_verified_diagnosis(demo):
    html = demo.get("/").text
    assert ai_demo.MESSAGE["disclaimer"][0] in html and "যাচাই করা রোগ নির্ণয় নয়" in html
    for ex in ai_demo.EXAMPLES:
        assert f'data-demo-q="{ex}"' in html
    assert "verified" not in JS.lower()


def test_no_keys_or_outside_calls_in_the_page(demo):
    html = demo.get("/").text
    for secret in ("GROQ", "GEMINI", "SUPABASE", "api_key", "apikey", "sk-", "Bearer"):
        assert secret not in html and secret not in JS
    assert set(re.findall(r'post\("([^"]+)"', JS)) == {"/app/demo/start", "/app/demo/ask"}
    assert "localStorage" not in JS and "innerHTML = d" not in JS     # nothing stored, answers as plain text
    assert "textContent" in JS


def test_demo_is_not_behind_the_api_key_paths():
    from chashibondhu.api.security import PROTECTED_PREFIXES
    assert not "/app/demo/ask".startswith(PROTECTED_PREFIXES)


def test_cache_versions_bumped():
    """UI-3 changed cb-ui.css: its version (and the offline cache name) went up and stay in step (later phases bump more)."""
    base = (WEB / "templates" / "base.html").read_text(encoding="utf-8")
    sw = (WEB / "static" / "sw.js").read_text(encoding="utf-8")
    v = int(re.search(r"/static/cb-ui\.css\?v=(\d+)", base).group(1))
    assert v >= 4 and f"/static/cb-ui.css?v={v}" in sw
    assert int(re.search(r'const SHELL = "cb-shell-v(\d+)";', sw).group(1)) >= 4
