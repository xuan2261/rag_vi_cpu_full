"""deduplicate_by_article_topic must preserve distinct sub-chunks of one split
article (same article number, different chunk_index) while still collapsing true
duplicates that share the same chunk_index."""
from __future__ import annotations

from core.context_pkg.dedup import deduplicate_by_article_topic


def _item(article, chunk_index=None, text="t", rerank_score=0.5):
    meta = {"source": "doc.txt", "article": article}
    if chunk_index is not None:
        meta["chunk_index"] = chunk_index
    return {"text": text, "meta": meta, "rerank_score": rerank_score}


def test_same_article_different_chunk_index_both_survive():
    a = _item("Điều 26", chunk_index=0, text="first half", rerank_score=0.9)
    b = _item("Điều 26", chunk_index=1, text="second half", rerank_score=0.4)
    kept = deduplicate_by_article_topic([a, b])
    texts = {i["text"] for i in kept}
    assert texts == {"first half", "second half"}, texts
    assert len(kept) == 2


def test_true_duplicate_same_chunk_index_collapses():
    a = _item("Điều 26", chunk_index=0, text="winner", rerank_score=0.9)
    b = _item("Điều 26", chunk_index=0, text="loser", rerank_score=0.1)
    kept = deduplicate_by_article_topic([a, b])
    assert len(kept) == 1
    assert kept[0]["text"] == "winner"


def test_legacy_chunk_without_index_defaults_zero():
    # Legacy items lack chunk_index; both default to 0 → treated as duplicates.
    a = _item("Điều 26", chunk_index=None, text="legacy-a", rerank_score=0.9)
    b = _item("Điều 26", chunk_index=None, text="legacy-b", rerank_score=0.2)
    kept = deduplicate_by_article_topic([a, b])
    assert len(kept) == 1
    assert kept[0]["text"] == "legacy-a"
