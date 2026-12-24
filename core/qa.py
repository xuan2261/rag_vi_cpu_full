"""Canonical QA matching functions"""

import csv
import threading
from pathlib import Path
from typing import Optional

import numpy as np

from .text_processing import normalize_text


# Module-level cache of the canonical-question encoding matrix, keyed on
# (csv path, mtime). Re-encoding the whole corpus on every request is wasted
# CPU on an offline tool; the corpus changes rarely. Invalidates when the CSV
# is rewritten (mtime changes).
_canon_cache_lock = threading.Lock()
_canon_cache: dict = {}  # key: (str(path), mtime) -> (questions, answers, emb_matrix)


def _reset_canonical_cache() -> None:
    """Test/admin hook — drop the memoized canonical encodings."""
    with _canon_cache_lock:
        _canon_cache.clear()


def _load_canonical_encodings(canon_qa_path: Path, emb_model):
    """Return (questions, answers, emb_matrix), memoized by path+mtime."""
    mtime = canon_qa_path.stat().st_mtime
    key = (str(canon_qa_path), mtime)
    with _canon_cache_lock:
        cached = _canon_cache.get(key)
        if cached is not None:
            return cached

    qs, ans = [], []
    with open(canon_qa_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            qs.append(normalize_text(r["question"]))
            ans.append(r["answer"])

    if not qs:
        result = ([], [], None)
    else:
        emb_c = emb_model.encode(qs, normalize_embeddings=True)
        result = (qs, ans, np.asarray(emb_c))

    with _canon_cache_lock:
        # Drop other entries for this path (stale mtimes) to bound the cache.
        for k in [k for k in _canon_cache if k[0] == str(canon_qa_path)]:
            del _canon_cache[k]
        _canon_cache[key] = result
    return result


def try_canonical_answer(
    q_text: str,
    emb_model,
    canon_qa_path: Path,
    threshold: float = 0.85,
    query_embedding: Optional[np.ndarray] = None,
) -> Optional[str]:
    """Try to find a matching canonical answer for the question"""
    if not canon_qa_path.exists():
        return None

    qs, ans, emb_c = _load_canonical_encodings(canon_qa_path, emb_model)
    if not qs or emb_c is None:
        return None

    if query_embedding is not None:
        emb_q = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
    else:
        emb_q = emb_model.encode([q_text], normalize_embeddings=True)
    sims = (np.asarray(emb_q) @ emb_c.T)[0]
    j = int(np.argmax(sims))

    if sims[j] >= threshold:
        return ans[j] + " [Q&A chuẩn]"

    return None
