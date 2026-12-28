"""Pipeline helpers for /ask endpoints (Phase 04 Sprint 2 split from routes/ask.py).

Extracted to keep routes/ask.py below the 250-LOC guard. Behaviour is
unchanged — these helpers are imported back into routes.ask and used by
both api_ask (sync) and api_ask_stream (SSE).
"""

from __future__ import annotations

import logging
import re

from core.config_values import get_config
from .ask_prompt_builder import (
    INSTITUTION_LABEL_ALLOWLIST,
    build_institution_headers as _build_institution_headers,
    build_prompts as _build_prompts,
    is_vi_qwen_rag_model as _is_vi_qwen_rag_model,
    select_template_by_intent as _select_template_by_intent,
)
from .retrieval_retry import (
    best_retrieval_score as _best_retrieval_score,
    format_context_with_kept as _format_context_with_kept,
    select_comparison_field as _select_comparison_field,
    public_query_expansion_metadata as _public_query_expansion_metadata,
    public_retrieval_retry_metadata as _public_retrieval_retry_metadata,
    retrieval_retry_exhausted as _retrieval_retry_exhausted,
    retry_reason as _retry_reason,
    run_expanded_retrieval as _run_expanded_retrieval,
    run_standard_retrieval as _run_standard_retrieval,
    select_retry_profile as _select_retry_profile,
)


logger = logging.getLogger(__name__)


# Think-block stripping for Qwen3.
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _strip_think_blocks(text: str) -> str:
    """Remove <think>...</think> blocks from LLM output."""
    return _THINK_BLOCK_RE.sub("", text).strip()


def _collect_context_article_evidence(ctx_items):
    """Collect article strings plus nearby text for reference validation."""
    evidence = []
    for item in ctx_items:
        meta = item.get("meta", {}) if isinstance(item, dict) else {}
        for key in ("article", "article_full"):
            value = meta.get(key, "")
            if value:
                evidence.append(str(value))
        text = str(item.get("text", "")) if isinstance(item, dict) else ""
        evidence.extend(re.findall(r"[^\n]*(?:Điều\s+\d+)[^\n]*", text))
    return evidence


def _is_very_low_confidence_context(ctx_items, threshold: float = 0.01) -> bool:
    """Detect retrieval that is too weak to safely send to the LLM."""
    if not ctx_items:
        return False
    scores = [
        float(item.get("rerank_score", item.get("score", 0)) or 0)
        for item in ctx_items
        if isinstance(item, dict)
    ]
    if not scores:
        return False
    return max(scores) < threshold and any(
        bool(item.get("low_confidence")) for item in ctx_items if isinstance(item, dict)
    )


def _low_confidence_not_found_answer() -> str:
    return (
        "Không tìm thấy thông tin này trong tài liệu hiện có. "
        "Vui lòng kiểm tra lại Knowledge Base đang chọn."
    )


def _do_retrieval(req, state, emb_model, llm, debug_session_id, classification=None, query_embedding=None):
    """Shared retrieval logic for sync and stream endpoints.

    When ``classification`` is provided, a confident corpus-backed intent may
    override the complexity-based alpha/top_k (see ``get_intent_aware_config``);
    otherwise behaviour is identical to the legacy complexity routing.
    """
    rag_logger = state.rag_logger
    normalize_text = state.normalize_text
    filter_context_by_query_intent = state.filter_context_by_query_intent
    format_context = state.format_context
    hybrid_pool = state.hybrid_pool

    config = get_config()
    from core.query import get_intent_aware_config
    pipe_cfg = get_intent_aware_config(req.question, classification)

    effective_top_k = pipe_cfg.get("top_k", req.top_k)

    q_norm = normalize_text(req.question)
    index, chunks, bm25 = state.get_index(req.kb)

    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = state.multi_hop_context(
            q_norm, req.kb, emb_model, llm, top_k=effective_top_k, session_id=debug_session_id
        )
        rag_logger.retrieval_performance(
            f"Multi-hop retrieval completed - items={len(ctx_items)}"
        )
        pipe_cfg["retrieval_retry"] = {
            "attempted": False,
            "reason": "multi_hop",
        }
    else:
        ctx_items, fetch_top_k = _run_standard_retrieval(
            req, state, q_norm, index, bm25, chunks, emb_model,
            debug_session_id, config, pipe_cfg, query_embedding=query_embedding,
        )
        retry_reason = _retry_reason(ctx_items, config.RETRIEVAL_RETRY_MIN_SCORE)
        pipe_cfg["retrieval_retry"] = {
            "attempted": False,
            "reason": retry_reason if config.RETRIEVAL_RETRY_ENABLED else "disabled",
            "original_score": round(_best_retrieval_score(ctx_items), 4),
        }
        if config.RETRIEVAL_RETRY_ENABLED and retry_reason != "high_confidence":
            retry_profile = _select_retry_profile(req.question, pipe_cfg, config)
            retry_ctx_items, retry_fetch_top_k = _run_standard_retrieval(
                req, state, q_norm, index, bm25, chunks, emb_model,
                debug_session_id, config, pipe_cfg, retry_profile, query_embedding=query_embedding,
            )
            expansion_used = False
            expansion_variants = []
            if config.SELECTIVE_QUERY_EXPANSION_ENABLED:
                from core.query import should_use_selective_expansion
                if should_use_selective_expansion(
                    req.question, retry_reason, pipe_cfg.get("complexity", "")
                ):
                    expanded_items, expanded_fetch_top_k, expansion_variants = (
                        _run_expanded_retrieval(
                            req, state, q_norm, index, bm25, chunks, emb_model,
                            debug_session_id, config, retry_profile,
                        )
                    )
                    expansion_field = _select_comparison_field(
                        expanded_items, retry_ctx_items
                    )
                    if expanded_items and _best_retrieval_score(
                        expanded_items, field=expansion_field
                    ) > _best_retrieval_score(retry_ctx_items, field=expansion_field):
                        retry_ctx_items = expanded_items
                        retry_fetch_top_k = expanded_fetch_top_k
                        expansion_used = True
            # Compare original vs retry on the SAME score field so a 0–1
            # rerank_score isn't measured against a ~0.016-scale rrf_score.
            compare_field = _select_comparison_field(ctx_items, retry_ctx_items)
            original_score = _best_retrieval_score(ctx_items, field=compare_field)
            retry_score = _best_retrieval_score(retry_ctx_items, field=compare_field)
            retry_after_reason = _retry_reason(
                retry_ctx_items, config.RETRIEVAL_RETRY_MIN_SCORE
            )
            use_retry = retry_after_reason == "high_confidence" and retry_score > original_score
            original_low_flag = any(
                bool(item.get("low_confidence")) for item in ctx_items if isinstance(item, dict)
            )
            original_unusable = (
                retry_reason == "empty_context"
                or _is_very_low_confidence_context(ctx_items)
                or (retry_reason == "low_score" and original_low_flag)
            )
            if use_retry:
                ctx_items = retry_ctx_items
                fetch_top_k = retry_fetch_top_k
            pipe_cfg["retrieval_retry"] = {
                "attempted": True,
                "reason": retry_reason,
                "profile": retry_profile["name"],
                "selected": use_retry,
                "exhausted": bool(not use_retry and original_unusable),
                "original_score": round(original_score, 4),
                "retry_score": round(retry_score, 4),
                "retry_reason": retry_after_reason,
            }
            pipe_cfg["query_expansion"] = {
                "attempted": bool(config.SELECTIVE_QUERY_EXPANSION_ENABLED),
                "used": expansion_used,
                "variant_count": len(expansion_variants),
                "profile": "rules",
            }
            rag_logger.info(
                "RETRIEVAL_RETRY",
                f"reason={retry_reason} profile={retry_profile['name']} "
                f"selected={use_retry} original={original_score:.3f} retry={retry_score:.3f}",
            )
        else:
            pipe_cfg["query_expansion"] = {
                "attempted": False,
                "used": False,
                "variant_count": 0,
                "profile": "rules",
            }
        rag_logger.retrieval_performance(
            f"Standard retrieval completed - items={len(ctx_items)} "
            f"(fetched {fetch_top_k} for filtering)"
        )

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    filtered_ctx_items, filter_warnings = filter_context_by_query_intent(q_norm, ctx_items)
    if filter_warnings:
        for warning in filter_warnings:
            rag_logger.info("CONTEXT_FILTER", warning)
        # Demote, never drop: the filter is a keyword heuristic and can be wrong.
        kept = {id(item) for item in filtered_ctx_items}
        ctx_items = filtered_ctx_items + [i for i in ctx_items if id(i) not in kept]

    from core.context import deduplicate_by_article_topic
    before_dedup = len(ctx_items)
    ctx_items = deduplicate_by_article_topic(ctx_items, query=req.question)
    if len(ctx_items) < before_dedup:
        rag_logger.info(
            "CONTEXT_DEDUP",
            f"Deduplicated {before_dedup} → {len(ctx_items)} items "
            f"(removed {before_dedup - len(ctx_items)} article/topic dupes)",
        )

    ctx_items = ctx_items[:effective_top_k]

    if config.ADAPTIVE_RETRIEVAL and len(ctx_items) > config.ADAPTIVE_MIN_PASSAGES:
        from core.pipeline_executor import adaptive_passage_selection
        ctx_items = adaptive_passage_selection(
            ctx_items,
            max_k=effective_top_k,
            min_passages=config.ADAPTIVE_MIN_PASSAGES,
            score_ratio=config.ADAPTIVE_SCORE_RATIO,
            gap_threshold=config.ADAPTIVE_GAP_THRESHOLD,
        )

    rag_logger.start_timer("context_formatting")
    llm_path = req.llm_model or state.current_llm_path or ""
    budget = config.get_context_budget_for_model(llm_path)
    if getattr(config, "PARENT_CHILD_EXPANSION_ENABLED", True) and chunks:
        from core.parent_child_expander import expand_to_parent_articles
        ctx_items = expand_to_parent_articles(
            ctx_items[:budget["max_passages"]], chunks,
            max_passage_chars=config.MAX_PASSAGE_CHARS,
            max_total_chars=int(budget["max_context_tokens"] * 3 * 0.92),  # headers
            query=req.question,
        )
    context, ctx_items = _format_context_with_kept(
        format_context, ctx_items,
        max_tokens=budget["max_context_tokens"],
        max_passages=budget["max_passages"],
        query=req.question,
    )
    format_time = rag_logger.end_timer("context_formatting", log_result=False)

    return q_norm, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg

__all__ = [
    "INSTITUTION_LABEL_ALLOWLIST",
    "_THINK_BLOCK_RE",
    "_strip_think_blocks",
    "_build_institution_headers",
    "_collect_context_article_evidence",
    "_is_very_low_confidence_context",
    "_best_retrieval_score",
    "_retry_reason",
    "_select_retry_profile",
    "_public_retrieval_retry_metadata",
    "_public_query_expansion_metadata",
    "_retrieval_retry_exhausted",
    "_low_confidence_not_found_answer",
    "_is_vi_qwen_rag_model",
    "_select_template_by_intent",
    "_do_retrieval",
    "_build_prompts",
]
