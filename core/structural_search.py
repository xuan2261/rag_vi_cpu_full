"""Structure-aware retrieval signals for legal documents (no model needed).

Two signals that dense and BM25 ranking miss on Điều-structured text:

- **Title ranking**: sibling articles ("Bác sĩ", "Bác sĩ chính", "Bác sĩ cao cấp")
  have near-identical bodies and differ only in the title, so the title is ranked
  as its own field. Works for any document; no role or rank list is hard-coded.
- **Article reference**: "Điều 45 quy định gì?" names its answer, so that article
  is placed first instead of hoping "45" ranks well.
- **Definition**: "X là gì?" is answered by the line that starts with "X là ...",
  not by the articles that merely repeat X the most.
"""

from __future__ import annotations

import math
import re
import threading
from collections import Counter
from typing import Any, Dict, List, Tuple

from core.text_pkg.basics import _normalize_vi_for_match, tokenize_vi

__all__ = ["definition_ids", "pinned_ids", "article_reference_ids", "title_scores"]

_MISS_WEIGHT = 0.3  # how much unmatched title terms count against a title
_MASS_HALF = 5.0  # idf mass at which a title match counts for half
_REF_RE = re.compile(r"(?<!\w)dieu\s+(\d+[a-z]?)(?!\w)")
_CLAUSE_RE = re.compile(r"(?<!\w)khoan\s+(\d+)(?!\w)")
_CACHE_MAX = 8
_cache: Dict[Tuple[int, int], Tuple[Any, "_TitleIndex"]] = {}
_cache_lock = threading.Lock()


def _terms(text: str) -> set[str]:
    """Folded unigrams plus bigrams; bigrams stand in for word segmentation."""
    toks = [_normalize_vi_for_match(t) for t in tokenize_vi(text)]
    return set(toks) | {f"{a}_{b}" for a, b in zip(toks, toks[1:])}


class _TitleIndex:
    def __init__(self, chunks: List[Dict]) -> None:
        self.by_article: Dict[Tuple[str, str], List[int]] = {}
        titles: Dict[Tuple[str, str], set[str]] = {}
        for cid, chunk in enumerate(chunks):
            meta = chunk.get("meta") or {}
            number = str(meta.get("article_number") or "").strip().lower()
            if not number:
                continue
            key = (str(meta.get("source") or ""), number)
            self.by_article.setdefault(key, []).append(cid)
            titles.setdefault(key, _terms(str(meta.get("article_title") or "")))
        self.titles = {key: terms for key, terms in titles.items() if terms}
        df = Counter(term for terms in self.titles.values() for term in terms)
        n = max(1, len(self.titles))
        self.idf = {t: math.log(1.0 + n / c) for t, c in df.items()}

    def score(self, query_terms: set[str]) -> Dict[Tuple[str, str], float]:
        """Title fit in (0, 1): covered idf mass, discounted for unmatched terms."""
        out: Dict[Tuple[str, str], float] = {}
        for key, terms in self.titles.items():
            hit = sum(self.idf[t] for t in terms if t in query_terms)
            if hit <= 0:
                continue
            miss = sum(self.idf[t] for t in terms if t not in query_terms)
            out[key] = (hit / (hit + _MISS_WEIGHT * miss)) * (hit / (hit + _MASS_HALF))
        return out


def _title_index(chunks: List[Dict]) -> _TitleIndex:
    key = (id(chunks), len(chunks))
    with _cache_lock:
        cached = _cache.get(key)
        if cached is not None and cached[0] is chunks:
            return cached[1]
    built = _TitleIndex(chunks)
    with _cache_lock:
        while len(_cache) >= _CACHE_MAX:
            _cache.pop(next(iter(_cache)))
        _cache[key] = (chunks, built)
    return built


def title_scores(query: str, chunks: List[Dict], limit: int = 10) -> Dict[int, float]:
    """Return ``{chunk_id: fit}`` for the articles whose title best fits the query."""
    index = _title_index(chunks)
    best = sorted(index.score(_terms(query)).items(), key=lambda kv: -kv[1])[:limit]
    return {cid: value for key, value in best for cid in index.by_article[key]}


def article_reference_ids(query: str, chunks: List[Dict]) -> List[int]:
    """Chunk ids of articles named in the query; the named khoản comes first."""
    norm = _normalize_vi_for_match(query)
    numbers = list(dict.fromkeys(_REF_RE.findall(norm)))
    if not numbers:
        return []
    clauses = _CLAUSE_RE.findall(norm)
    index = _title_index(chunks)
    out: List[int] = []
    for number in numbers:
        ids = [cid for key, cids in index.by_article.items() if key[1] == number for cid in cids]
        if clauses:
            pattern = re.compile(rf"(?m)^\s*{re.escape(clauses[0])}[.)]\s")
            ids.sort(key=lambda cid: 0 if pattern.search(chunks[cid].get("text", "")) else 1)
        out.extend(ids)
    return out


_DEF_RES = (
    re.compile(r"^(?:the nao la|khai niem|dinh nghia)\s+(.+)$"),
    re.compile(r"^(.+?)\s+(?:nghia la gi|la gi|la ai|duoc hieu la gi|duoc hieu the nao)$"),
)


def definition_ids(query: str, chunks: List[Dict]) -> List[int]:
    """Chunk ids with a line that defines the term asked about."""
    norm = " ".join(re.sub(r"[^\w\s]", " ", _normalize_vi_for_match(query)).split())
    term = next((m.group(1) for rx in _DEF_RES if (m := rx.match(norm))), "")
    if not 2 <= len(term.split()) <= 10:
        return []
    line = re.compile(rf"(?m)^\s*(?:\d+[.)]\s*)?{re.escape(term)}\s+la\b")
    return [
        cid for cid, chunk in enumerate(chunks)
        if line.search(_normalize_vi_for_match(chunk.get("text", "")))
    ]


def pinned_ids(query: str, chunks: List[Dict]) -> List[int]:
    """Chunks that answer the query by construction and should be ranked first."""
    return article_reference_ids(query, chunks) or definition_ids(query, chunks)
