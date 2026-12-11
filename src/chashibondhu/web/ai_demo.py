"""Guest AI demo on the home page (UI-3): a visitor without an account may ask Fosholi 3 text questions.

  POST /app/demo/start   JSON  -> {"left": n}   turns the demo on for this browser (X-CSRF-Token header)
  POST /app/demo/ask     JSON {"question"} -> one whole answer (not streamed, so the counter can be saved)

Rules (all checked on the server):
  - guests only; farmers and admins use the full assistant, customers have no farm assistant
  - 3 SUCCESSFUL answers per browser. An empty, failed or "please tell me more" answer is not counted.
  - the counter is kept in the signed session cookie AND in the database per demo id
    (so an old copied cookie does not give new questions)
  - per-IP and site-wide daily caps (rolling 24 hours, auth_rate_events via repo_auth); answers only.
    A higher per-IP cap on ALL tries stops someone from burning the AI quota with failing questions.
  - text only: no photo diagnosis, no history saved, no question text in the logs, no keys in the page.
  - if the database cannot be checked, the demo says "not available" (it never runs without the limits).
Env (optional): CB_DEMO_IP_DAILY (default 10), CB_DEMO_GLOBAL_DAILY (default 150).
"""
from __future__ import annotations

import logging
import os
import secrets
import threading

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from chashibondhu.web import repo_auth
from chashibondhu.web.deps import check_csrf, current_user
from chashibondhu.web.identity import rate_key

log = logging.getLogger("chashibondhu.web.demo")
router = APIRouter(include_in_schema=False)

DEMO_QUESTIONS = 3
WINDOW_MINUTES = 24 * 60                     # auth_rate_events keeps one day
SESSION_N, SESSION_ID, SESSION_ON = "ai_demo_n", "ai_demo_id", "ai_demo_on"
ANSWERED = {"verified", "verified_and_advice", "advice_only"}   # Fosholi statuses that are a real answer

# Texts shown on the home page (both languages; the page shows one). Kept here so tests check the exact words.
NOTICE = {
    "default": ("সম্পূর্ণ কৃষি সহায়তা পেতে কৃষক হিসেবে লগইন করুন (বিনামূল্যে)।",
                "Log in as a farmer for full farming help (free)."),
    "on": ("আপনি অতিথি হিসেবে ৩টি প্রশ্ন করে AI সহায়তা পরীক্ষা করতে পারবেন।",
           "As a guest, you can try AI help with 3 questions."),
    "left2": ("আপনার ৩টির মধ্যে ২টি প্রশ্ন বাকি আছে।", "You have 2 of 3 questions left."),
    "left1": ("আপনার ৩টির মধ্যে ১টি প্রশ্ন বাকি আছে।", "You have 1 of 3 questions left."),
    "done": ("আপনার ফ্রি AI ডেমো শেষ হয়েছে। সম্পূর্ণ কৃষি সহায়তা পেতে কৃষক হিসেবে লগইন করুন।",
             "Your free AI demo has ended. Log in as a farmer for full farming help."),
    "after": ("আপনার AI ডেমো শেষ হয়েছে। আরও সহায়তার জন্য কৃষক হিসেবে লগইন করুন।",
              "Your AI demo has ended. Log in as a farmer for more help."),
    "limit": ("আজকের অতিথি ডেমোর সীমা শেষ। সম্পূর্ণ কৃষি সহায়তা পেতে কৃষক হিসেবে লগইন করুন।",
              "Today's guest demo limit is reached. Log in as a farmer for full farming help."),
}
MESSAGE = {
    "wait": ("উত্তর তৈরি হচ্ছে… একটু সময় লাগতে পারে।", "Preparing the answer… this can take a little time."),
    "error": ("এখন উত্তর আনা যায়নি। এই প্রশ্নটি গোনা হয়নি — একটু পরে আবার চেষ্টা করুন।",
              "Could not get an answer right now. This question was not counted. Please try again soon."),
    "unclear": ("এই প্রশ্নটি গোনা হয়নি। ফসলের নাম আর সমস্যাটা লিখে আবার জিজ্ঞেস করুন।",
                "This question was not counted. Write the crop name and the problem, then ask again."),
    "short": ("প্রশ্নটি আরেকটু লিখুন (কমপক্ষে ২টি অক্ষর)।", "Please write a little more (at least 2 letters)."),
    "busy": ("আগের প্রশ্নের উত্তর আসছে, একটু অপেক্ষা করুন।", "The previous answer is still coming. Please wait."),
    "disclaimer": ("এটি AI-এর তৈরি সাধারণ উত্তর, যাচাই করা রোগ নির্ণয় নয়। ওষুধ বা সার ব্যবহারের আগে "
                   "স্থানীয় কৃষি অফিসে জিজ্ঞেস করুন।",
                   "This is a general AI answer, not a verified diagnosis. Ask your local agriculture office "
                   "before using any pesticide or fertilizer."),
}
EXAMPLES = ("ধানের পাতায় হলুদ দাগ কেন হচ্ছে?", "টমেটো গাছের পাতা কুঁকড়ে যাচ্ছে, কী করব?",
            "আলু চাষের জন্য কোন সার ব্যবহার করব?")

_running: set[str] = set()                   # demo ids with a question in progress (one at a time per browser)
_running_lock = threading.Lock()


def _env_int(name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(os.environ.get(name, default))))
    except ValueError:
        return default


def ip_daily() -> int:
    return _env_int("CB_DEMO_IP_DAILY", 10, 3, 1000)


def global_daily() -> int:
    return _env_int("CB_DEMO_GLOBAL_DAILY", 150, 3, 100000)


def used(request: Request) -> int:
    try:
        n = int(request.session.get(SESSION_N, 0))
    except (TypeError, ValueError):
        n = DEMO_QUESTIONS                   # a broken value never gives extra questions
    return max(0, min(DEMO_QUESTIONS, n))


def page_state(request: Request) -> dict:
    """For home.html (no database call, so the home page stays fast).
    state: default (never started) | on (started, none answered) | left2 | left1 | after (all used)."""
    n = used(request)
    left = DEMO_QUESTIONS - n
    if left <= 0:
        state = "after"
    elif n > 0:
        state = f"left{left}"
    else:
        state = "on" if request.session.get(SESSION_ON) else "default"
    return {"state": state, "left": left, "notice": NOTICE, "message": MESSAGE, "examples": EXAMPLES,
            "max": DEMO_QUESTIONS}


def _err(status: int, code: str, left: int | None = None) -> JSONResponse:
    body = {"detail": code}
    if left is not None:
        body["left"] = left
    return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"     # real client IP: uvicorn --proxy-headers


def _demo_id(request: Request) -> str:
    sid = request.session.get(SESSION_ID)
    if not isinstance(sid, str) or not 16 <= len(sid) <= 64:
        sid = secrets.token_urlsafe(18)
        request.session[SESSION_ID] = sid
    return sid


def _guest_only(request: Request) -> JSONResponse | None:
    return _err(403, "guests_only") if current_user(request) else None


@router.post("/app/demo/start")
def demo_start(request: Request):
    check_csrf(request, request.headers.get("x-csrf-token"))
    if (denied := _guest_only(request)) is not None:
        return denied
    _demo_id(request)
    request.session[SESSION_ON] = True
    left = DEMO_QUESTIONS - used(request)
    if left > 0:
        from chashibondhu.web.routes_ai_hub import _warm_up
        _warm_up()                           # load the handbook index now, so the first answer is faster
    return JSONResponse({"left": left}, headers={"Cache-Control": "no-store"})


def _source_list(sources) -> list[dict]:
    out = []
    for s in sources or []:
        if isinstance(s, dict) and (s.get("printed_page") or s.get("pdf_page")):
            out.append({"n": s.get("n"), "source": str(s.get("source") or "")[:120],
                        "page": s.get("printed_page") or s.get("pdf_page")})
    return out[:6]


def _lines(result: dict) -> list[dict]:
    out = []
    for ln in result.get("lines") or []:
        if isinstance(ln, dict) and str(ln.get("text") or "").strip():
            blk = ln.get("blk") if ln.get("blk") in ("p", "ul", "ol", "h") else "p"
            out.append({"blk": blk, "new": bool(ln.get("new", True)), "text": str(ln["text"])})
    return out


@router.post("/app/demo/ask")
async def demo_ask(request: Request):
    check_csrf(request, request.headers.get("x-csrf-token"))
    if (denied := _guest_only(request)) is not None:
        return denied
    try:
        body = await request.json()
    except ValueError:
        return _err(422, "bad_json")
    q = " ".join(str((body or {}).get("question", "") if isinstance(body, dict) else "").split())
    if not 2 <= len(q) <= 500:
        return _err(422, "question_length", DEMO_QUESTIONS - used(request))
    n = used(request)
    if n >= DEMO_QUESTIONS:
        return _err(429, "demo_used", 0)
    sid = _demo_id(request)
    request.session[SESSION_ON] = True
    with _running_lock:
        if sid in _running:
            return _err(409, "busy", DEMO_QUESTIONS - n)
        _running.add(sid)
    try:
        return await _answer(request, q, n, sid)
    finally:
        with _running_lock:
            _running.discard(sid)


async def _answer(request: Request, q: str, n: int, sid: str):
    ip = _ip(request)
    k_sid, k_ip, k_all = rate_key("demo_sid", sid), rate_key("demo_ok_ip", ip), rate_key("demo_ok_all", "all")
    try:
        counts = await run_in_threadpool(repo_auth.rate_counts, [k_sid, k_ip, k_all], WINDOW_MINUTES)
        n = max(n, min(DEMO_QUESTIONS, counts[k_sid]))      # an old copied cookie cannot reset the counter
        if n >= DEMO_QUESTIONS:
            request.session[SESSION_N] = DEMO_QUESTIONS
            return _err(429, "demo_used", 0)
        if counts[k_ip] >= ip_daily() or counts[k_all] >= global_daily():
            return _err(429, "demo_limit", DEMO_QUESTIONS - n)
        if not await run_in_threadpool(repo_auth.rate_hit, rate_key("demo_try_ip", ip), 3 * ip_daily(),
                                       WINDOW_MINUTES):
            return _err(429, "demo_limit", DEMO_QUESTIONS - n)
    except Exception:  # noqa: BLE001 - never run the demo without its limits
        log.exception("demo limits could not be checked")
        return _err(503, "demo_unavailable", DEMO_QUESTIONS - n)

    from chashibondhu.web import routes_ai
    try:
        assistant = routes_ai.load_assistant()
    except Exception:  # noqa: BLE001 - index or key missing
        log.exception("demo: assistant not available")
        return _err(503, "ai_down", DEMO_QUESTIONS - n)
    from chashibondhu.assistant.llm.gemini import LLMError
    try:
        result = await run_in_threadpool(assistant.ask, q)       # same call as /app/ai/ask; no person data
    except LLMError:
        log.exception("demo: LLM error")
        return _err(502, "ai_error", DEMO_QUESTIONS - n)
    except ValueError:
        return _err(422, "question_length", DEMO_QUESTIONS - n)
    except Exception:  # noqa: BLE001
        log.exception("demo: assistant failed")
        return _err(503, "ai_down", DEMO_QUESTIONS - n)

    status = str(result.get("status") or "")
    if status == "rate_limited":
        return _err(429, "ai_busy", DEMO_QUESTIONS - n)
    if status == "error":
        return _err(502, "ai_error", DEMO_QUESTIONS - n)
    answer = str(result.get("answer") or "").strip()
    counted = status in ANSWERED and bool(answer)
    if counted:
        n += 1
        request.session[SESSION_N] = n
        try:
            await run_in_threadpool(repo_auth.rate_add, k_sid, k_ip, k_all)
        except Exception:  # noqa: BLE001 - the answer was given; the session counter still holds
            log.exception("demo: could not log the answer for the daily caps")
    log.info("demo answer status=%s counted=%s", status, counted)          # never the question text
    from chashibondhu.assistant.service import LABELS
    safety = next((L["safety"] for L in LABELS.values() if L["safety"] in answer), "")
    left = DEMO_QUESTIONS - n
    return JSONResponse({"counted": counted, "left": left, "lines": _lines(result), "answer": answer[:4000],
                         "sources": _source_list(result.get("sources")), "safety": safety},
                        headers={"Cache-Control": "no-store"})
