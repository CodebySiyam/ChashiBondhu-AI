"""ChashiBondhu assistant v1.1: verified book answer + AI advice (Phase 7b).

Goal (user decision): never leave a farmer with only "I don't know".
Every reply has up to two clearly labelled parts:
  ✅ VERIFIED  - only what the retrieved BARI book passages say, with [n] page marks.
                 The number guard removes any sentence whose number is not in them.
  💡 ADVICE    - general AI advice when the book does not fully answer: possible causes,
                 what to check, safe general steps, one follow-up question.
                 It may contain NO numbers, doses or chemical/product names: any sentence
                 with a number is removed.
Flow: (Banglish/English -> 1 call rewrites to a Bangla search query) -> hybrid search on
the PC (free) -> ONE Gemini call writes both parts -> guards -> cache.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from pathlib import Path

from chashibondhu.assistant.guard import guard_numbers, numbers_in, split_sentences
from chashibondhu.assistant.llm.gemini import LLMError, RateLimited
from chashibondhu.assistant.retrieval.index import RagIndex, normalize_text

LABELS = {
    "bn": {"advice": "পরামর্শ:",
           "safety": "ওষুধ বা সার কেনা ও দেওয়ার আগে স্থানীয় কৃষি অফিসে নিশ্চিত হোন।",
           "fallback": "প্রশ্নটা আরেকটু খুলে বলবেন? কোন ফসল, কত দিন বয়স, কী সমস্যা দেখছেন — "
                       "তাহলে ভালো পরামর্শ দিতে পারবো। জরুরি হলে স্থানীয় কৃষি অফিসে যোগাযোগ করুন।"},
    "en": {"advice": "Advice:",
           "safety": "Before buying or using any medicine or fertilizer, confirm with your "
                     "local agriculture office.",
           "fallback": "Could you tell me a bit more: which crop, how old, and what problem "
                       "you see? If urgent, please contact your local agriculture office."},
}
RATE_LIMIT_BN = "এখন অনেক প্রশ্ন এসেছে। এক মিনিট পরে আবার চেষ্টা করুন।"
GUARD_NOTE = "Some sentences were removed because their numbers were not in the source."
ADVICE_NOTE = "Advice sentences with numbers were removed (numbers must come from a source)."
SOURCE_LABEL = "BARI Krishi Projukti Hatboi, 10th ed."

SYSTEM_PROMPT = """You are the farming assistant of ChashiBondhu, helping farmers in Bangladesh.
The farmer comes to you BECAUSE they do not know the problem. Always try to help.
Write your reply in exactly two sections:

VERIFIED:
Only what the numbered sources say that answers the question. If the sources describe
problems (diseases, pests, nutrient lack) of the same crop whose signs match the farmer's
description, name them and say how to recognise each one. End every sentence with its
source number, like [1]. Never add anything that is not written in the sources.
If the sources do not answer the question, write only: NONE

ADVICE:
Practical general advice, used when VERIFIED is NONE or incomplete:
the most likely possible causes for THIS crop and how the farmer can tell them apart by
looking (which leaves, colour, spots, whole field or patches), what to check in the field,
and safe general steps (for example drainage, removing sick plants, keeping the field clean).
Strict rules for ADVICE: no numbers, no doses, no amounts, no dates, no pesticide,
chemical, fertilizer product or variety names.
Follow-up question: ask at most ONE, only if the answer really depends on it.
Never ask for anything the farmer already said (for example the crop name).
Never ask the farmer to name the disease or the cause - that is your job. Ask only about
things the farmer can see or knows, for example: are the old lower leaves or the new top
leaves yellow, are there spots, is the whole field affected or only some plants, how many
days old is the crop, was there heavy rain or too much irrigation.
If nothing useful can be added, write only: NONE

Language: if the question is in Bangla script or Banglish (Bangla written with English
letters), write both sections in simple Bangla script. If it is in English, use simple
English. Keep each section to at most 5 short sentences, in words a farmer understands."""

REWRITE_PROMPT = """Rewrite the farmer's question as a short Bangla search query in Bangla
script (crop name + problem or topic). Output only the query, nothing else."""

_SECTION_RE = re.compile(r"^\s*[#*]*\s*(VERIFIED|ADVICE)\s*\**\s*:?\s*\**\s*", re.I | re.M)


def parse_sections(raw: str) -> tuple[str, str]:
    """-> (verified, advice). Text without section markers is treated as ADVICE (safe side)."""
    parts = _SECTION_RE.split(raw)
    if len(parts) < 3:
        return "", raw.strip()
    found = {"VERIFIED": "", "ADVICE": ""}
    for i in range(1, len(parts) - 1, 2):
        found[parts[i].upper()] = parts[i + 1].strip()
    clean = {k: ("" if v.strip(" .*").upper() == "NONE" else v) for k, v in found.items()}
    return clean["VERIFIED"], clean["ADVICE"]


def drop_numbered_sentences(text: str) -> tuple[str, list[str]]:
    kept, removed = [], []
    for sentence in split_sentences(text):
        (removed if numbers_in(re.sub(r"^\s*[\d০-৯]{1,2}[.)]\s+", "", sentence))
         else kept).append(sentence)
    return "\n".join(kept), removed


_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")
_MARK_RE = re.compile(r"\[\s*(\d+)\s*\]")


def has_bangla(text: str) -> bool:
    return bool(_BANGLA_RE.search(text))


class Assistant:
    def __init__(self, index: RagIndex, llm, cache_path: Path | None = None, k: int = 6,
                 rewrite_latin_queries: bool = True):
        self.index = index
        self.llm = llm
        self.k = k
        self.rewrite_latin_queries = rewrite_latin_queries
        self.cache_path = Path(cache_path) if cache_path else None
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}
        if self.cache_path and self.cache_path.exists():
            try:
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                self._cache = {}

    # ------------------------------------------------------------ factory
    @classmethod
    def from_env(cls, root: Path) -> "Assistant":
        from chashibondhu.assistant.retrieval.index import E5Embedder
        index_dir = Path(os.environ.get("RAG_INDEX_DIR",
                                        root / "data" / "processed" / "rag" / "kph10"))
        from chashibondhu.assistant.llm.openai_compat import llm_from_env
        llm = llm_from_env(root)
        index = RagIndex.load(index_dir, E5Embedder())
        return cls(index, llm, cache_path=index_dir / "answer_cache.json")

    # ------------------------------------------------------------ cache
    # The key includes the prompt, so changing the prompt never returns old answers.
    def _key(self, kind: str, text: str) -> str:
        model = getattr(self.llm, "model", "llm")
        built = self.index.meta.get("built_utc", "")
        prompt = hashlib.sha256((SYSTEM_PROMPT + REWRITE_PROMPT).encode()).hexdigest()[:8]
        raw = f"{kind}|{model}|{built}|{prompt}|{' '.join(normalize_text(text).split())}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _cache_get(self, key: str):
        with self._lock:
            return self._cache.get(key)

    def _cache_put(self, key: str, value) -> None:
        with self._lock:
            self._cache[key] = value
            if self.cache_path:
                tmp = self.cache_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
                tmp.replace(self.cache_path)

    # ------------------------------------------------------------ main
    def ask(self, question: str) -> dict:
        q = " ".join(question.split())
        if not 2 <= len(q) <= 500:
            raise ValueError("question must be 2-500 characters")
        bangla = has_bangla(q)
        key = self._key("answer", q)
        cached = self._cache_get(key)
        if cached:
            return {**cached, "cached": True, "llm_requests": 0}

        calls = 0
        search_q = q
        if not bangla and self.rewrite_latin_queries:
            rkey = self._key("rewrite", q)
            search_q = self._cache_get(rkey) or ""
            if not search_q:
                try:
                    search_q = self.llm.generate(REWRITE_PROMPT, q).strip()[:200]
                    calls += 1
                except RateLimited:
                    return self._rate_limited(q, calls + 1)
                except LLMError:
                    search_q = q        # fall back to the original text
                if search_q != q:
                    self._cache_put(rkey, search_q)

        hits = self.index.search(search_q, k=self.k)
        if hits:
            sources = "\n\n".join(
                f"[{i}] (page {h.chunk.get('printed_page') or h.chunk['pdf_page']})\n"
                f"{h.chunk['text']}" for i, h in enumerate(hits, start=1))
        else:
            sources = "(no matching passages found)"
        user = f"Sources:\n{sources}\n\nQuestion: {q}"
        try:
            raw = self.llm.generate(SYSTEM_PROMPT, user)
            calls += 1
        except RateLimited:
            return self._rate_limited(q, calls + 1)

        verified, advice = parse_sections(raw)
        removed: list[str] = []
        notes: list[str] = []
        if verified:
            verified, gone = guard_numbers(verified, "\n".join(h.chunk["text"] for h in hits))
            removed += gone
            if gone:
                notes.append(GUARD_NOTE)
        if advice:
            advice, gone = drop_numbered_sentences(advice)
            removed += gone
            if gone:
                notes.append(ADVICE_NOTE)

        cited = sorted({int(m) for m in _MARK_RE.findall(verified) if 1 <= int(m) <= len(hits)})
        verified = _MARK_RE.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= len(hits)
                                else "", verified).strip()
        if verified and not cited:          # a "verified" claim without a source is advice
            advice, verified = (verified + "\n" + advice).strip(), ""
            advice, gone = drop_numbered_sentences(advice)
            removed += gone
        refs = [self._source(n, hits[n - 1]) for n in cited]

        lang = "bn" if bangla or not _looks_english(q) else "en"
        L = LABELS[lang]
        # Farmer text: plain answer first, then "পরামর্শ:". No labels, no [n] marks.
        # The verified / advice split and the pages stay in their own fields for admins.
        blocks = []
        if verified:
            blocks.append(_MARK_RE.sub("", verified).replace(" ।", "।").strip())
        if advice:
            blocks.append(f"{L['advice']}\n{advice}\n{L['safety']}")
        if not blocks:
            blocks.append(L["fallback"])
        status = ("verified_and_advice" if verified and advice else
                  "verified" if verified else "advice_only" if advice else "need_more_info")
        return self._finish(key, q, search_q, status, "\n\n".join(blocks), refs, removed,
                            calls, verified=verified, advice=advice, notes=notes)

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _source(n: int, hit) -> dict:
        c = hit.chunk
        return {"n": n, "source": SOURCE_LABEL, "source_id": c.get("source_id", ""),
                "printed_page": c.get("printed_page"), "pdf_page": c["pdf_page"],
                "excerpt": c["text"][:200]}

    def _rate_limited(self, q: str, calls: int) -> dict:
        return {"question": q, "status": "rate_limited", "answer": RATE_LIMIT_BN,
                "verified": "", "advice": "", "sources": [], "removed_sentences": [],
                "notes": [], "search_query": "", "model": getattr(self.llm, "model", ""),
                "cached": False, "llm_requests": calls}

    def _finish(self, key, q, search_q, status, answer, refs, removed, calls,
                verified="", advice="", notes=None) -> dict:
        result = {"question": q, "status": status, "answer": answer,
                  "verified": verified, "advice": advice, "sources": refs,
                  "removed_sentences": removed, "notes": notes or [],
                  "search_query": search_q, "model": getattr(self.llm, "model", ""),
                  "cached": False, "llm_requests": calls}
        self._cache_put(key, result)
        return result


_ENGLISH_HINTS = {"the", "is", "what", "how", "my", "and", "of", "to", "in", "when", "which",
                  "why", "can", "should", "do", "does", "are", "for", "with"}


def _looks_english(text: str) -> bool:
    """Rough check to tell English from Banglish (both use Latin letters)."""
    words = re.findall(r"[a-z]+", text.lower())
    return bool(words) and sum(w in _ENGLISH_HINTS for w in words) / len(words) >= 0.2
