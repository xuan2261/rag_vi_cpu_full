"""Retrieval retry and public metadata helpers for /ask."""

from __future__ import annotations

import inspect
import os


_SCORE_FIELD_PRIORITY = ("rerank_score", "score", "rrf_score")


def best_retrieval_score(ctx_items, field: str | None = None) -> float:
    """Return the strongest available retrieval/rerank score.

    When ``field`` is given, read ONLY that score field from each item (missing
    → 0.0). This lets callers compare two result sets like-for-like instead of
    each set independently surfacing a different score field on a different
    scale (e.g. rerank_score 0–1 vs rrf_score ~0.016).
    """
    scores = []
    for item in ctx_items or []:
        if not isinstance(item, dict):
            continue
        if field is not None:
            scores.append(float(item.get(field, 0) or 0))
        else:
            scores.append(
                float(item.get("rerank_score", item.get("score", item.get("rrf_score", 0))) or 0)
            )
    return max(scores) if scores else 0.0


def select_comparison_field(*ctx_item_lists) -> str:
    """Pick a single score field present across the given result lists.

    Returns the highest-priority field (rerank_score > score > rrf_score) that
    appears in EVERY non-empty list, so both sides of a retry comparison are
    read on the same scale. Falls back to the highest-priority field seen in
    any list, then to ``rerank_score``.
    """
    non_empty = [
        [item for item in items or [] if isinstance(item, dict)]
        for items in ctx_item_lists
    ]
    non_empty = [items for items in non_empty if items]
    if not non_empty:
        return _SCORE_FIELD_PRIORITY[0]

    for candidate in _SCORE_FIELD_PRIORITY:
        if all(any(candidate in item for item in items) for items in non_empty):
            return candidate
    for candidate in _SCORE_FIELD_PRIORITY:
        if any(any(candidate in item for item in items) for items in non_empty):
            return candidate
    return _SCORE_FIELD_PRIORITY[0]


def retry_reason(ctx_items, min_score: float) -> str:
    """Classify whether a retrieval result is weak enough for a retry."""
    if not ctx_items:
        return "empty_context"
    best_score = best_retrieval_score(ctx_items)
    has_low_flag = any(
        bool(item.get("low_confidence")) for item in ctx_items if isinstance(item, dict)
    )
    if best_score < min_score:
        return "low_score"
    if has_low_flag and best_score < max(min_score, 0.35):
        return "low_confidence_flag"
    return "high_confidence"


def select_retry_profile(question: str, pipe_cfg: dict, config) -> dict:
    """Choose one conservative alternate retrieval profile for a weak result."""
    q = (question or "").lower()
    base_alpha = pipe_cfg.get("alpha", config.HYBRID_ALPHA)
    pool_multiplier = max(1.0, config.RETRIEVAL_RETRY_POOL_MULTIPLIER)
    top_k_multiplier = max(1.0, config.RETRIEVAL_RETRY_TOP_K_MULTIPLIER)

    if any(term in q for term in ("so sánh", "khác nhau", "phân biệt")):
        return {
            "name": "comparison",
            "alpha": base_alpha,
            "pool_multiplier": pool_multiplier,
            "top_k_multiplier": max(top_k_multiplier, 2.0),
            "bm25_boost": config.BM25_BOOST,
        }
    if any(term in q for term in ("điều", "quy định", "điều kiện", "thi", "tiêu chuẩn")):
        return {
            "name": "legal_exact",
            "alpha": min(base_alpha, 0.55),
            "pool_multiplier": pool_multiplier,
            "top_k_multiplier": top_k_multiplier,
            "bm25_boost": config.BM25_BOOST * 1.5,
        }
    return {
        "name": "semantic_broad",
        "alpha": max(base_alpha, 0.75),
        "pool_multiplier": pool_multiplier,
        "top_k_multiplier": top_k_multiplier,
        "bm25_boost": config.BM25_BOOST,
    }


def public_retrieval_retry_metadata(metadata: dict | None) -> dict:
    """Return retry metadata safe for non-debug client responses."""
    if not isinstance(metadata, dict):
        return {}
    public_keys = ("attempted", "reason", "profile", "selected", "exhausted")
    return {key: metadata[key] for key in public_keys if key in metadata}


def retrieval_retry_exhausted(pipe_cfg: dict | None) -> bool:
    retry = pipe_cfg.get("retrieval_retry", {}) if isinstance(pipe_cfg, dict) else {}
    return bool(isinstance(retry, dict) and retry.get("exhausted"))


def public_query_expansion_metadata(metadata: dict | None) -> dict:
    """Return expansion metadata only when the feature was actually exercised."""
    if not isinstance(metadata, dict):
        return {}
    if not (metadata.get("attempted") or metadata.get("used")):
        return {}
    public_keys = ("attempted", "used", "variant_count", "profile")
    return {key: metadata[key] for key in public_keys if key in metadata}


def _call_hybrid_search(fn, *args, query_embedding=None, **kwargs):
    """Call hybrid_search, passing query_embedding only when fn accepts it."""
    if query_embedding is not None:
        try:
            params = inspect.signature(fn).parameters
            if "query_embedding" in params or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
            ):
                kwargs["query_embedding"] = query_embedding
        except (TypeError, ValueError):
            pass
    return fn(*args, **kwargs)


def run_standard_retrieval(req, state, q_norm, index, bm25, chunks, emb_model,
                           debug_session_id, config, pipe_cfg, profile=None,
                           query_embedding=None):
    """Run one standard retrieval attempt with optional retry profile overrides."""
    eff_top_k = pipe_cfg.get("top_k", req.top_k) if isinstance(pipe_cfg, dict) else req.top_k
    base_fetch_top_k = min(eff_top_k * 3, config.RERANKER_MAX_CANDIDATES)
    fetch_top_k = base_fetch_top_k
    pool = state.hybrid_pool
    # Per-query alpha is a default; an operator who sets HYBRID_ALPHA means it.
    alpha = config.HYBRID_ALPHA if os.environ.get("HYBRID_ALPHA", "").strip() else pipe_cfg.get("alpha")
    bm25_boost = None

    if profile:
        fetch_top_k = min(
            max(eff_top_k, int(round(base_fetch_top_k * profile["top_k_multiplier"]))),
            config.RERANKER_MAX_CANDIDATES,
        )
        if pool is not None:
            pool = max(pool, int(round(pool * profile["pool_multiplier"])))
        alpha = profile["alpha"]
        bm25_boost = profile["bm25_boost"]

    ctx_items = _call_hybrid_search(
        state.hybrid_search,
        q_norm, index, bm25, chunks, emb_model,
        top_k=fetch_top_k, pool=pool, session_id=debug_session_id,
        alpha=alpha, bm25_boost=bm25_boost, query_embedding=query_embedding,
    )
    if req.use_reranker:
        from core.adaptive_fast_path import apply_fast_path_scores, evaluate_fast_path
        skip_rerank, fp_reason = evaluate_fast_path(
            q_norm,
            ctx_items,
            intent_name=pipe_cfg.get("intent"),
            enabled=(profile is None and bool(getattr(config, "ADAPTIVE_FAST_PATH_ENABLED", True))),
        )
        pipe_cfg["fast_path"] = {"reranker_skipped": skip_rerank, "reason": fp_reason}
        if skip_rerank:
            ctx_items = apply_fast_path_scores(ctx_items, top_k=fetch_top_k, reason=fp_reason)
        else:
            ctx_items = state.rerank_passages(
                q_norm, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
            )
        ctx_items = state.reorder_context(ctx_items)
    return ctx_items, fetch_top_k


def run_expanded_retrieval(req, state, q_norm, index, bm25, chunks, emb_model,
                           debug_session_id, config, profile):
    """Run rule-based query variants and fuse them for a hard retry case."""
    from core.query import generate_selective_query_variants
    from core.rrf_fusion import fuse_with_rrf

    variants = generate_selective_query_variants(
        req.question,
        profile=profile["name"],
        max_variants=config.SELECTIVE_QUERY_EXPANSION_MAX_VARIANTS,
    )
    if len(variants) <= 1:
        return [], 0, variants

    all_results = []
    fetch_top_k = min(req.top_k * 3, config.RERANKER_MAX_CANDIDATES)
    pool = state.hybrid_pool
    if pool is not None:
        pool = max(pool, int(round(pool * profile["pool_multiplier"])))
    for variant in variants:
        results = state.hybrid_search(
            variant, index, bm25, chunks, emb_model,
            top_k=fetch_top_k, pool=pool, session_id=debug_session_id,
            alpha=profile["alpha"], bm25_boost=profile["bm25_boost"],
        )
        all_results.append(results)

    ctx_items = fuse_with_rrf(all_results, k=config.RRF_K, top_n=fetch_top_k)
    ctx_items = sorted(
        ctx_items,
        key=lambda item: float(item.get("rerank_score", item.get("score", item.get("rrf_score", 0))) or 0),
        reverse=True,
    )
    if req.use_reranker:
        ctx_items = state.rerank_passages(
            q_norm, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
        )
        ctx_items = state.reorder_context(ctx_items)
    return ctx_items, fetch_top_k, variants


def format_context_with_kept(
    format_fn, items, *, max_tokens, max_passages, query
):
    """Format context and return ``(context, kept_items)`` aligned to citations."""
    kept_items = []
    kwargs = {"max_tokens": max_tokens, "max_passages": max_passages, "query": query}
    try:
        params = inspect.signature(format_fn).parameters
        supports_kept = "kept_items_out" in params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
    except (TypeError, ValueError):
        supports_kept = False
    if supports_kept:
        kwargs["kept_items_out"] = kept_items
    context = format_fn(items, **kwargs)
    if supports_kept and (kept_items or not context):
        return context, kept_items
    return context, list(items[:max_passages] if max_passages else items)


__all__ = [
    "best_retrieval_score",
    "format_context_with_kept",
    "select_comparison_field",
    "retry_reason",
    "select_retry_profile",
    "public_retrieval_retry_metadata",
    "retrieval_retry_exhausted",
    "public_query_expansion_metadata",
    "run_standard_retrieval",
    "run_expanded_retrieval",
]
