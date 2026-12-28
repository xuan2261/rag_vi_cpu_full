"""Pickle-free BM25S index wrapper with dual Vietnamese tokenization.

Uses ``bm25s`` (method="lucene"). Exact accented matches retain full weight,
unaccented queries (including ``d`` for ``đ``) still match, and syllable bigrams
add word-level matching ("học viên" vs "học" + "viên"). Serialization relies
strictly on NumPy/JSON files (zero pickle usage) and supports mmap loading.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from core.text_processing import tokenize_vi, tokenize_vi_bigram, tokenize_vi_dual

_META_FILENAME = "meta.json"
_TOKENIZER_TAG = "vi_bigram_v2"
# The query must be tokenized exactly like the stored index, so older indexes
# keep working with their own tokenizer until they are rebuilt.
_TOKENIZERS = {"vi_dual_v1": tokenize_vi_dual, "vi_bigram_v2": tokenize_vi_bigram}


def is_bm25s_available() -> bool:
    """Return True if the ``bm25s`` package can be imported."""
    try:
        import bm25s  # noqa: F401
        return True
    except Exception:
        return False


def bm25s_dir_for(bm25_pkl_path: Path) -> Path:
    """Return the companion ``.bm25s`` directory path for a legacy ``.pkl`` path."""
    return Path(bm25_pkl_path).with_suffix(".bm25s")


class BM25SIndex:
    """Wrapper around ``bm25s.BM25(method='lucene')`` with a versioned tokenizer."""

    def __init__(self, retriever: Any, num_docs: int, tokenizer: str = _TOKENIZER_TAG) -> None:
        if tokenizer not in _TOKENIZERS:
            raise ValueError(f"Unknown BM25 tokenizer {tokenizer!r}; rebuild the index")
        self._retriever = retriever
        self.num_docs = int(num_docs)
        self.tokenizer = tokenizer

    @classmethod
    def build(cls, texts: List[str]) -> "BM25SIndex":
        """Build a BM25S index from raw document texts."""
        import bm25s

        tokenized = [_TOKENIZERS[_TOKENIZER_TAG](text) for text in texts]
        num_docs = len(tokenized)
        if num_docs == 0 or not any(tokenized):
            return cls(retriever=None, num_docs=num_docs)

        retriever = bm25s.BM25(method="lucene")
        retriever.index(tokenized, show_progress=False)
        return cls(retriever=retriever, num_docs=num_docs)

    def save(self, dir_path: str | Path) -> None:
        """Persist index arrays and metadata without creating any pickle files."""
        target = Path(dir_path)
        target.mkdir(parents=True, exist_ok=True)
        meta: Dict[str, Any] = {
            "num_docs": self.num_docs,
            "tokenizer": self.tokenizer,
        }
        if self._retriever is None:
            meta["empty"] = True
        else:
            self._retriever.save(
                str(target),
                allow_pickle=False,
                show_progress=False,
            )
        (target / _META_FILENAME).write_text(
            json.dumps(meta, ensure_ascii=False),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, dir_path: str | Path, mmap: bool = True) -> "BM25SIndex":
        """Load a saved BM25S index (with optional mmap) and zero pickle usage."""
        import bm25s

        target = Path(dir_path)
        meta_path = target / _META_FILENAME
        meta: Optional[Dict[str, Any]] = None
        tokenizer = "vi_dual_v1"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            tokenizer = str(meta.get("tokenizer") or tokenizer)
            num_docs = int(meta.get("num_docs", 0))
            if num_docs <= 0 or meta.get("empty", False):
                return cls(retriever=None, num_docs=max(0, num_docs), tokenizer=tokenizer)

        retriever = bm25s.BM25.load(
            str(target),
            mmap=mmap,
            load_corpus=False,
            allow_pickle=False,
            show_progress=False,
        )
        if meta is not None and "num_docs" in meta:
            num_docs = int(meta["num_docs"])
        else:
            num_docs = int(retriever.scores["num_docs"])
        return cls(retriever=retriever, num_docs=num_docs, tokenizer=tokenizer)

    def search(self, query: str, top_k: int) -> Dict[int, float]:
        """Return ``{doc_id: score}`` for positive-scoring top matches."""
        if self._retriever is None or self.num_docs <= 0 or top_k <= 0:
            return {}
        tokens = _TOKENIZERS[self.tokenizer](query)
        if not tokens:
            return {}

        k = min(int(top_k), self.num_docs)
        results, scores = self._retriever.retrieve(
            [tokens],
            k=k,
            show_progress=False,
        )
        return {
            int(doc_id): float(score)
            for doc_id, score in zip(results[0], scores[0])
            if float(score) > 0
        }


def search_bm25(bm25_obj: Any, query: str, effective_pool: int) -> Dict[int, float]:
    """Search either a ``BM25SIndex`` or a legacy ``BM25Okapi``-compatible object."""
    if bm25_obj is None or effective_pool <= 0:
        return {}

    if isinstance(bm25_obj, BM25SIndex) or (
        hasattr(bm25_obj, "search") and not hasattr(bm25_obj, "get_scores")
    ):
        return bm25_obj.search(query, effective_pool)

    token_q = tokenize_vi(query)
    if not token_q:
        return {}

    scores = bm25_obj.get_scores(token_q)
    if len(scores) == 0:
        return {}

    if len(scores) <= effective_pool:
        top_indices = np.arange(len(scores))
    else:
        top_indices = np.argpartition(scores, -effective_pool)[-effective_pool:]

    return {
        int(i): float(scores[i])
        for i in top_indices
        if scores[i] > 0
    }


__all__ = ["BM25SIndex", "bm25s_dir_for", "is_bm25s_available", "search_bm25"]
