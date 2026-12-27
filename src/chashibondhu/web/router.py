"""Which engine answers a Dr. Krishi question: the handbook (Fosholi) or Dr. Krishi's own tools.
Plain word rules, no AI call, so the choice can be tested."""
from __future__ import annotations

import re
import unicodedata


def _rx(pattern: str) -> re.Pattern:
    return re.compile(unicodedata.normalize("NFC", pattern), re.I)


# fertilizer, dose, pesticide: ALWAYS the handbook, even when weather is mentioned too
_DOSE = _rx(r"(?<![\u0980-\u09ff])সার(?![\u0980-\u09ff])|সারের|সার দ|ইউরিয়া|টিএসপি|ওষুধ|ঔষধ|কীটনাশক|ছত্রাকনাশক|বালাইনাশক|মাত্রা|ডোজ|"
            r"fertili[sz]er|pesticide|fungicide|insecticide|\b(?:dose|dosage|medicine|urea|tsp|mop|sar|matra)\b|"
            r"oshudh|osudh|ousudh|kitnashok")
# growing a crop: the handbook, unless it is really a weather, climate or local-outbreak question
_GROW = _rx(r"চাষ|লাগাব|লাগাতে|লাগানো|বপন|রোপণ|রোপন|বীজ|জাত|রোগ|পোকা|সেচ|ফলন|সংগ্রহ|পরিচর্যা|"
            r"cultivat|\b(?:plant|planting|sow|sowing|seed|seeds|variety|varieties|disease|pest|harvest|irrigat\w*|grow)\b|"
            r"\b(?:chash|chas|lagab\w*|lagano|bopon|bij|jat|rog|poka|sech|folon)\b")


def use_handbook(question: str, intents: list[str], history: list[dict] | None = None) -> bool:
    q = unicodedata.normalize("NFC", question or "")
    if "image" in intents:
        return False
    if _DOSE.search(q):
        return True
    if intents != ["general"]:
        return False
    if _GROW.search(q):
        return True
    # a short follow-up ("আর কতটুকু?") stays with the handbook if the last answer came from it
    last = next((m for m in reversed(history or []) if m.get("role") == "assistant"), None)
    return bool(last and (last.get("payload") or {}).get("fosholi") and len(q.split()) <= 4)
