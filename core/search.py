"""
Search và retrieval utilities cho hệ thống RAG tiếng Việt
"""

from typing import Any, Callable, Dict, List, Optional, Tuple

from .config_values import get_config
from .context import compress_passage
from .text_processing import estimate_tokens, nice_title


# Institution type detection patterns for context labeling
_INSTITUTION_PATTERNS = [
    ("Học viện Quốc phòng", "HVQP"),
    ("học viện quốc phòng", "HVQP"),
    ("trường sĩ quan, trường đại học", "Trường SQ/ĐH"),
    ("trường sĩ quan", "Trường SQ/ĐH"),
    ("trường đại học", "Trường SQ/ĐH"),
    ("học viện chuyên ngành", "HV chuyên ngành"),
    ("trường cao đẳng", "Trường CĐ"),
    ("trường trung cấp", "Trường TC"),
    ("trường quân sự quân khu", "Trường QS QK"),
]


def _extract_institution_label(item: Dict) -> str:
    """Extract institution type label from context item metadata.

    Checks article_title and text first line for institution patterns.
    Returns short label like 'HVQP', 'Trường SQ/ĐH', 'Trường CĐ', etc.
    """
    meta = item.get("meta", {})
    article_title = meta.get("article_title", "").lower()
    text = item.get("text", "")
    first_line = text.split("\n")[0].lower() if text else ""

    # Check both article_title and first line of text
    for source in (article_title, first_line):
        for pattern, label in _INSTITUTION_PATTERNS:
            if pattern in source:
                return label
    return ""


def format_context_with_token_limit(
    items: List[Dict], max_tokens: int = None, logger=None, max_passages: int = None
) -> str:
    """
    Format context with token limit to prevent context window overflow.
    Compresses individual passages to MAX_PASSAGE_CHARS before formatting
    to remove boilerplate and keep context concise for LLM.

    Args:
        items: List of context items with 'meta' and 'text' fields
        max_tokens: Maximum number of tokens allowed (uses config if None)
        logger: Optional logger for debugging
        max_passages: Maximum passages to include (applied before formatting)

    Returns:
        Formatted context string
    """
    config = get_config()
    if max_tokens is None:
        max_tokens = getattr(config, "MAX_CONTEXT_TOKENS", 2048)
    max_passage_chars = getattr(config, "MAX_PASSAGE_CHARS", 800)

    # Apply passage cap BEFORE formatting
    if max_passages is not None and len(items) > max_passages:
        if logger:
            logger.step_debugging(
                f"Passage cap applied: {len(items)} → {max_passages} passages"
            )
        items = items[:max_passages]

    # Dynamic sizing: derive per-passage budget from actual token limit.
    # ~4 chars/token for Vietnamese → total_char_budget = max_tokens * 4.
    # Floor at 2000 to preserve structured content (a/b/c/d conditions).
    n_items = len(items) if items else 1
    if n_items > 1:
        total_char_budget = max_tokens * 4  # approximate
        dynamic_budget = max(2000, total_char_budget // n_items)
        max_passage_chars = min(max_passage_chars, dynamic_budget)

    lines = []
    total_tokens = 0

    for i, it in enumerate(items, 1):
        art = it["meta"].get("article", "") or it["meta"].get("article_full", "")
        src = it["meta"]["source"]
        title = nice_title(src)

        # Compress passage to remove boilerplate before formatting
        passage_text = compress_passage(it["text"], max_passage_chars)

        # Add institution label for disambiguation between school types
        institution = _extract_institution_label(it)
        label = f" ({institution})" if institution else ""

        # Format this item
        item_text = f"[{i}] {art}{label} {title}\n{passage_text}\n"
        item_tokens = estimate_tokens(item_text)

        # Check if adding this item would exceed token limit
        if total_tokens + item_tokens > max_tokens:
            if logger:
                logger.step_debugging(
                    f"Context truncated at item {i - 1} to stay within {max_tokens} token limit"
                )
            break

        lines.append(item_text)
        total_tokens += item_tokens

    context = "\n".join(lines)
    if logger:
        logger.step_debugging(
            f"Context formatted: {len(lines)} items, ~{total_tokens} tokens, {len(context)} chars"
        )
    return context


def format_context(items: List[Dict], logger=None) -> str:
    """Legacy format_context function - now uses token-aware version"""
    return format_context_with_token_limit(items, logger=logger)


def reorder_context(items: List[Dict], logger=None) -> List[Dict]:
    """
    Sort context items by rerank_score descending.
    Simple descending order works better with small LLMs (1-3B) that have
    limited attention span — most relevant passage first ensures it gets used.

    Args:
        items: List of context items with optional 'rerank_score' field
        logger: Optional logger for debugging

    Returns:
        Sorted list of context items (highest score first)
    """
    if not items or "rerank_score" not in items[0]:
        return items

    sorted_items = sorted(items, key=lambda x: x.get("rerank_score", 0), reverse=True)

    if logger:
        logger.step_debugging("Context sorted by rerank_score descending")
    return sorted_items


def calculate_hybrid_score(
    faiss_scores: Dict[int, float],
    bm25_scores: Dict[int, float],
    alpha: float = 0.85,
    bm25_boost: float = 1.0,
) -> Dict[int, float]:
    """
    Tính điểm hybrid từ FAISS và BM25 scores

    Args:
        faiss_scores: Dict mapping chunk_id -> faiss score (normalized)
        bm25_scores: Dict mapping chunk_id -> bm25 score (normalized)
        alpha: Weight for FAISS scores (1-alpha for BM25)
        bm25_boost: Boost factor for BM25 scores

    Returns:
        Dict mapping chunk_id -> hybrid score
    """

    def normalize(d: Dict[int, float]) -> Dict[int, float]:
        if not d:
            return {}
        vals = list(d.values())
        if not vals:
            return {}
        mn, mx = min(vals), max(vals)
        if mx - mn < 1e-9:
            return {k: 1.0 for k in d}
        return {k: (v - mn) / (mx - mn) for k, v in d.items()}

    fa = normalize(faiss_scores)
    bm = normalize(bm25_scores)
    ids = set(list(fa.keys()) + list(bm.keys()))

    scores = {
        cid: alpha * fa.get(cid, 0.0) + (1 - alpha) * bm25_boost * bm.get(cid, 0.0)
        for cid in ids
    }

    return scores


def apply_role_rank_boost(
    scores: Dict[int, float],
    chunks: List[Dict],
    expected_role: str | None,
    expected_rank: str | None,
    logger=None,
) -> Dict[int, float]:
    """
    Apply score adjustment based on role-rank matching

    Args:
        scores: Dict mapping chunk_id -> score
        chunks: List of all chunks with metadata
        expected_role: Expected role from query (e.g., 'giang_vien')
        expected_rank: Expected rank from query (e.g., 'chinh', 'cao_cap')
        logger: Optional logger for debugging

    Returns:
        Dict mapping chunk_id -> adjusted score
    """
    if not expected_role:
        return scores

    adjusted_scores = {}
    for cid, score in scores.items():
        if cid < len(chunks):
            chunk_meta = chunks[cid]["meta"]
            chunk_role = chunk_meta.get("role", "khac")
            chunk_rank = chunk_meta.get("rank")

            # Score adjustment multipliers
            score_multiplier = 1.0

            # Perfect match: role + rank
            if (
                chunk_role == expected_role
                and expected_rank
                and chunk_rank == expected_rank
            ):
                score_multiplier = 3.0  # Strong boost for perfect match
                if logger:
                    logger.step_debugging(
                        f"  Perfect match chunk {cid}: role={chunk_role}, rank={chunk_rank}, boost=3.0x"
                    )

            # Role match only (no rank specified or rank matches)
            elif chunk_role == expected_role and not expected_rank:
                score_multiplier = 1.8  # Moderate boost for role match

            # Wrong rank penalty (role matches but rank is different)
            elif (
                chunk_role == expected_role
                and expected_rank
                and chunk_rank != expected_rank
                and chunk_rank
            ):
                score_multiplier = 0.2  # Heavy penalty for wrong rank
                if logger:
                    logger.step_debugging(
                        f"  Wrong rank penalty chunk {cid}: expected={expected_rank}, got={chunk_rank}, penalty=0.2x"
                    )

            # Role doesn't match
            elif chunk_role != expected_role:
                score_multiplier = 0.5  # Penalty for wrong role

            adjusted_scores[cid] = score * score_multiplier
        else:
            adjusted_scores[cid] = score

    return adjusted_scores


def multi_hop_context(
    q: str,
    kb: str,
    emb_model,
    llm,
    load_index_fn: Callable,
    decompose_query_fn: Callable,
    hybrid_search_fn: Callable,
    rerank_passages_fn: Callable,
    hybrid_pool: int = 100,
    top_k: int = 5,
    session_id: Optional[str] = None,
    logger=None,
) -> List[Dict]:
    """Multi-hop reasoning: decompose complex query into sub-queries and aggregate results"""
    if logger:
        logger.start_timer("multi_hop")

    index, chunks, bm25 = load_index_fn(kb)

    # Step 1: Decompose query into sub-queries
    subs = decompose_query_fn(llm, q)
    if logger:
        logger.retrieval_performance(f"Multi-hop sub-queries: {subs}")

    bag, seen = [], set()
    for s in subs:
        cands = hybrid_search_fn(
            s,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=top_k,
            pool=hybrid_pool,
            session_id=session_id,
        )
        cands = rerank_passages_fn(s, cands, top_k=min(3, top_k), session_id=session_id)
        for c in cands:
            uid = (c["meta"].get("source"), c["meta"].get("order"))
            if uid not in seen:
                bag.append(c)
                seen.add(uid)
    out = bag[: max(6, top_k)]

    if logger:
        mhop_time = logger.end_timer("multi_hop", log_result=False)
        logger.retrieval_performance(f"Multi-hop merged context items: {len(out)}")
        logger.timing_benchmark(f"Multi-hop total time: {mhop_time:.3f}s")
        # Track metrics
        logger.track_metric("multihop_time", mhop_time, "performance")
        logger.track_metric("subqueries_count", len(subs), "retrieval")
        logger.track_metric("merged_contexts", len(out), "retrieval")

    return out
