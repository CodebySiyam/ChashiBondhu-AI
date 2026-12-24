"""Monthly climate answers for Dr. Krishi. No AI call: every number comes from the two CSV files.

district_outlook.csv = the trained model's estimate for one month
district_usual.csv   = average of past years, used for months the model has no estimate for
"""
from __future__ import annotations

import csv
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Iterator

from chashibondhu.web import geo_points

REF = Path(__file__).resolve().parents[3] / "data" / "reference"


def _n(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").lower()


def _rx(p: str) -> re.Pattern:
    return re.compile(_n(p))


_NEXT = _rx(r"আগামী মাস|সামনের মাস|পরের মাস|next month|coming month|\ba+gami ma(?:s|sh)|\bsh?amner ma(?:s|sh)|\bporer ma(?:s|sh)")
_THIS = _rx(r"এই মাস|এ মাস|চলতি মাস|this month|monthly outlook|\be[iy] ma(?:s|sh)|\be ma(?:s|sh)")
_TOPIC = _rx(r"আবহাওয়া|বৃষ্টি|তাপমাত্রা|গরম|ঠান্ডা|ঠাণ্ডা|শীত|শুষ্ক|শুকনো|আর্দ্রতা|কেমন|weather|outlook|rain|temperature|"
             r"humid|\b(?:hot|cold|warm|dry|drier|wet|wetter)\b|how will|abhawa|abohawa|brishti|bristi|tapmatra|"
             r"thanda|gorom|\bshit\b|shukn|kemon")
# prices, planting and disease questions keep going to Dr. Krishi's usual tools
_OTHER = _rx(r"দাম|বাজার|চাষ|লাগা|বপন|সার|রোগ|পোকা|price|market|crop|plant|sow|disease|pest|"
             r"\b(?:dam|daam|bazar|chash|fosol|lagabo?|rog|poka)\b")
_HISTORY = _rx(r"স্বাভাবিক|সাধারণত|গড়|ইতিহাস|normal|average|usual|history")
_COMPARE = _rx(r"than usual|than normal|চেয়ে|তুলনায়|cheye")
_BANGLISH = _rx(r"\b(?:agami|aagami|samner|shamner|porer|mash|mashe|mas|mase|kemon|hobe|hbe|koto|brishti|bristi|"
                r"abhawa|abohawa|thanda|gorom|ki|ei)\b")

MONTHS_BN = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর",
             "নভেম্বর", "ডিসেম্বর"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
ALIASES = {"chittagong": "chattogram", "comilla": "cumilla", "barisal": "barishal", "bogra": "bogura",
           "jessore": "jashore", "khagrachari": "khagrachhari", "maulvibazar": "moulvibazar",
           "chapainawabganj": "chapai nawabganj", "nawabganj": "chapai nawabganj", "netrokona": "netrakona"}


def wants(question: str) -> bool:
    q = _n(question)
    if not (_NEXT.search(q) or _THIS.search(q)) or not _TOPIC.search(q) or _OTHER.search(q):
        return False
    return not (_HISTORY.search(q) and not _COMPARE.search(q))   # "what is normal" stays climate history


SPELLINGS = {"chittagong": "chattogram", "comilla": "cumilla", "barisal": "barishal", "bogra": "bogura",
             "jessore": "jashore", "nawabganj": "chapainawabganj", "chapainababganj": "chapainawabganj",
             "netrakona": "netrokona", "brahamanbaria": "brahmanbaria", "maulvibazar": "moulvibazar",
             "jhalakathi": "jhalokati", "jhalokathi": "jhalokati", "khagrachhari": "khagrachari",
             "sirajgonj": "sirajganj", "panchagar": "panchagarh"}


def _key(name: str) -> str:
    k = re.sub(r"[^a-z]", "", (name or "").lower())
    return SPELLINGS.get(k, k)


def _app_codes() -> dict[str, str]:
    """District name -> the district code this app uses."""
    return {_key(p["name_en"]): code for code, p in geo_points._points().items() if code == p["district_code"]}


def _rows(name: str) -> list[dict]:
    """CSV rows, with each district_code replaced by the app's own code (matched by district name)."""
    try:
        with open(REF / name, encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    except OSError:
        return []
    codes = _app_codes()
    for r in rows:
        r["district_code"] = codes.get(_key(r["district"]), r["district_code"])
    return rows


def district_in(question: str) -> str | None:
    """District code of a district named in the question (Bangla or English letters)."""
    q = _n(question)
    for alias, real in ALIASES.items():
        q = re.sub(rf"\b{alias}", real, q)
    found = []
    for r in _rows("district_outlook.csv"):
        point = geo_points.point(r["district_code"]) or {}
        for name in (r["district"], point.get("name_en"), point.get("name_bn")):
            name = _n(name)
            if not name:
                continue
            latin = name.isascii()
            hit = re.search(rf"\b{re.escape(name)}(?:r|er|te|e|y)?\b", q) if latin else name in q
            if hit:
                found.append((len(name), r["district_code"]))
    return max(found)[1] if found else None


def lookup(code: str, asks_next: bool, today: date) -> dict | None:
    year, month = today.year, today.month
    if asks_next:
        year, month = year + month // 12, month % 12 + 1
    usual = next((r for r in _rows("district_usual.csv")
                  if r["district_code"] == code and int(r["MO"]) == month), None)
    model = next((r for r in _rows("district_outlook.csv")
                  if r["district_code"] == code and r["FORECAST_MONTH"][:7] == f"{year}-{month:02d}"), None)
    if not usual:
        return None
    prefix = "PREDICTED_" if model else ""
    row = model or usual
    cols = {"t_mean": "T2M", "t_max": "T2M_MAX", "t_min": "T2M_MIN", "rain_mm": "RAIN_EST_MM", "rh": "RH2M"}
    out = {k: round(float(row[prefix + c]), 1) for k, c in cols.items()}
    out.update(year=year, month=month, source="model" if model else "history",
               usual_t=round(float(usual["T2M"]), 1), usual_rain=round(float(usual["RAIN_EST_MM"]), 1))
    return out


def _bn(v) -> str:
    return str(v).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def _diff(value: float, small: float, unit: str, bn: bool) -> str:
    if abs(value) < small:
        return "প্রায় স্বাভাবিক" if bn else "about usual"
    amount = f"{abs(value):.1f}{unit}"
    if bn:
        return f"{_bn(amount)} {'বেশি' if value > 0 else 'কম'}"
    return f"{amount} {'above' if value > 0 else 'below'} usual"


def sentences(d: dict, name: dict, bn: bool, asks_next: bool) -> list[str]:
    model = d["source"] == "model"
    if bn:
        when = f"{MONTHS_BN[d['month'] - 1]} {_bn(d['year'])}"
        head = (f"{name['name_bn']} জেলা, {when}-এর আনুমানিক হিসাব:" if model else
                f"{when}-এর মডেল অনুমান এখনো নেই, তাই {name['name_bn']} জেলার আগের বছরগুলোর গড় দিচ্ছি:")
        out = [head, f"গড় তাপমাত্রা {_bn(d['t_mean'])}°C (সর্বোচ্চ {_bn(d['t_max'])}°C, সর্বনিম্ন {_bn(d['t_min'])}°C)।",
               f"মোট বৃষ্টি {_bn(int(d['rain_mm'] + 0.5))} mm, আর্দ্রতা {_bn(int(d['rh'] + 0.5))}%।"]
        if model:
            out.append(f"স্বাভাবিকের তুলনায় তাপমাত্রা: {_diff(d['t_mean'] - d['usual_t'], 0.5, '°C', True)}; "
                       f"বৃষ্টি: {_diff(d['rain_mm'] - d['usual_rain'], 5, ' mm', True)}।")
            out.append("এটি মাসিক অনুমান, কোন দিন কী হবে তার পূর্বাভাস নয়।")
        return out
    when = f"{MONTHS_EN[d['month'] - 1]} {d['year']}"
    head = (f"Estimate for {name['name_en']} district, {when}:" if model else
            f"There is no model estimate for {when} yet, so here is the past average for {name['name_en']} district:")
    out = [head, f"Average temperature {d['t_mean']}°C (highest {d['t_max']}°C, lowest {d['t_min']}°C).",
           f"Total rain {int(d['rain_mm'] + 0.5)} mm, humidity {int(d['rh'] + 0.5)}%."]
    if model:
        out.append(f"Temperature: {_diff(d['t_mean'] - d['usual_t'], 0.5, '°C', False)}. "
                   f"Rain: {_diff(d['rain_mm'] - d['usual_rain'], 5, ' mm', False)}.")
        out.append("This is a monthly estimate, not a daily forecast.")
    return out


def events(question: str, area: dict | None, today: date | None = None) -> Iterator[dict]:
    q = _n(question)
    bn = bool(re.search(r"[\u0980-\u09ff]", q) or _BANGLISH.search(q))
    asks_next = bool(_NEXT.search(q))
    code = district_in(question) or (area or {}).get("district_code")
    name = geo_points.point(code) if code else None
    data = lookup(code, asks_next, today or date.today()) if name else None
    if not data:
        text = (("জেলার নাম লিখুন, অথবা উপরে জেলা বেছে নিন।" if bn else "Name a district, or choose one above.")
                if not name else
                ("এই জেলার মাসিক তথ্য এখনো যুক্ত নেই।" if bn else "Monthly data for this district is not loaded yet."))
        lines = [text]
    else:
        lines = sentences(data, name, bn, asks_next)
        yield {"t": "card", "kind": "outlook",
               "data": {**data, "area": {"bn": name["name_bn"], "en": name["name_en"]}}}
    for line in lines:
        yield {"t": "s", "part": "main", "text": line}
    yield {"t": "done", "safety": "", "model": None, "removed": 0, "answer": "\n".join(lines)}
