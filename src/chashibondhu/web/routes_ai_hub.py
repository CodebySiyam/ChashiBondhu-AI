"""AI Assistance hub + Fosholi (AI-1). Mounted from routes_ai.py.

  GET  /assistant              two cards: Fosholi, Dr. Krishi
  GET  /assistant/fosholi      Fosholi chat (history of the current Fosholi conversation)
  POST /app/fosholi/ask        JSON {"question"} -> NDJSON stream of checked sentences (X-CSRF-Token header)
  POST /app/fosholi/new        start a new Fosholi conversation
Access: farmers + admins only (same rule as the old assistant, checked on the server).
The old page is still at /assistant/classic (photo help lives there until Dr. Krishi, AI-2).
"""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, StreamingResponse

from chashibondhu.web import repo, repo_ai2
from chashibondhu.web.deps import check_csrf, render, require_any_role

log = logging.getLogger("chashibondhu.web.ai")
router = APIRouter(include_in_schema=False)
AI_ROLES = ("farmer", "admin")
SESSION_KEY = {"fosholi": "ai_conv_fosholi", "drkrishi": "ai_conv_drkrishi"}


def _routes_ai():
    from chashibondhu.web import routes_ai
    return routes_ai


def conversation(request: Request, user: dict, assistant: str, create: bool) -> int | None:
    """The user's current conversation of THIS assistant (kept in the session, checked in the database)."""
    key = SESSION_KEY[assistant]
    conv = request.session.get(key)
    try:
        if conv and repo_ai2.owns(int(conv), int(user["id"]), assistant):
            return int(conv)
        if not create:
            return None
        conv = repo_ai2.new_conversation(int(user["id"]), assistant)
    except Exception:  # noqa: BLE001 - chat still works without history
        log.exception("conversation unavailable")
        return None
    request.session[key] = conv
    return conv


@router.get("/assistant")
def hub(request: Request, q: str = "", photo: str = ""):
    require_any_role(request, AI_ROLES)
    if photo == "1":
        return RedirectResponse("/assistant/classic?photo=1", status_code=303)
    if q.strip():
        from urllib.parse import quote
        return RedirectResponse(f"/assistant/fosholi?q={quote(q[:500])}", status_code=303)
    return render(request, "ai/hub.html", {"active": "ai"})


@router.get("/assistant/fosholi")
def fosholi_page(request: Request, q: str = ""):
    user = require_any_role(request, AI_ROLES)
    conv = conversation(request, user, "fosholi", create=False)
    history = []
    if conv:
        try:
            history = repo_ai2.messages(conv, int(user["id"]), "fosholi")
        except Exception:  # noqa: BLE001
            log.exception("history unavailable")
    _warm_up()
    return render(request, "ai/fosholi.html", {"active": "ai", "history": history, "start_q": q[:500]})


_warming = {"started": False}


def _warm_up() -> None:
    """Load the handbook index + embedding model in the background when the chat page opens,
    so the farmer's first question does not also wait for loading (it is loaded only once per server)."""
    if _warming["started"]:
        return
    _warming["started"] = True
    import threading

    def run():
        try:
            _routes_ai().load_assistant()
        except Exception:  # noqa: BLE001 - the question itself will report the problem
            log.exception("warm-up failed")
            _warming["started"] = False
    threading.Thread(target=run, daemon=True).start()


@router.post("/app/fosholi/new")
def fosholi_new(request: Request):
    check_csrf(request, request.headers.get("x-csrf-token"))
    ra = _routes_ai()
    if (denied := ra._ai_denied(request)) is not None:
        return denied
    request.session.pop(SESSION_KEY["fosholi"], None)
    return {"ok": True}


@router.post("/app/fosholi/ask")
async def fosholi_ask(request: Request):
    check_csrf(request, request.headers.get("x-csrf-token"))
    ra = _routes_ai()
    if (denied := ra._ai_denied(request)) is not None:
        return denied
    try:
        body = await request.json()
    except ValueError:
        return ra._err(422, "bad_json")
    q = " ".join(str((body or {}).get("question", "")).split())
    if not 2 <= len(q) <= 500:
        return ra._err(422, "question_length")
    if not ra._rate_ok(request):
        return ra._err(429, "too_many")
    try:
        assistant = ra.load_assistant()
    except Exception:  # noqa: BLE001 - index or key missing
        log.exception("assistant not available")
        return ra._err(503, "ai_down")
    from chashibondhu.web.deps import current_user
    user = current_user(request)
    conv = conversation(request, user, "fosholi", create=True)

    def events():
        from chashibondhu.assistant.fosholi import ask_stream
        try:
            for ev in ask_stream(assistant, q):
                if ev["t"] == "done":
                    ev["message_id"] = _save(conv, q, ev)
                yield json.dumps(ev, ensure_ascii=False, default=str) + "\n"
        except Exception:  # noqa: BLE001 - never leave the browser waiting
            log.exception("fosholi stream failed")
            yield json.dumps({"t": "error", "code": "ai_error"}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _save(conv: int | None, q: str, done: dict) -> int | None:
    if conv is None:
        return None
    try:
        repo.add_ai_message(conv, "user", q)
        return repo.add_ai_message(conv, "assistant", done.get("answer") or "", status=done.get("status"),
                                   sources=done.get("sources"), model=done.get("model"))
    except Exception:  # noqa: BLE001
        log.exception("could not save Fosholi message")
        return None
