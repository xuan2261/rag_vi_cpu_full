"""Phase 12 (M7) — RRF dedup key must include chunk_index so sub-chunks of one
long article are not collapsed by a shared per-article `order`.

Decision (validate 2026-05-30): fix now + backward-compatible default.
Dedup key becomes (source, order, meta.get("chunk_index", 0)) so:
  - sub-chunks of the same article (same order, different chunk_index) both survive;
  - the SAME physical chunk surfaced by both retrieval lists still merges once;
  - legacy chunks lacking chunk_index default to 0 (no forced re-index).
"""
from __future__ import annotations

from core.rrf_fusion import fuse_with_rrf


def _doc(source, order, chunk_index=None, text="t"):
    meta = {"source": source, "order": order}
    if chunk_index is not None:
        meta["chunk_index"] = chunk_index
    return {"text": text, "meta": meta}


def test_subchunks_of_same_article_both_survive_fusion():
    # Two sub-chunks of one long article: same source+order, different chunk_index.
    a = _doc("doc.txt", 5, chunk_index=0, text="first half")
    b = _doc("doc.txt", 5, chunk_index=1, text="second half")
    fused = fuse_with_rrf([[a, b]], top_n=10)
    texts = {d["text"] for d in fused}
    assert texts == {"first half", "second half"}, (
        f"a sub-chunk was dropped during fusion: {texts}"
    )
    assert len(fused) == 2


def test_same_chunk_in_both_lists_merges_once():
    # Identical physical chunk surfaced by semantic AND bm25 lists must collapse
    # to one entry with an accumulated RRF score (cross-list-merge guard).
    semantic = [_doc("doc.txt", 5, chunk_index=0, text="same chunk")]
    bm25 = [_doc("doc.txt", 5, chunk_index=0, text="same chunk")]
    fused = fuse_with_rrf([semantic, bm25], top_n=10)
    assert len(fused) == 1, f"identical chunk duplicated instead of merging: {fused}"
    # Accumulated: appears at rank 1 in both lists → 2 * 1/(k+1).
    assert fused[0]["rrf_score"] > 1.0 / (60 + 1)


def test_legacy_chunk_without_index_defaults_zero():
    # Old indexes have no chunk_index. A legacy chunk and a chunk_index=0 chunk
    # with the same source+order must be treated as the SAME key (default 0).
    legacy = _doc("doc.txt", 5, chunk_index=None, text="legacy")
    explicit_zero = _doc("doc.txt", 5, chunk_index=0, text="legacy")
    fused = fuse_with_rrf([[legacy], [explicit_zero]], top_n=10)
    assert len(fused) == 1, "legacy (no chunk_index) did not default to 0"


def test_chunking_emits_chunk_index_on_split_article():
    # An oversized article must emit sub-chunks each carrying a distinct
    # chunk_index in meta (0-based), so the dedup key can separate them.
    from core.chunking import legal_chunk_article_based

    header = "Điều 1. Quy định chung"
    # Build a body large enough to exceed the split threshold (max_chars*3).
    body = "\n".join(f"{i}. " + ("noi dung dieu khoan rat dai " * 12) for i in range(1, 30))
    text = header + "\n" + body
    chunks = legal_chunk_article_based(text, path="big.txt", max_chars=300)
    article_chunks = [c for c in chunks if c["meta"].get("chunk_type") == "article"]
    assert len(article_chunks) >= 2, "article was not split into sub-chunks"
    indices = [c["meta"].get("chunk_index") for c in article_chunks]
    assert indices == list(range(len(article_chunks))), (
        f"chunk_index not 0-based contiguous: {indices}"
    )
