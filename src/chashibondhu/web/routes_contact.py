"""Contact page (a separate page, not part of the home page).

  GET  /contact   phone / e-mail / place, short answers, and a message form
  POST /contact   sends the message to the team by e-mail when mail is set up in .env (same CB_MAIL_PROVIDER / CB_SMTP_*
                  settings as the password reset e-mails). If mail is not set up the visitor gets a ready-made e-mail
                  in their own mail app instead, so a message is never lost silently.

Optional .env:  CB_CONTACT_TO=hello@chashibondhu.com   (where messages go; this is the default)
"""
from __future__ import annotations

import logging
import smtplib
import ssl
import urllib.parse
from email.message import EmailMessage
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, Request

from chashibondhu.web import notify, repo_auth
from chashibondhu.web.deps import check_csrf, current_user, render
from chashibondhu.web.identity import normalize_email, rate_key, setting
from chashibondhu.web.phone import normalize_phone

router = APIRouter(include_in_schema=False)
log = logging.getLogger("chashibondhu.contact")
DEFAULT_TO = "hello@chashibondhu.com"


def contact_to() -> str:
    return setting("CB_CONTACT_TO").strip() or DEFAULT_TO


# ---------------------------------------------------------------- page
@router.get("/contact")
def contact_page(request: Request):
    me = current_user(request)
    return render(request, "contact.html", {"active": "contact", "form": {"name": (me or {}).get("name", "")},
                                            "to": contact_to()})


def _send_mail(name: str, reach: str, message: str) -> None:
    """Runs after the answer is sent. Never raises; never logs the message, name or contact detail."""
    msg = EmailMessage()
    msg["Subject"] = "ChashiBondhu contact form"
    msg["From"] = setting("CB_MAIL_FROM")
    msg["To"] = contact_to()
    if normalize_email(reach):
        msg["Reply-To"] = normalize_email(reach)
    msg.set_content(f"Name: {name}\nContact: {reach}\n\n{message}\n")
    provider = setting("CB_MAIL_PROVIDER").lower()
    try:
        if provider == "console":
            print(f"[DEV MAIL] contact form from={name} reach={reach}\n{message}", flush=True)
            return
        if provider != "smtp":
            return
        port = int(setting("CB_SMTP_PORT", "587") or 587)
        ctx = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL(setting("CB_SMTP_HOST"), port, context=ctx, timeout=20)
        else:
            server = smtplib.SMTP(setting("CB_SMTP_HOST"), port, timeout=20)
            server.starttls(context=ctx)
        with server:
            if setting("CB_SMTP_USER"):
                server.login(setting("CB_SMTP_USER"), setting("CB_SMTP_PASSWORD"))
            server.send_message(msg)
    except Exception as e:  # noqa: BLE001
        log.warning("contact mail failed: %s", type(e).__name__)


@router.post("/contact")
def contact_submit(request: Request, background: BackgroundTasks,
                   name: Annotated[str, Form()] = "", reach: Annotated[str, Form()] = "",
                   message: Annotated[str, Form()] = "", website: Annotated[str, Form()] = "",
                   csrf: Annotated[str, Form()] = ""):
    check_csrf(request, csrf)
    ctx = {"active": "contact", "to": contact_to(), "form": {"name": name, "reach": reach, "message": message}}
    if website.strip():                                       # hidden "website" box: only robots fill it
        return render(request, "contact.html", {**ctx, "sent": True, "form": {}})
    name, message, reach = " ".join(name.split()), message.strip(), " ".join(reach.split())
    errors = []
    if not 2 <= len(name) <= 100:
        errors.append(("আপনার নাম লিখুন।", "Please write your name."))
    if not (normalize_phone(reach) or normalize_email(reach)):
        errors.append(("উত্তর দেওয়ার জন্য সঠিক মোবাইল নম্বর বা ইমেইল দিন।",
                       "Enter a valid mobile number or email so we can reply."))
    if not 5 <= len(message) <= 1500:
        errors.append(("বার্তা লিখুন (৫ থেকে ১৫০০ অক্ষর)।", "Write your message (5 to 1500 characters)."))
    if errors:
        return render(request, "contact.html", {**ctx, "errors": errors}, status_code=400)
    ip = request.client.host if request.client else "unknown"
    if not repo_auth.rate_hit(rate_key("contact_ip", ip), 5, 60):
        return render(request, "contact.html", {**ctx, "errors": [(
            "অনেকবার পাঠানো হয়েছে। এক ঘণ্টা পরে আবার চেষ্টা করুন, অথবা সরাসরি ফোন করুন।",
            "Too many messages. Please try again in an hour, or call us.")]}, status_code=429)
    if notify.mail_enabled():
        background.add_task(_send_mail, name, reach, message)
        return render(request, "contact.html", {**ctx, "sent": True, "form": {}})
    # mail is not set up on this server: hand the visitor a ready e-mail instead (nothing is lost)
    mailto = (f"mailto:{contact_to()}?subject={urllib.parse.quote('ChashiBondhu — ' + name)}"
              f"&body={urllib.parse.quote(message + chr(10) + chr(10) + '— ' + name + chr(10) + reach)}")
    return render(request, "contact.html", {**ctx, "mail_off": True, "mailto": mailto})
