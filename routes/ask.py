"""
RAG Ask Endpoints - Main query endpoints for the RAG system.

Endpoint definitions only. Pipeline and streaming logic in separate modules.
"""

import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from core.model_performance_tracker import ModelInfo
from core.cache import get_cache
from core.config_values import get_config
from core.prompt_manager import get_prompt_manager
from core.conversation_memory import get_conversation_manager
from core.intent_classifier import get_intent_classifier
from core.responses import error_response, ErrorCode
from core.response_validator import validate_and_retry_response

from .state import get_app_state
from .ask_streaming_handler import create_streaming_response_generator

logger = logging.getLogger(__name__)


# Request model with validation
class AskReq(BaseModel):
    """Request model for RAG query with input validation."""

    question: str = Field(
        ..., min_length=1, max_length=10000,
        description="The question to ask (1-10000 characters)",
    )
    kb: str = Field(
        default="default", min_length=1, max_length=100,
        description="Knowledge base name",
    )
    top_k: int = Field(
        default=5, ge=1, le=50, description="Number of top results to retrieve (1-50)"
    )
    use_hybrid: bool = True
    use_reranker: bool = True
    multi_hop: bool = False
    llm_model: Optional[str] = None
    emb_model: Optional[str] = None
    force_vietnamese: bool = False
    include_debug: bool = False
    session_id: Optional[str] = Field(
        default=None,
        description="Session ID for multi-turn conversation.",
    )

    model_config = {"protected_namespaces": ()}

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty or whitespace only")
        return v

    @field_validator("kb")
    @classmethod
    def validate_kb(cls, v: str) -> str:
        v = v.strip().lower()
        if not v:
            return "default"
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Invalid knowledge base name")
        return v


router = APIRouter(tags=["ask"])


# --- Think-block stripping for Qwen3 ---
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _strip_think_blocks(text: str) -> str:
    """Remove <think>...</think> blocks from LLM output.

    Qwen3 models emit internal reasoning in <think> tags.
    This strips them from the final answer.
    """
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

    # Override top_k if pipeline config dictates it
    if "top_k" in pipe_cfg:
        req.top_k = pipe_cfg["top_k"]

    q_norm = normalize_text(req.question)
    index, chunks, bm25 = state.get_index(req.kb)

    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = state.multi_hop_context(
            q_norm, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
        )
        rag_logger.retrieval_performance(f"Multi-hop retrieval completed - items={len(ctx_items)}")
    else:
        fetch_top_k = min(req.top_k * 3, config.RERANKER_MAX_CANDIDATES)
        ctx_items = state.hybrid_search(
            q_norm, index, bm25, chunks, emb_model,
            top_k=fetch_top_k, pool=hybrid_pool, session_id=debug_session_id,
        )
        if req.use_reranker:
            ctx_items = state.rerank_passages(
                q_norm, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
            )
            ctx_items = state.reorder_context(ctx_items)
        rag_logger.retrieval_performance(
            f"Standard retrieval completed - items={len(ctx_items)} (fetched {fetch_top_k} for filtering)"
        )

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    # Filter context by query intent
    filtered_ctx_items, filter_warnings = filter_context_by_query_intent(q_norm, ctx_items)
    if filter_warnings:
        for warning in filter_warnings:
            rag_logger.info("CONTEXT_FILTER", warning)
        ctx_items = filtered_ctx_items

    # Deduplicate chunks by article number + role/rank topic
    from core.context import deduplicate_by_article_topic
    before_dedup = len(ctx_items)
    ctx_items = deduplicate_by_article_topic(ctx_items, query=req.question)
    if len(ctx_items) < before_dedup:
        rag_logger.info(
            "CONTEXT_DEDUP",
            f"Deduplicated {before_dedup} → {len(ctx_items)} items (removed {before_dedup - len(ctx_items)} article/topic dupes)",
        )

    ctx_items = ctx_items[:req.top_k]

    # Adaptive passage selection — drop low-quality passages to reduce context
    if config.ADAPTIVE_RETRIEVAL and len(ctx_items) > config.ADAPTIVE_MIN_PASSAGES:
        from core.pipeline_executor import adaptive_passage_selection
        ctx_items = adaptive_passage_selection(
            ctx_items,
            max_k=req.top_k,
            min_passages=config.ADAPTIVE_MIN_PASSAGES,
            score_ratio=config.ADAPTIVE_SCORE_RATIO,
            gap_threshold=config.ADAPTIVE_GAP_THRESHOLD,
        )

    # Context formatting — apply model-specific budget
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

    # Cap ctx_items to match actual passages in context (budget max_passages)
    max_p = budget["max_passages"]
    if max_p and len(ctx_items) > max_p:
        ctx_items = ctx_items[:max_p]

    return q_norm, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg


def _is_vi_qwen_rag_model(state, req) -> bool:
    """Check if current LLM is a Vi-Qwen2-RAG model (needs special prompt template)."""
    llm_path = (req.llm_model or state.current_llm_path or "").lower()
    return "vi-qwen2" in llm_path and "rag" in llm_path


def _build_prompts(req, state, context, q):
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
        # Use intent classifier to select specialized template
        template_name = _select_template_by_intent(q, prompt_manager)

    template = prompt_manager.get_template(template_name)

    render_kwargs = {"context": context, "question": q}
    if history:
        render_kwargs["history"] = history

    rendered = template.render(**render_kwargs)

    if use_vi_qwen:
        # Vi-Qwen2-RAG: use ONLY the template's short system prompt (no base_sys)
        sys_prompt = rendered["system"]
    else:
        # Load system prompt theo model (Qwen3 dung prompt rieng, default dung v6)
        config = get_config()
        llm_path = req.llm_model or state.current_llm_path or ""
        base_sys = config.get_system_prompt_for_model(llm_path)
        template_sys = rendered["system"]
        sys_prompt = f"{base_sys}\n\n{template_sys}" if base_sys and template_sys else (base_sys or template_sys)
    user_prompt = rendered["user"]

    # Inject strict separation instruction if multiple institutions are detected
    import re
    institution_headers = set(re.findall(r"=== (.*?) ===", context))
    if len(institution_headers) > 1:
        headers_list = ", ".join([f"'{h}'" for h in institution_headers])
        user_prompt += f"\n\n[LƯU Ý QUAN TRỌNG: Tài liệu quy định điều kiện khác nhau cho các đối tượng: {headers_list}. Bạn BẮT BUỘC phải trả lời tách biệt thành {len(institution_headers)} mục cho từng loại trường, KHÔNG ĐƯỢC GỘP CHUNG và KHÔNG ĐƯỢC BỎ SÓT.]"

    return sys_prompt, user_prompt, session


def _select_template_by_intent(question: str, prompt_manager) -> str:
    """Select prompt template based on intent classification.

    Falls back to qa_default if intent confidence is too low
    or the mapped template doesn't exist.
    """
    try:
        classifier = get_intent_classifier()
        result = classifier.classify(question)
        # Only use specialized template if confidence is above threshold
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


@router.post("/ask/stream")
def api_ask_stream(req: AskReq):
    """Streaming RAG query endpoint with real-time LLM generation."""
    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger
    model_tracker = state.model_tracker
    current_llm_path = state.current_llm_path
    current_emb_path = state.current_emb_path
    normalize_text = state.normalize_text

    debug_session_id = rag_debugger.start_session()

    try:
        request_start_time = time.perf_counter()
        rag_logger.start_timer("total_request")

        rag_logger.info("ASK_STREAM", f"Streaming request - kb={req.kb} top_k={req.top_k}")

        rag_debugger.breakpoint(
            "request_start", session_id=debug_session_id,
            question=req.question, kb=req.kb, top_k=req.top_k,
            use_hybrid=req.use_hybrid, use_reranker=req.use_reranker,
            multi_hop=req.multi_hop,
            llm_model=req.llm_model or current_llm_path,
            emb_model=req.emb_model or current_emb_path,
            request_timestamp=datetime.now().isoformat(),
            streaming=True,
        )

        # Load embedding model
        rag_logger.start_timer("model_loading")
        emb_model = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
        rag_logger.end_timer("model_loading", log_result=False)

        emb_model_info = ModelInfo(
            name=Path(current_emb_path).name, path=current_emb_path,
            type="embedding", size_bytes=0,
        )
        emb_model_id = model_tracker.register_model(emb_model_info)
        emb_session_id = model_tracker.start_session(
            emb_model_id, "inference",
            {"question_length": len(req.question), "kb": req.kb, "top_k": req.top_k, "streaming": True},
        )

        q_norm = normalize_text(req.question)
        canon = state.try_canonical_answer(q_norm, emb_model)
        if canon:
            model_tracker.end_session(emb_session_id)
            total_time = rag_logger.end_timer("total_request", log_result=False)
            rag_logger.info("ASK_STREAM", f"Served from canonical QA - total_time={total_time:.3f}s")

            def canonical_generator():
                data = {
                    "type": "complete",
                    "data": {
                        "answer": canon, "citations": [], "mode": "canonical", "kb": req.kb,
                        "metrics": {"total_time": total_time, "generation_time": 0, "retrieval_time": 0,
                                    "tokens_used": 0, "tokens_per_second": 0, "context_length": 0, "citations_count": 0},
                    },
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            rag_debugger.end_session(debug_session_id)
            return StreamingResponse(
                canonical_generator(), media_type="text/plain",
                headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
            )

        # Load LLM and do retrieval
        llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
        q, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg = _do_retrieval(
            req, state, emb_model, llm, debug_session_id
        )

        if _is_very_low_confidence_context(ctx_items):
            ans = _low_confidence_not_found_answer()
            total_time = time.perf_counter() - request_start_time
            model_tracker.end_session(
                emb_session_id,
                {
                    "retrieval_time": retrieval_time,
                    "context_length": len(context),
                    "chunks_retrieved": len(ctx_items),
                    "low_confidence": True,
                },
            )
            rag_debugger.breakpoint(
                "response_complete", session_id=debug_session_id,
                answer=ans, answer_length=len(ans), citations_count=0,
                total_time=total_time, generation_time=0,
                retrieval_time=retrieval_time, tokens_used=0,
                tokens_per_second=0, context_length=len(context),
                context_passages_count=len(re.findall(r'^\[\d+\]', context, re.MULTILINE)),
                llm_model_used=req.llm_model or current_llm_path,
                emb_model_used=req.emb_model or current_emb_path,
                reranker_used=req.use_reranker, hybrid_search_used=req.use_hybrid,
                multi_hop_used=req.multi_hop, kb_used=req.kb,
                response_mode="low_confidence_not_found",
            )
            rag_debugger.end_session(debug_session_id)

            def low_confidence_generator():
                data = {
                    "type": "complete",
                    "data": {
                        "answer": ans,
                        "citations": [],
                        "mode": "low_confidence_not_found",
                        "kb": req.kb,
                        "metrics": {
                            "total_time": total_time,
                            "generation_time": 0,
                            "retrieval_time": retrieval_time,
                            "tokens_used": 0,
                            "tokens_per_second": 0,
                            "context_length": len(context),
                            "citations_count": 0,
                        },
                    },
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            return StreamingResponse(
                low_confidence_generator(), media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache", "Connection": "keep-alive",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Cache-Control",
                },
            )

        # LLM performance tracking
        llm_model_info = ModelInfo(
            name=Path(current_llm_path).stem, path=current_llm_path,
            type="llm", size_bytes=0,
        )
        llm_model_id = model_tracker.register_model(llm_model_info)
        llm_session_id = model_tracker.start_session(
            llm_model_id, "generation",
            {"question_length": len(q), "max_tokens": 1200, "temperature": 0.1, "streaming": True},
        )

        # Build prompts
        sys_prompt, user_prompt, session = _build_prompts(req, state, context, q)

        rag_logger.info("ASK_STREAM", f"Context prepared - length={len(context)} chars")

        return StreamingResponse(
            create_streaming_response_generator(
                req=req, pipe_cfg=pipe_cfg, debug_session_id=debug_session_id,
                emb_model=emb_model, llm=llm, index=index, chunks=chunks, bm25=bm25,
                ctx_items=ctx_items, context=context, sys=sys_prompt, user_prompt=user_prompt,
                q=q, retrieval_time=retrieval_time, emb_session_id=emb_session_id,
                llm_session_id=llm_session_id, request_start_time=request_start_time,
                conversation_session=session,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache", "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Cache-Control",
            },
        )

    except Exception as e:
        error_msg = str(e)
        rag_logger.error("ASK_STREAM", f"Streaming request failed: {error_msg}")
        rag_debugger.end_session(debug_session_id)

        def error_generator():
            data = {"type": "error", "data": {"error": error_msg, "session_id": debug_session_id}}
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            error_generator(), media_type="text/plain",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )


@router.post("/ask")
def api_ask(req: AskReq):
    """Main RAG query endpoint - retrieval, context formatting, and LLM generation."""
    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger
    model_tracker = state.model_tracker
    current_llm_path = state.current_llm_path
    current_emb_path = state.current_emb_path
    normalize_text = state.normalize_text
    clean_response_text = state.clean_response_text
    nice_title = state.nice_title

    debug_session_id = rag_debugger.start_session()
    rag_logger.start_timer("total_request")
    request_start_time = time.perf_counter()

    # Cache lookup
    try:
        cache = get_cache(embedding_model=state.get_emb())
        kb_version = state.get_kb_version(req.kb)
        cached_response, cache_type = cache.get(query=req.question, kb=req.kb, kb_version=kb_version)
        if cached_response:
            total_time = time.perf_counter() - request_start_time
            rag_logger.info("CACHE", f"Cache HIT ({cache_type}) - query: {req.question[:50]}...")
            rag_debugger.end_session(debug_session_id)
            cached_response = cached_response.copy()
            cached_response["cache_hit"] = cache_type
            cached_response["metrics"] = {"total_time": total_time, "cache_type": cache_type}
            return cached_response
        rag_logger.info("CACHE", f"Cache MISS - query: {req.question[:50]}...")
    except Exception as e:
        rag_logger.warning("CACHE", f"Cache lookup failed: {e}")

    rag_logger.info("ASK", f"Request - kb={req.kb} top_k={req.top_k}")

    rag_debugger.breakpoint(
        "request_start", session_id=debug_session_id,
        question=req.question, kb=req.kb, top_k=req.top_k,
        use_hybrid=req.use_hybrid, use_reranker=req.use_reranker,
        multi_hop=req.multi_hop,
        llm_model=req.llm_model or current_llm_path,
        emb_model=req.emb_model or current_emb_path,
        request_timestamp=datetime.now().isoformat(),
    )

    # Load models
    rag_logger.start_timer("model_loading")
    emb_model = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
    rag_logger.end_timer("model_loading", log_result=False)

    emb_model_info = ModelInfo(
        name=Path(current_emb_path).name, path=current_emb_path,
        type="embedding", size_bytes=0,
    )
    emb_model_id = model_tracker.register_model(emb_model_info)
    emb_session_id = model_tracker.start_session(
        emb_model_id, "inference",
        {"question_length": len(req.question), "kb": req.kb, "top_k": req.top_k},
    )

    q_norm = normalize_text(req.question)
    canon = state.try_canonical_answer(q_norm, emb_model)
    if canon:
        model_tracker.end_session(emb_session_id)
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_logger.info("ASK", f"Served from canonical QA - total_time={total_time:.3f}s")
        rag_logger.track_metric("canonical_answers", 1, "usage")
        rag_debugger.breakpoint("canonical_answer", session_id=debug_session_id, answer=canon, total_time=total_time)
        rag_debugger.end_session(debug_session_id)
        return {"answer": canon, "citations": [], "mode": "canonical"}

    llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()

    # Retrieval
    q, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg = _do_retrieval(
        req, state, emb_model, llm, debug_session_id
    )

    if _is_very_low_confidence_context(ctx_items):
        ans = _low_confidence_not_found_answer()
        model_tracker.end_session(
            emb_session_id,
            {
                "retrieval_time": retrieval_time,
                "context_length": len(context),
                "chunks_retrieved": len(ctx_items),
                "low_confidence": True,
            },
        )
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_debugger.breakpoint(
            "response_complete", session_id=debug_session_id,
            answer=ans, answer_length=len(ans), citations_count=0,
            total_time=total_time, generation_time=0, retrieval_time=retrieval_time,
            tokens_used=0, tokens_per_second=0,
            context_length=len(context), context_passages_count=len(re.findall(r'^\[\d+\]', context, re.MULTILINE)),
            llm_model_used=req.llm_model or current_llm_path,
            emb_model_used=req.emb_model or current_emb_path,
            reranker_used=req.use_reranker, hybrid_search_used=req.use_hybrid,
            multi_hop_used=req.multi_hop, kb_used=req.kb,
            response_mode="low_confidence_not_found",
        )
        rag_debugger.end_session(debug_session_id)
        return {
            "answer": ans,
            "citations": [],
            "mode": "low_confidence_not_found",
            "metrics": {
                "total_time": total_time,
                "generation_time": 0,
                "retrieval_time": retrieval_time,
                "tokens_used": 0,
                "tokens_per_second": 0,
                "context_length": len(context),
                "citations_count": 0,
            },
        }

    rag_debugger.breakpoint(
        "context_formatting", session_id=debug_session_id,
        raw_passages_count=len(ctx_items), formatted_context_length=len(context),
        formatting_time=format_time,
        context_preview=context[:500] + "..." if len(context) > 500 else context,
        passages_sources=[item["meta"].get("source", "unknown") for item in ctx_items[:5]],
    )

    # End embedding session
    model_tracker.end_session(
        emb_session_id,
        {"retrieval_time": retrieval_time, "context_length": len(context), "chunks_retrieved": len(ctx_items)},
    )

    # Build prompts
    sys_prompt, user_prompt, session = _build_prompts(req, state, context, q)
    rag_logger.step_debugging(f"System prompt:\n{sys_prompt}")
    rag_logger.step_debugging(f"User prompt:\n{user_prompt}")

    # LLM performance tracking
    llm_model_info = ModelInfo(
        name=Path(current_llm_path).stem, path=current_llm_path, type="llm",
        size_bytes=Path(current_llm_path).stat().st_size if Path(current_llm_path).exists() else 0,
    )
    llm_model_id = model_tracker.register_model(llm_model_info)
    llm_session_id = model_tracker.start_session(
        llm_model_id, "generation",
        {"question_length": len(q), "context_length": len(context), "max_tokens": 1500, "temperature": 0.1},
    )

    # LLM generation - use model-specific params
    rag_logger.start_timer("llm_generation")
    gen_params = get_config().get_generation_params(
        req.llm_model or current_llm_path or ""
    )
    max_tokens = min(gen_params["max_tokens"], pipe_cfg.get("max_tokens", gen_params["max_tokens"]))
    chat_kwargs = {
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": gen_params["temperature"],
        "max_tokens": max_tokens,
        "top_p": gen_params.get("top_p", get_config().TOP_P),
        "repeat_penalty": gen_params.get("repeat_penalty", get_config().REPEAT_PENALTY),
        "stream": False,
    }
    # top_k chi them khi co gia tri (llama-cpp-python ho tro top_k)
    if "top_k" in gen_params:
        chat_kwargs["top_k"] = gen_params["top_k"]

    out = llm.create_chat_completion(**chat_kwargs)
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)

    raw_ans = out["choices"][0]["message"]["content"] or ""
    ctx_articles = _collect_context_article_evidence(ctx_items)
    ans = clean_response_text(raw_ans, question=req.question, ctx_articles=ctx_articles)

    # Validate response quality — retry/fallback if echo or false not-found
    ans = validate_and_retry_response(
        ans=ans, context=context, question=req.question,
        ctx_items=ctx_items, llm=llm, config=get_config(),
        clean_response_text=clean_response_text, nice_title=nice_title,
    )

    total_time = rag_logger.end_timer("total_request", log_result=False)

    tokens_used = out.get("usage", {}).get("total_tokens", 0)
    tokens_per_second = (
        tokens_used / generation_time
        if generation_time > 0 and isinstance(tokens_used, (int, float))
        else 0
    )

    model_tracker.end_session(
        llm_session_id,
        {
            "tokens_generated": tokens_used, "tokens_per_second": tokens_per_second,
            "answer_length": len(ans), "context_utilization": len(context) / 8000,
        },
    )

    rag_debugger.breakpoint(
        "llm_generation", session_id=debug_session_id,
        prompt_length=len(user_prompt), context_length=len(context),
        generation_time=generation_time, tokens_used=tokens_used,
        tokens_per_second=tokens_per_second, answer_length=len(ans) if ans else 0,
        llm_model=req.llm_model or current_llm_path,
        temperature=gen_params["temperature"], max_tokens=gen_params["max_tokens"],
        answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
    )

    rag_logger.llm_generation(
        f"Generation completed - tokens={tokens_used}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
    )

    # Track metrics
    rag_logger.track_metric("generation_time", generation_time, "performance")
    rag_logger.track_metric("total_request_time", total_time, "performance")
    rag_logger.track_metric("tokens_used", tokens_used if isinstance(tokens_used, (int, float)) else 0, "usage")
    rag_logger.track_metric("context_length", len(context), "usage")
    rag_logger.track_metric("citations_count", len(ctx_items), "usage")
    rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

    system_info = rag_logger.get_system_info()
    rag_logger.track_metric("cpu_usage", system_info.get("cpu_percent", 0), "system")
    rag_logger.track_metric("memory_usage", system_info.get("memory_percent", 0), "system")

    # Create citations
    cites = []
    for i, s in enumerate(ctx_items):
        source_path = s["meta"]["source"]
        title = nice_title(source_path)
        article = s["meta"].get("article", "") or s["meta"].get("article_full", "")
        if not article:
            text = s.get("text", "")
            match = re.search(r"Điều\s+(\d+)(?:\.\s*([^\.]{0,50}))?", text)
            if match:
                dieu_num = match.group(1)
                dieu_title = match.group(2).strip() if match.group(2) else ""
                article = f"Điều {dieu_num}" + (f". {dieu_title}" if dieu_title else "")
        citation = {"source": source_path, "title": title, "article": article, "citation_number": i + 1}
        cites.append(citation)

    rag_debugger.breakpoint(
        "response_complete", session_id=debug_session_id,
        answer=ans, answer_length=len(ans) if ans else 0, citations_count=len(cites),
        total_time=total_time, generation_time=generation_time, retrieval_time=retrieval_time,
        tokens_used=tokens_used, tokens_per_second=tokens_per_second,
        context_length=len(context), context_passages_count=len(re.findall(r'^\[\d+\]', context, re.MULTILINE)),
        llm_model_used=req.llm_model or current_llm_path,
        emb_model_used=req.emb_model or current_emb_path,
        reranker_used=req.use_reranker, hybrid_search_used=req.use_hybrid,
        multi_hop_used=req.multi_hop, kb_used=req.kb, response_mode="rag",
    )

    debug_summary = rag_debugger.end_session(debug_session_id)

    if session:
        session.add_exchange(req.question, ans)

    response = {"answer": ans, "citations": cites, "mode": "rag", "kb": req.kb}

    # Intent classification
    try:
        classifier = get_intent_classifier()
        classification = classifier.classify(req.question)
        response["intent"] = {
            "name": classification.intent, "confidence": classification.confidence,
            "matched_keywords": classification.matched_keywords, "pipeline": classification.pipeline,
        }
    except Exception as e:
        rag_logger.warning("INTENT", f"Intent classification failed: {e}")

    if session:
        response["session_id"] = session.session_id
    if hasattr(req, "include_debug") and req.include_debug:
        response["debug"] = {
            "session_id": debug_session_id,
            "summary": debug_summary.summary if debug_summary else None,
        }

    # Cache the response
    try:
        cache = get_cache()
        kb_version = state.get_kb_version(req.kb)
        cache.put(query=req.question, response=response.copy(), kb=req.kb, kb_version=kb_version)
    except Exception as e:
        rag_logger.warning("CACHE", f"Failed to cache response: {e}")

    return response


# ==================== Session Management Endpoints ====================


class ClearHistoryRequest(BaseModel):
    session_id: str = Field(..., description="Session ID to clear history for")


@router.post("/ask/clear-history")
def clear_conversation_history(req: ClearHistoryRequest):
    """Clear conversation history for a session."""
    conv_manager = get_conversation_manager()
    success = conv_manager.clear_session_history(req.session_id)
    if success:
        return {"success": True, "session_id": req.session_id, "message": "History cleared"}
    return {"success": False, "session_id": req.session_id, "message": "Session not found"}


@router.get("/ask/session/{session_id}")
def get_session_info(session_id: str):
    """Get information about a conversation session."""
    conv_manager = get_conversation_manager()
    session = conv_manager.get_session(session_id)
    if not session:
        return error_response(ErrorCode.NOT_FOUND, f"Session '{session_id}' not found", status_code=404)
    return {
        "session_id": session.session_id,
        "created_at": session.created_at,
        "last_active": session.last_active,
        "message_count": len(session.history),
        "history_preview": session.get_context(max_turns=2) if session.history else None,
    }


@router.delete("/ask/session/{session_id}")
def delete_session(session_id: str):
    """Delete a conversation session completely."""
    conv_manager = get_conversation_manager()
    success = conv_manager.delete_session(session_id)
    if not success:
        return error_response(ErrorCode.NOT_FOUND, f"Session '{session_id}' not found", status_code=404)
    return {"success": True, "session_id": session_id, "message": "Session deleted"}


@router.get("/ask/sessions/stats")
def get_sessions_stats():
    """Get conversation manager statistics."""
    conv_manager = get_conversation_manager()
    return conv_manager.get_stats()


# ==================== Intent Classification Endpoints ====================


class ClassifyRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000, description="Query to classify")


@router.post("/ask/classify")
def classify_intent(req: ClassifyRequest):
    """Classify query intent without executing RAG pipeline."""
    try:
        classifier = get_intent_classifier()
        result = classifier.classify(req.question)
        return {
            "success": True, "question": req.question,
            "classification": {
                "intent": result.intent, "confidence": result.confidence,
                "matched_keywords": result.matched_keywords, "pipeline": result.pipeline,
                "prompt_template": result.prompt_template, "search_config": result.search_config,
            },
        }
    except Exception as e:
        logger.exception("Classification failed")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/ask/intents")
def list_intents():
    """List all available intents."""
    try:
        classifier = get_intent_classifier()
        return {
            "success": True, "intents": classifier.list_intents(),
            "default_intent": classifier.default_intent,
            "confidence_threshold": classifier.confidence_threshold,
        }
    except Exception as e:
        logger.exception("Failed to list intents")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/ask/intents/reload")
def reload_intents():
    """Reload intent configuration from disk."""
    try:
        classifier = get_intent_classifier()
        classifier.reload()
        return {"success": True, "message": "Intents reloaded", "intents": classifier.list_intents()}
    except Exception as e:
        logger.exception("Failed to reload intents")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
