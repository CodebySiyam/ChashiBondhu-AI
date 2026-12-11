"""Bangladesh mobile numbers: accept the ways people write them, store ONE format (E.164: +8801XXXXXXXXX).

Accepted (after removing spaces, dashes, dots and brackets; Bangla digits ০-৯ become 0-9):
  01712345678   +8801712345678   8801712345678   008801712345678   1712345678 (the leading 0 forgotten)
  ০১৭১২৩৪৫৬৭৮   +৮৮০১৭১২৩৪৫৬৭৮   +880 1712-345678   (017) 1234-5678
Operator codes 013-019 only (the valid Bangladesh mobile ranges). Everything else -> None.

A number that passes this check is only WELL-FORMED. It is NOT verified: nobody has proved they own it.
Verification needs an SMS code (OTP) later; keep that as a separate flag, never infer it from this function.
"""
from __future__ import annotations

import re

_BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_CLEAN = re.compile(r"[\s\-().‌‍]")          # spaces, dashes, brackets, dots, zero-width joiners
_PATTERN = re.compile(r"^(?:\+88|0088|88)?(01[3-9]\d{8})$")
_NO_ZERO = re.compile(r"^(?:\+880|00880|880)?(1[3-9]\d{8})$")   # 1712345678 or +880 1712345678 (0 left out)

# one friendly message for every form that asks for a mobile number
PHONE_REQUIRED = ("মোবাইল নম্বর দিতে হবে।", "Mobile number is required.")
PHONE_INVALID = ("সঠিক মোবাইল নম্বর দিন — ১১ সংখ্যা, যেমন ০১৭১২৩৪৫৬৭৮ বা +৮৮০১৭১২৩৪৫৬৭৮।",
                 "Enter a valid mobile number — 11 digits, e.g. 01712345678 or +8801712345678.")


def normalize_phone(raw: str | None) -> str | None:
    """-> '+8801XXXXXXXXX' (E.164), or None if it is not a valid Bangladesh mobile number."""
    s = _CLEAN.sub("", (raw or "").translate(_BN))
    if len(s) > 20:
        return None
    m = _PATTERN.match(s)
    if m:
        return "+88" + m.group(1)
    m = _NO_ZERO.match(s)
    return "+880" + m.group(1) if m else None


def phone_problem(raw: str | None) -> tuple[str, str] | None:
    """(bn, en) error for a form, or None when the number is fine. Checked on the server, not only in the page."""
    if not (raw or "").strip():
        return PHONE_REQUIRED
    return None if normalize_phone(raw) else PHONE_INVALID


def local_format(e164: str | None) -> str:
    """'+8801712345678' -> '01712345678' (how people read and dial it in Bangladesh)."""
    return "0" + e164[4:] if e164 and e164.startswith("+880") and len(e164) == 14 else (e164 or "")
