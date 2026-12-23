"""Cross-KB tiebreak helpers — Phase 4 of kb-auto-routing plan.

Three pure helpers driven by KBRouter.resolve_tiebreak: parallel search across
the top-2 KBs, RRF merge that survives same-source-same-order collisions
across KBs, and a reranker tiebreak that falls back to the original score.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, List, Optional, Sequence


def _candidate_to_kb_name(candidate: Any) -> Optional[str]:
    if isinstance(candidate, str):
        return candidate
    name = getattr(candidate, "kb_name", None)
    if name:
        return name
    return getattr(candidate, "name", None)

logger = logging.getLogger(__name__)


def parallel_kb_search(
    query: str,
    kb_names: Sequence[str],
    search_fn: Callable[[str, str, int], List[Dict[str, Any]]],
    top_k: int = 5,
) -> Dict[str, List[Dict[str, Any]]]:
    """Search each KB in its own thread; failures isolate to an empty list."""
    results: Dict[str, List[Dict[str, Any]]] = {kb: [] for kb in kb_names}
    if not kb_names:
        return results

    def _run(kb_name: str) -> List[Dict[str, Any]]:
        try:
            return list(search_fn(query, kb_name, top_k) or [])
        except Exception as exc:
            logger.warning("parallel_kb_search failed for %s: %s", kb_name, exc)
            return []

    with ThreadPoolExecutor(max_workers=max(1, len(kb_names))) as ex:
        future_to_kb = {ex.submit(_run, kb): kb for kb in kb_names}
        for future in as_completed(future_to_kb):
            results[future_to_kb[future]] = future.result()
    return results


def _tag_kb(doc: Dict[str, Any], kb_name: str) -> Dict[str, Any]:
    new_doc = dict(doc)
    new_meta = dict(doc.get("meta") or {})
    new_meta["_source_kb"] = kb_name
    new_doc["meta"] = new_meta
    new_doc["_source_kb"] = kb_name
    return new_doc


def rrf_merge_by_kb(
    result_sets: Dict[str, List[Dict[str, Any]]],
    top_n: int = 10,
    k: int = 60,
) -> List[Dict[str, Any]]:
    """Reciprocal-rank-fusion variant keyed by ``(kb, source, order)``.

    Keeps cross-KB documents distinct even when they share ``meta.source`` +
    ``meta.order``.
    """
    if not result_sets:
        return []
    scored: Dict[Any, List[Any]] = {}
    insertion: Dict[Any, int] = {}
    counter = 0
    for kb_name, docs in result_sets.items():
        for rank, raw_doc in enumerate(docs or [], 1):
            tagged = _tag_kb(raw_doc, kb_name)
            meta = tagged.get("meta") or {}
            doc_id = (
                kb_name,
                meta.get("source", ""),
                meta.get("order", 0),
                meta.get("chunk_index", 0),
            )
            rrf_score = 1.0 / (k + rank)
            if doc_id in scored:
                scored[doc_id][0] += rrf_score
            else:
                scored[doc_id] = [rrf_score, tagged]
                insertion[doc_id] = counter
                counter += 1

    ordered = sorted(
        scored.items(),
        key=lambda kv: (-kv[1][0], insertion[kv[0]]),
    )
    result: List[Dict[str, Any]] = []
    for _doc_id, (score, doc) in ordered[:top_n]:
        item = dict(doc)
        item["rrf_score"] = score
        result.append(item)
    return result


def _kb_of(passage: Dict[str, Any]) -> Optional[str]:
    if passage.get("_source_kb"):
        return passage["_source_kb"]
    meta = passage.get("meta") or {}
    return meta.get("_source_kb")


def _log_tiebreak_failed(reason: str, kb_names: Sequence[str], error: Optional[str] = None) -> None:
    payload = {
        "event": "tiebreak_failed",
        "reason": reason,
        "kb_count": len(kb_names),
        "kb_names": list(kb_names),
    }
    if error:
        payload["error"] = error
    logger.warning("Rerank tiebreak failed: %s | Payload: %s", reason, payload)


def pick_rerank_winner(
    query: str,
    passages: List[Dict[str, Any]],
    rerank_fn: Callable[[str, List[Dict[str, Any]], int], List[Dict[str, Any]]],
    kb_order: Sequence[str],
) -> Optional[str]:
    """Return the KB of the rerank top-1; tie-break by original ``score`` field.
    
    Returns None if no passages, empty ranked, or no scored winner can be determined (fail-closed).
    """
    if not passages:
        return None
    try:
        ranked = rerank_fn(query, passages, len(passages)) or []
    except Exception as exc:
        logger.warning("rerank failed in pick_rerank_winner: %s", exc)
        return None
    if not ranked:
        return None

    top_score = ranked[0].get("rerank_score")
    if top_score is None:
        return None
    tied = [p for p in ranked if p.get("rerank_score") == top_score]
    winner = (
        tied[0]
        if len(tied) == 1
        else max(tied, key=lambda p: p.get("score", 0.0))
    )
    return _kb_of(winner)


__all__ = [
    "parallel_kb_search",
    "rrf_merge_by_kb",
    "pick_rerank_winner",
    "resolve_tiebreak",
]


def resolve_tiebreak(
    query: str,
    candidates: Sequence[Any],
    search_fn: Callable[[str, str, int], List[Dict[str, Any]]],
    rerank_fn: Optional[Callable[[str, List[Dict[str, Any]], int], List[Dict[str, Any]]]],
    top_k: int = 5,
) -> Optional[str]:
    """Run cross-KB search → RRF → rerank to break a tie between candidates.

    Returns None if reranker is missing, merged results are empty, or rerank fails (fail-closed).
    """
    if not candidates:
        raise ValueError("resolve_tiebreak requires at least one KB candidate")
    kb_names: List[str] = []
    for cand in candidates:
        name = _candidate_to_kb_name(cand)
        if name:
            kb_names.append(name)
    if not kb_names:
        raise ValueError("resolve_tiebreak requires at least one KB candidate")

    if rerank_fn is None:
        _log_tiebreak_failed("no_reranker", kb_names)
        return None

    result_sets = parallel_kb_search(query, kb_names, search_fn, top_k=top_k)
    merged = rrf_merge_by_kb(result_sets, top_n=max(top_k * 2, 10))
    if not merged:
        _log_tiebreak_failed("empty_merged", kb_names)
        return None

    try:
        winner = pick_rerank_winner(query, merged, rerank_fn, kb_names)
    except Exception as exc:
        _log_tiebreak_failed("rerank_exception", kb_names, error=type(exc).__name__)
        return None

    if winner is None:
        _log_tiebreak_failed("rerank_no_winner", kb_names)
        return None

    return winner
