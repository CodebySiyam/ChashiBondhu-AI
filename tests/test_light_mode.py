"""Light mode (RAG_DENSE=0): search works with words only and never loads torch."""
import sys

import numpy as np

from chashibondhu.assistant.retrieval.index import (E5_MODEL, RagIndex, WordOnlyEmbedder,
                                                    uses_dense)

CHUNKS = [
    {"text": "আলুর নাবি ধসা রোগ দমনে আক্রান্ত গাছ তুলে ফেলুন", "pages": [1]},
    {"text": "ভুট্টার জাত বারি হাইব্রিড ভুট্টা", "pages": [2]},
    {"text": "টমেটো চাষে সেচ দিতে হয়", "pages": [3]},
]


class FakeE5:
    name = E5_MODEL

    def encode(self, texts):
        rng = np.random.default_rng(0)
        v = rng.normal(size=(len(texts), 8)).astype(np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def _saved(tmp_path):
    RagIndex.build(CHUNKS, FakeE5()).save(tmp_path)
    return tmp_path


def test_word_only_loads_same_index_and_searches(tmp_path):
    idx = RagIndex.load(_saved(tmp_path), WordOnlyEmbedder())
    assert not uses_dense(idx.embedder)
    hits = idx.search("আলুর নাবি ধসা")
    assert hits and hits[0].chunk["pages"] == [1]
    assert all(h.dense_rank is None for h in hits)


def test_smart_search_word_only(tmp_path):
    from chashibondhu.assistant.retrieval.smart import SmartSearch
    idx = RagIndex.load(_saved(tmp_path), WordOnlyEmbedder())
    hits = SmartSearch(idx).search("আলুর নাবি ধসা রোগ")
    assert hits and hits[0].chunk["pages"] == [1]


def test_pick_search_mode_name_changes_cache_key(tmp_path):
    from chashibondhu.assistant.service import _pick_search
    idx = RagIndex.load(_saved(tmp_path), WordOnlyEmbedder())
    assert _pick_search(idx, True)[1] == "smart-words"


def test_light_mode_never_imports_sentence_transformers(tmp_path, monkeypatch):
    from chashibondhu.assistant import service
    monkeypatch.setenv("RAG_DENSE", "0")
    monkeypatch.setenv("RAG_INDEX_DIR", str(_saved(tmp_path)))
    monkeypatch.setattr("chashibondhu.assistant.llm.openai_compat.llm_from_env",
                        lambda root: object())
    sys.modules.pop("sentence_transformers", None)
    a = service.Assistant.from_env(tmp_path)
    assert a._search_mode == "smart-words"
    assert "sentence_transformers" not in sys.modules


def test_word_only_encode_is_blocked():
    try:
        WordOnlyEmbedder().encode(["x"])
    except RuntimeError:
        return
    raise AssertionError("encode should raise in light mode")
