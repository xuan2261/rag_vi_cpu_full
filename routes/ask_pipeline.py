"""Pipeline helpers for /ask endpoints (Phase 04 Sprint 2 split from routes/ask.py).

Extracted to keep routes/ask.py below the 250-LOC guard. Behaviour is
unchanged — these helpers are imported back into routes.ask and used by
both api_ask (sync) and api_ask_stream (SSE).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

from core.config_values import get_config
from core.conversation_memory import get_conversation_manager
from core.intent_classifier import get_intent_classifier
from core.prompt_manager import get_prompt_manager


logger = logging.getLogger(__name__)


# Curated allowlist of institution labels emitted by `core.search._extract_institution_label`.
# Headers fed into the LLM prompt MUST come from this set — never from regex on the
# context body, which an attacker can plant via document content.
INSTITUTION_LABEL_ALLOWLIST = frozenset({
    "HVQP",
    "Trường SQ/ĐH",
    "HV chuyên ngành",
    "Trường CĐ",
    "Trường TC",
    "Trường QS QK",
})


# Think-block stripping for Qwen3.
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _strip_think_blocks(text: str) -> str:
    """Remove <think>...</think> blocks from LLM output."""
    return _THINK_BLOCK_RE.sub("", text).strip()


def _build_institution_headers(ctx_items, allowlist=INSTITUTION_LABEL_ALLOWLIST, cap=5):
    """Build institution headers list from typed metadata only.

    Each item's curated label is derived via `_extract_institution_label`, which
    inspects `meta.article_title` and the first line of `text` against a hard-coded
    pattern table. Only labels in `allowlist` are kept. Order-preserving dedupe;
    capped at `cap` to bound prompt growth.
    """
    from core.search import _extract_institution_label

    seen = []
    for item in ctx_items or []:
        if not isinstance(item, dict):
            continue
        label = _extract_institution_label(item)
        if label and label in allowlist and label not in seen:
            seen.append(label)
            if len(seen) >= cap:
                break
    return seen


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


def _is_vi_qwen_rag_model(state, req) -> bool:
    """Check if current LLM is a Vi-Qwen2-RAG model (needs special prompt template)."""
    llm_path = (req.llm_model or state.current_llm_path or "").lower()
    return "vi-qwen2" in llm_path and "rag" in llm_path


def _select_template_by_intent(question: str, prompt_manager) -> str:
    """Select prompt template based on intent classification.

    Falls back to qa_default if intent confidence is too low or the mapped
    template doesn't exist.
    """
    try:
        classifier = get_intent_classifier()
        result = classifier.classify(question)
        if result.confidence >= classifier.confidence_threshold and result.prompt_template:
            template = prompt_manager.get_template(result.prompt_template)
            if template:
                logger.debug(
                    "Intent '%s' (%.2f) → template '%s'",
                    result.intent, result.confidence, result.prompt_template,
                )
                return result.prompt_template
    except Exception as e:
        logger.debug("Intent classification skipped: %s", e)
    return "qa_default"


def _do_retrieval(req, state, emb_model, llm, debug_session_id):
    """Shared retrieval logic for sync and stream endpoints."""
    rag_logger = state.rag_logger
    normalize_text = state.normalize_text
    filter_context_by_query_intent = state.filter_context_by_query_intent
    format_context = state.format_context
    hybrid_pool = state.hybrid_pool

    config = get_config()
    from core.query import get_pipeline_config
    pipe_cfg = get_pipeline_config(req.question)

    if "top_k" in pipe_cfg:
        req.top_k = pipe_cfg["top_k"]

    q_norm = normalize_text(req.question)
    index, chunks, bm25 = state.get_index(req.kb)

    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = state.multi_hop_context(
            q_norm, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
        )
        rag_logger.retrieval_performance(
            f"Multi-hop retrieval completed - items={len(ctx_items)}"
        )
    else:
        fetch_top_k = min(req.top_k * 3, config.RERANKER_MAX_CANDIDATES)
        ctx_items = state.hybrid_search(
            q_norm, index, bm25, chunks, emb_model,
            top_k=fetch_top_k, pool=hybrid_pool, session_id=debug_session_id,
            alpha=pipe_cfg.get("alpha"),
        )
        if req.use_reranker:
            ctx_items = state.rerank_passages(
                q_norm, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
            )
            ctx_items = state.reorder_context(ctx_items)
        rag_logger.retrieval_performance(
            f"Standard retrieval completed - items={len(ctx_items)} "
            f"(fetched {fetch_top_k} for filtering)"
        )

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    filtered_ctx_items, filter_warnings = filter_context_by_query_intent(q_norm, ctx_items)
    if filter_warnings:
        for warning in filter_warnings:
            rag_logger.info("CONTEXT_FILTER", warning)
        ctx_items = filtered_ctx_items

    from core.context import deduplicate_by_article_topic
    before_dedup = len(ctx_items)
    ctx_items = deduplicate_by_article_topic(ctx_items, query=req.question)
    if len(ctx_items) < before_dedup:
        rag_logger.info(
            "CONTEXT_DEDUP",
            f"Deduplicated {before_dedup} → {len(ctx_items)} items "
            f"(removed {before_dedup - len(ctx_items)} article/topic dupes)",
        )

    ctx_items = ctx_items[:req.top_k]

    if config.ADAPTIVE_RETRIEVAL and len(ctx_items) > config.ADAPTIVE_MIN_PASSAGES:
        from core.pipeline_executor import adaptive_passage_selection
        ctx_items = adaptive_passage_selection(
            ctx_items,
            max_k=req.top_k,
            min_passages=config.ADAPTIVE_MIN_PASSAGES,
            score_ratio=config.ADAPTIVE_SCORE_RATIO,
            gap_threshold=config.ADAPTIVE_GAP_THRESHOLD,
        )

    rag_logger.start_timer("context_formatting")
    llm_path = req.llm_model or state.current_llm_path or ""
    budget = config.get_context_budget_for_model(llm_path)
    context = format_context(
        ctx_items,
        max_tokens=budget["max_context_tokens"],
        max_passages=budget["max_passages"],
        query=req.question,
    )
    format_time = rag_logger.end_timer("context_formatting", log_result=False)

    max_p = budget["max_passages"]
    if max_p and len(ctx_items) > max_p:
        ctx_items = ctx_items[:max_p]

    return q_norm, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg


def _build_prompts(req, state, context, q, ctx_items=None):
    """Build system and user prompts from templates.

    Template selection priority:
    1. Vi-Qwen2-RAG model (no history) → qa_vi_qwen_rag
    2. Conversation history → qa_with_history
    3. force_vietnamese → qa_force_vietnamese
    4. strict_mode → qa_strict
    5. Intent-based (legal/technical/comparison) → specialized template
    6. Default → qa_default
    """
    prompt_manager = get_prompt_manager()
    conv_manager = get_conversation_manager()
    session = conv_manager.get_or_create_session(req.session_id) if req.session_id else None
    history = session.get_context(max_turns=5) if session else ""

    use_vi_qwen = _is_vi_qwen_rag_model(state, req)

    strict_mode = getattr(req, "strict_mode", False) or state.strict_mode
    if use_vi_qwen and not history:
        template_name = "qa_vi_qwen_rag"
    elif history:
        template_name = "qa_with_history"
    elif getattr(req, "force_vietnamese", False):
        template_name = "qa_force_vietnamese"
    elif strict_mode:
        template_name = "qa_strict"
    else:
        template_name = _select_template_by_intent(q, prompt_manager)

    template = prompt_manager.get_template(template_name)

    render_kwargs = {"context": context, "question": q}
    if history:
        render_kwargs["history"] = history

    rendered = template.render(**render_kwargs)

    if use_vi_qwen:
        sys_prompt = rendered["system"]
    else:
        config = get_config()
        llm_path = req.llm_model or state.current_llm_path or ""
        base_sys = config.get_system_prompt_for_model(llm_path)
        template_sys = rendered["system"]
        sys_prompt = (
            f"{base_sys}\n\n{template_sys}"
            if base_sys and template_sys
            else (base_sys or template_sys)
        )
    user_prompt = rendered["user"]

    # Inject strict separation instruction if multiple institutions are detected.
    # Headers are derived from typed item metadata via the curated allowlist —
    # NOT from regex over the (attacker-controllable) context body.
    institution_headers = _build_institution_headers(ctx_items or [])
    if len(institution_headers) > 1:
        headers_list = ", ".join([f"'{h}'" for h in institution_headers])
        user_prompt += (
            f"\n\n[LƯU Ý QUAN TRỌNG: Tài liệu quy định điều kiện khác nhau cho "
            f"các đối tượng: {headers_list}. Bạn BẮT BUỘC phải trả lời tách biệt "
            f"thành {len(institution_headers)} mục cho từng loại trường, KHÔNG "
            f"ĐƯỢC GỘP CHUNG và KHÔNG ĐƯỢC BỎ SÓT.]"
        )

    return sys_prompt, user_prompt, session


__all__ = [
    "INSTITUTION_LABEL_ALLOWLIST",
    "_THINK_BLOCK_RE",
    "_strip_think_blocks",
    "_build_institution_headers",
    "_collect_context_article_evidence",
    "_is_very_low_confidence_context",
    "_low_confidence_not_found_answer",
    "_is_vi_qwen_rag_model",
    "_select_template_by_intent",
    "_do_retrieval",
    "_build_prompts",
]
