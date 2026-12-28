"""Adaptive fast-path gating to skip cross-encoder reranking on unambiguous hits."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional, Tuple

from core.config_helpers import safe_float

_ARTICLE_RE = re.compile(r"(?<!\w)dieu\s+(\d+[a-z]?)(?!\w)")
_COMPARISON_KEYWORDS = ("so sanh", "khac nhau", "khac gi", "khac voi", "phan biet", "doi chieu")
_COMPLEX_INTENTS = ("comparison", "multi_hop")


def _normalize_vi(text: str) -> str:
    raw = (text or "").replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", raw)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").lower()


def _extract_rrf_score(item: Dict) -> float:
    raw = item.get("rrf_score")
    if raw is None:
        sig = item.get("_hybrid_signals")
        raw = sig.get("rrf_score", 0.0) if isinstance(sig, dict) else 0.0
    return float(raw or 0.0)


def extract_requested_articles(query: str) -> List[str]:
    """Extract unique article numbers referenced in a query in appearance order."""
    norm = _normalize_vi(query)
    seen: set[str] = set()
    articles: List[str] = []
    for match in _ARTICLE_RE.finditer(norm):
        art = match.group(1)
        if art not in seen:
            seen.add(art)
            articles.append(art)
    return articles


def is_complex_or_comparison_query(
    query: str,
    classification=None,
    intent_name: Optional[str] = None,
) -> bool:
    """Return True when a query requires full reranking due to complexity or comparison."""
    if classification and getattr(classification, "intent", "") in _COMPLEX_INTENTS:
        return True
    if intent_name in _COMPLEX_INTENTS:
        return True
    norm = _normalize_vi(query)
    if any(kw in norm for kw in _COMPARISON_KEYWORDS):
        return True
    return len(extract_requested_articles(query)) >= 2


def evaluate_fast_path(
    query: str,
    candidates: List[Dict],
    *,
    classification=None,
    intent_name: Optional[str] = None,
    enabled: bool = True,
) -> Tuple[bool, str]:
    """Decide whether cross-encoder reranking can be safely skipped."""
    if not enabled:
        return (False, "disabled")
    if not candidates:
        return (False, "empty_candidates")
    if is_complex_or_comparison_query(
        query, classification=classification, intent_name=intent_name
    ):
        return (False, "complex_or_comparison")

    sig0 = candidates[0].get("_hybrid_signals") if isinstance(candidates[0], dict) else None
    if not isinstance(sig0, dict):
        return (False, "no_hybrid_signals")

    sig1 = (
        candidates[1].get("_hybrid_signals")
        if len(candidates) > 1 and isinstance(candidates[1], dict)
        else None
    )
    rrf0 = float(sig0.get("rrf_score", 0.0) or 0.0)
    rrf1 = float(sig1.get("rrf_score", 0.0) or 0.0) if isinstance(sig1, dict) else 0.0
    fa0 = float(sig0.get("faiss_score", 0.0) or 0.0)
    fa1 = float(sig1.get("faiss_score", 0.0) or 0.0) if isinstance(sig1, dict) else 0.0

    faiss_min = safe_float("ADAPTIVE_FAST_PATH_FAISS_MIN", 0.80)
    margin_min = safe_float("ADAPTIVE_FAST_PATH_MARGIN_MIN", 0.08)
    rrf_ratio = safe_float("ADAPTIVE_FAST_PATH_RRF_RATIO", 1.25)
    exact_faiss_min = safe_float("ADAPTIVE_FAST_PATH_EXACT_ARTICLE_FAISS_MIN", 0.68)

    # Trigger A: single explicitly requested article matches top candidate cleanly.
    req_arts = extract_requested_articles(query)
    meta0 = candidates[0].get("meta")
    top_art = (
        str(meta0.get("article_number") or "").strip().lower()
        if isinstance(meta0, dict)
        else ""
    )
    if (
        len(req_arts) == 1
        and top_art == req_arts[0]
        and (
            sig0.get("bm25_rank") == 1
            or (sig0.get("faiss_rank") == 1 and fa0 >= exact_faiss_min)
            or sig1 is None
            or (rrf1 > 0 and rrf0 / rrf1 >= 1.15)
        )
    ):
        return (True, "exact_article_hit")

    # Trigger B: FAISS and BM25 agree on #1 with strong cosine and clear separation.
    if (
        sig0.get("faiss_rank") == 1
        and sig0.get("bm25_rank") == 1
        and fa0 >= faiss_min
        and (
            sig1 is None
            or (fa0 - fa1) >= margin_min
            or (rrf1 > 0 and rrf0 / rrf1 >= rrf_ratio)
        )
    ):
        return (True, "dominant_dual_agreement")

    return (False, "rerank_required")


def apply_fast_path_scores(
    candidates: List[Dict],
    top_k: int,
    reason: str,
) -> List[Dict]:
    """Shallow-copy top_k candidates and assign calibrated fast-path rerank scores."""
    selected = [dict(c) for c in candidates[: max(0, top_k)]]
    if not selected:
        return []

    top_rrf = max(_extract_rrf_score(c) for c in selected)
    if top_rrf <= 0:
        top_rrf = 1.0

    sig0 = selected[0].get("_hybrid_signals")
    top_fa = float(sig0.get("faiss_score", 0.0) or 0.0) if isinstance(sig0, dict) else 0.0
    anchor = max(0.85, min(0.95, top_fa)) if top_fa > 0 else 0.88

    for item in selected:
        item_rrf = _extract_rrf_score(item)
        item["rerank_score"] = round(max(0.20, min(0.95, anchor * (item_rrf / top_rrf))), 4)
        item["fast_path"] = True
        item["fast_path_reason"] = reason
    return selected


__all__ = [
    "apply_fast_path_scores",
    "evaluate_fast_path",
    "extract_requested_articles",
    "is_complex_or_comparison_query",
]
