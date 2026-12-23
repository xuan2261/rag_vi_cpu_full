"""RAG /ask endpoints — endpoint definitions only.

Pipeline helpers live in routes.ask_pipeline; session/intent endpoints
in routes.ask_session_endpoints. Streaming generators in
routes.ask_streaming_handler.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from core.cache import get_cache, get_embedding_cache
from core.config_values import get_config
from core.intent_classifier import get_intent_classifier
from core.model_initializer import get_llm_inference_lock
from core.model_performance_tracker import ModelInfo
from core.output_safety import sanitize_answer
from core.response_validator import validate_response_with_feedback
from core.prompt_safety import escape_user_query

from .ask_pipeline import (
    INSTITUTION_LABEL_ALLOWLIST,
    _build_institution_headers,
    _build_prompts,
    _collect_context_article_evidence,
    _do_retrieval,
    _is_very_low_confidence_context,
    _low_confidence_not_found_answer,
    _public_query_expansion_metadata,
    _public_retrieval_retry_metadata,
    _retrieval_retry_exhausted,
    _strip_think_blocks,
)
from .ask_routing import maybe_resolve_auto_kb
from .ask_session_endpoints import ClassifyRequest
from .ask_streaming_handler import create_streaming_response_generator_async
from .state import get_app_state

logger = logging.getLogger(__name__)


class AskReq(BaseModel):
    """Request model for RAG query with input validation."""

    question: str = Field(
        ..., min_length=1, max_length=2000,
        description="The question to ask (1-2000 characters)",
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

    @field_validator("llm_model", "emb_model", mode="before")
    @classmethod
    def ignore_public_model_overrides(cls, _v):
        return None


router = APIRouter(tags=["ask"])


def _public_validation_feedback(feedback: dict | None) -> dict:
    if not isinstance(feedback, dict):
        return {
            "attempted": False,
            "final_action": "keep",
            "reasons": [],
            "grounded": True,
        }
    return {
        "attempted": bool(feedback.get("attempted", False)),
        "final_action": str(feedback.get("final_action", "keep")),
        "reasons": list(feedback.get("reasons", [])),
        "grounded": bool(feedback.get("grounded", True)),
    }


def _low_confidence_validation(reason: str) -> dict:
    return {
        "attempted": False,
        "final_action": "fallback",
        "reasons": [reason],
        "grounded": True,
    }


def _public_cached_response(response: dict, include_debug: bool = False) -> dict:
    """Normalize cached ask responses before returning them to clients."""
    _ = include_debug
    public = response.copy()
    public.pop("debug", None)
    public.pop("session_id", None)
    if "validation" not in public:
        public["validation"] = _public_validation_feedback(None)
    else:
        public["validation"] = _public_validation_feedback(public.get("validation"))
    if "retrieval_retry" in public:
        public["retrieval_retry"] = _public_retrieval_retry_metadata(
            public.get("retrieval_retry")
        )
    if "query_expansion" in public:
        public_expansion = _public_query_expansion_metadata(
            public.get("query_expansion")
        )
        if public_expansion:
            public["query_expansion"] = public_expansion
        else:
            public.pop("query_expansion", None)
    return public


def _cacheable_response(response: dict) -> dict:
    cached = response.copy()
    cached.pop("debug", None)
    cached.pop("session_id", None)
    return _public_cached_response(cached, include_debug=False)


def _build_cache_scope(req: AskReq, state) -> str:
    """Build cache scope key isolating responses by effective model and request flags."""
    parts = (
        req.llm_model or getattr(state, "current_llm_path", "") or "",
        req.emb_model or getattr(state, "current_emb_path", "") or "",
        bool(req.use_hybrid),
        bool(req.use_reranker),
        bool(req.multi_hop),
        int(req.top_k),
        bool(req.force_vietnamese),
        bool(getattr(state, "strict_mode", False)),
    )
    return "|".join(str(p) for p in parts)


def _has_prior_history(req: AskReq, state) -> bool:
    """Return True when req.session_id already contains prior conversation turns."""
    if not req.session_id:
        return False
    conv_manager = getattr(state, "conversation_manager", None)
    if conv_manager is None:
        return False
    try:
        existing = conv_manager.get_session(req.session_id)
        return bool(existing and getattr(existing, "messages", None))
    except Exception:
        return False

from fastapi import HTTPException
from core.rate_limit import try_acquire_rate_limit
import asyncio
from core.async_helpers import to_thread_safe

def _acquire_rate_limit_sync(request: Request, state) -> None:
    client = request.client
    host = client.host if client and getattr(client, "host", None) else "unknown"
    key = f"ask:{host}"
    
    db_path = None
    if state.conversation_manager and getattr(state.conversation_manager, "db_path", None):
        db_path = state.conversation_manager.db_path
    else:
        db_path = get_config().DATA_DIR / "shared_state.db"

    granted = try_acquire_rate_limit(
        db_path,
        key,
        now=time.time(),
        window=get_config().RATE_LIMIT_ASK_WINDOW_SEC,
    )
    if not granted:
        raise HTTPException(status_code=503, detail="Server busy — too many requests. Please retry shortly.")

async def _acquire_rate_limit_async(request: Request, state) -> None:
    await to_thread_safe(_acquire_rate_limit_sync, request, state)


def _classify_safe(question: str):
    """Classify once per request; reused for retrieval, template, and metadata.

    Returns None on any failure so retrieval/template fall back to the
    complexity-based defaults (never raises into the request path).
    """
    try:
        return get_intent_classifier().classify(question)
    except Exception as exc:  # pragma: no cover - defensive, classify is keyword-only
        logger.warning("Intent classification failed: %s", exc)
        return None


def _accepts_kwarg(fn, name: str) -> bool:
    """Return True if ``fn`` accepts keyword argument ``name`` or ``**kwargs``."""
    try:
        params = inspect.signature(fn).parameters
        return name in params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
    except (TypeError, ValueError):
        return False


def _make_query_encoder(
    q_norm: str,
    emb_model_getter,
    emb_path: Optional[str],
    initial_embedding=None,
):
    """Return a lazy single-encode closure memoizing the 1D float32 query embedding."""
    box = [
        np.asarray(initial_embedding, dtype=np.float32).reshape(-1)
        if initial_embedding is not None
        else None
    ]

    def get_q_emb() -> Optional[np.ndarray]:
        if box[0] is not None:
            return box[0]
        emb_cache = None
        use_model_id = False
        model_id = emb_path or ""
        try:
            emb_cache = get_embedding_cache()
            use_model_id = bool(getattr(emb_cache, "supports_model_id", False))
            cached = (
                emb_cache.get(q_norm, model_id=model_id)
                if use_model_id
                else emb_cache.get(q_norm)
            )
            if cached is not None:
                box[0] = np.asarray(cached, dtype=np.float32).reshape(-1)
                return box[0]
        except Exception:
            emb_cache = None
        emb_model = emb_model_getter()
        encode_fn = getattr(emb_model, "encode", None)
        if emb_model is None or not callable(encode_fn):
            return None
        try:
            raw = encode_fn([q_norm], normalize_embeddings=True)
        except TypeError:
            raw = encode_fn([q_norm])
        vec = np.asarray(raw, dtype=np.float32).reshape(-1)
        box[0] = vec
        if emb_cache is not None:
            try:
                if use_model_id:
                    emb_cache.put(q_norm, vec, model_id=model_id)
                else:
                    emb_cache.put(q_norm, vec)
            except Exception:
                pass
        return vec

    return get_q_emb


def _call_canonical_safe(fn, q_norm: str, emb_model, query_embedding):
    """Call try_canonical_answer, passing query_embedding only if supported."""
    if query_embedding is not None and _accepts_kwarg(fn, "query_embedding"):
        return fn(q_norm, emb_model, query_embedding=query_embedding)
    return fn(q_norm, emb_model)


def _call_do_retrieval_safe(
    req, state, emb_model, llm, debug_session_id, classification, query_embedding
):
    """Call _do_retrieval, passing query_embedding only if supported."""
    if query_embedding is not None and _accepts_kwarg(_do_retrieval, "query_embedding"):
        return _do_retrieval(
            req, state, emb_model, llm, debug_session_id, classification,
            query_embedding=query_embedding,
        )
    return _do_retrieval(req, state, emb_model, llm, debug_session_id, classification)


@router.post("/ask/stream")
async def api_ask_stream(req: AskReq, request: Request):
    """Streaming RAG query endpoint with real-time LLM generation."""
    state = get_app_state()
    await _acquire_rate_limit_async(request, state)

    from starlette.background import BackgroundTask
    from core.sse_concurrency import acquire_sse_slot, release_sse_slot
    # Per-client SSE fairness keys on the direct peer IP (same trust model as the
    # rate limiter: X-Forwarded-For is not trusted, to avoid spoofed identities).
    # Behind a reverse proxy that does not preserve the peer IP, all clients share
    # one key — acceptable for the intended direct-connect LAN deployment.
    sse_key = request.client.host if request.client else "unknown"
    if not acquire_sse_slot(sse_key):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail="Server busy — too many concurrent streams. Please retry.",
        )

    sessions_to_clean = []
    released_flag = {"v": False}
    def release_once():
        if not released_flag["v"]:
            released_flag["v"] = True
            release_sse_slot(sse_key)
            try:
                for sid in sessions_to_clean:
                    state.model_tracker.end_session(sid)
            except Exception:
                pass

    _release_task = BackgroundTask(release_once)

    try:
        return await _build_stream_response(req, request, state, _release_task, sessions_to_clean)
    except Exception:
        release_once()
        raise


async def _build_stream_response(req: AskReq, request: Request, state, _release_task, sessions_to_clean: list):
    # Phase 9 — auto-routing dispatch. Chitchat / disambiguate short-circuit
    # the streaming generator and emit a single complete event instead.
    auto = await to_thread_safe(maybe_resolve_auto_kb, req, state)
    if auto.early_response is not None:
        early = auto.early_response

        def early_generator():
            payload = {"type": "complete", "data": early}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            early_generator(), media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache", "Connection": "keep-alive",
            },
            background=_release_task,
        )
    if auto.resolved_kb is not None:
        req.kb = auto.resolved_kb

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

        q_norm = normalize_text(req.question)
        q_emb_initial = getattr(auto, "query_embedding", None)
        emb_box = [None]

        def _get_emb_model():
            if emb_box[0] is None:
                emb_box[0] = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
            return emb_box[0]

        get_q_emb = _make_query_encoder(
            q_norm, _get_emb_model, req.emb_model or current_emb_path,
            initial_embedding=q_emb_initial,
        )

        cache_scope = _build_cache_scope(req, state)
        bypass_cache = _has_prior_history(req, state)
        cache = None
        kb_version = None

        if bypass_cache:
            rag_logger.info("CACHE", "Cache BYPASS - session has prior conversation history")
        else:
            try:
                cache = get_cache()
                kb_version = state.get_kb_version(req.kb)
                cached_response, cache_type = await to_thread_safe(
                    cache.get,
                    query=req.question,
                    kb=req.kb,
                    kb_version=kb_version,
                    cache_scope=cache_scope,
                    query_embedding=q_emb_initial,
                    embedding_fn=get_q_emb,
                )
                if cached_response:
                    total_time = time.perf_counter() - request_start_time
                    rag_logger.info("CACHE", f"Stream cache HIT ({cache_type}) - query: {req.question[:50]}...")
                    rag_debugger.end_session(debug_session_id)
                    public_cached = _public_cached_response(
                        cached_response,
                        include_debug=bool(getattr(req, "include_debug", False)),
                    )
                    public_cached["cache_hit"] = cache_type
                    public_cached["metrics"] = {"total_time": total_time, "cache_type": cache_type}

                    def cached_generator():
                        yield f"data: {json.dumps({'type': 'complete', 'data': public_cached}, ensure_ascii=False)}\n\n"

                    return StreamingResponse(
                        cached_generator(),
                        media_type="text/event-stream",
                        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
                        background=_release_task,
                    )
                rag_logger.info("CACHE", f"Stream cache MISS - query: {req.question[:50]}...")
            except Exception as e:
                rag_logger.warning("CACHE", f"Stream cache lookup failed: {e}")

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
        emb_model = await to_thread_safe(_get_emb_model)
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
        sessions_to_clean.append(emb_session_id)

        q_emb = await to_thread_safe(get_q_emb)
        canon = await to_thread_safe(
            _call_canonical_safe, state.try_canonical_answer, q_norm, emb_model, q_emb
        )
        if canon:
            canon = sanitize_answer(canon)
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
                canonical_generator(), media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
                background=_release_task,
            )

        # Load LLM and do retrieval
        llm = await to_thread_safe(state.get_llm, req.llm_model) if req.llm_model else await to_thread_safe(state.get_llm)
        classification = await to_thread_safe(_classify_safe, req.question)
        q, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg = await to_thread_safe(
            _call_do_retrieval_safe, req, state, emb_model, llm, debug_session_id, classification, q_emb
        )

        if _retrieval_retry_exhausted(pipe_cfg) or _is_very_low_confidence_context(ctx_items):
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
            public_expansion = _public_query_expansion_metadata(
                pipe_cfg.get("query_expansion")
            )
            validation_payload = _low_confidence_validation(
                "retrieval_retry_exhausted"
                if _retrieval_retry_exhausted(pipe_cfg)
                else "low_confidence_context"
            )

            def low_confidence_generator():
                payload = {
                    "answer": ans,
                    "citations": [],
                    "mode": "low_confidence_not_found",
                    "kb": req.kb,
                    "retrieval_retry": _public_retrieval_retry_metadata(
                        pipe_cfg.get("retrieval_retry")
                    ),
                    "validation": validation_payload,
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
                if public_expansion:
                    payload["query_expansion"] = public_expansion
                data = {
                    "type": "complete",
                    "data": payload,
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            return StreamingResponse(
                low_confidence_generator(), media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache", "Connection": "keep-alive",
                },
                background=_release_task,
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
        sessions_to_clean.append(llm_session_id)

        # Build prompts
        sys_prompt, user_prompt, session = _build_prompts(req, state, context, q, ctx_items, classification)

        rag_logger.info("ASK_STREAM", f"Context prepared - length={len(context)} chars")

        def _put_stream_cache(payload: dict) -> None:
            _cache = cache or get_cache()
            _kb_ver = kb_version if kb_version is not None else state.get_kb_version(req.kb)
            _cache.put(
                query=req.question,
                response=_cacheable_response(payload),
                kb=req.kb,
                kb_version=_kb_ver,
                cache_scope=cache_scope,
                query_embedding=q_emb,
            )

        return StreamingResponse(
            create_streaming_response_generator_async(
                request,
                req=req, pipe_cfg=pipe_cfg, debug_session_id=debug_session_id,
                emb_model=emb_model, llm=llm, index=index, chunks=chunks, bm25=bm25,
                ctx_items=ctx_items, context=context, sys=sys_prompt, user_prompt=user_prompt,
                q=q, retrieval_time=retrieval_time, emb_session_id=emb_session_id,
                llm_session_id=llm_session_id, request_start_time=request_start_time,
                conversation_session=session,
                cache_put_callback=(None if bypass_cache else _put_stream_cache),
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache", "Connection": "keep-alive",
            },
            background=_release_task,
        )

    except Exception as e:
        error_msg = str(e)
        rag_logger.error("ASK_STREAM", f"Streaming request failed: {error_msg}")
        rag_debugger.end_session(debug_session_id)
        raise


@router.post("/ask")
def api_ask(req: AskReq, request: Request):
    """Main RAG query endpoint - retrieval, context formatting, and LLM generation."""
    state = get_app_state()
    _acquire_rate_limit_sync(request, state)

    # Phase 9 — auto-routing dispatch. Only fires when req.kb == "auto".
    auto = maybe_resolve_auto_kb(req, state)
    if auto.early_response is not None:
        return auto.early_response
    if auto.resolved_kb is not None:
        req.kb = auto.resolved_kb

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

    q_norm = normalize_text(req.question)
    q_emb_initial = getattr(auto, "query_embedding", None)
    emb_box = [None]

    def _get_emb_model():
        if emb_box[0] is None:
            emb_box[0] = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
        return emb_box[0]

    get_q_emb = _make_query_encoder(
        q_norm, _get_emb_model, req.emb_model or current_emb_path,
        initial_embedding=q_emb_initial,
    )

    cache_scope = _build_cache_scope(req, state)
    bypass_cache = _has_prior_history(req, state)
    cache = None
    kb_version = None

    # Cache lookup (bypass for multi-turn follow-ups so LAN users never collide)
    if bypass_cache:
        rag_logger.info("CACHE", "Cache BYPASS - session has prior conversation history")
    else:
        try:
            cache = get_cache()
            kb_version = state.get_kb_version(req.kb)
            cached_response, cache_type = cache.get(
                query=req.question,
                kb=req.kb,
                kb_version=kb_version,
                cache_scope=cache_scope,
                query_embedding=q_emb_initial,
                embedding_fn=get_q_emb,
            )
            if cached_response:
                total_time = time.perf_counter() - request_start_time
                rag_logger.info("CACHE", f"Cache HIT ({cache_type}) - query: {req.question[:50]}...")
                rag_debugger.end_session(debug_session_id)
                cached_response = _public_cached_response(
                    cached_response,
                    include_debug=bool(getattr(req, "include_debug", False)),
                )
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
    emb_model = _get_emb_model()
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

    q_emb = get_q_emb()
    canon = _call_canonical_safe(state.try_canonical_answer, q_norm, emb_model, q_emb)
    if canon:
        # H9-sec — canonical answers come from a curated source but pass
        # through the same sanitisation gate as RAG output for consistency.
        canon = sanitize_answer(canon)
        model_tracker.end_session(emb_session_id)
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_logger.info("ASK", f"Served from canonical QA - total_time={total_time:.3f}s")
        rag_logger.track_metric("canonical_answers", 1, "usage")
        rag_debugger.breakpoint("canonical_answer", session_id=debug_session_id, answer=canon, total_time=total_time)
        rag_debugger.end_session(debug_session_id)
        return {"answer": canon, "citations": [], "mode": "canonical"}

    llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()

    # Classify once; reused for retrieval config, prompt template, and metadata.
    classification = _classify_safe(req.question)

    # Retrieval
    q, index, chunks, bm25, ctx_items, context, retrieval_time, format_time, pipe_cfg = _call_do_retrieval_safe(
        req, state, emb_model, llm, debug_session_id, classification, q_emb
    )

    if _retrieval_retry_exhausted(pipe_cfg) or _is_very_low_confidence_context(ctx_items):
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
        public_expansion = _public_query_expansion_metadata(
            pipe_cfg.get("query_expansion")
        )
        validation_payload = _low_confidence_validation(
            "retrieval_retry_exhausted"
            if _retrieval_retry_exhausted(pipe_cfg)
            else "low_confidence_context"
        )
        response = {
            "answer": ans,
            "citations": [],
            "mode": "low_confidence_not_found",
            "retrieval_retry": _public_retrieval_retry_metadata(
                pipe_cfg.get("retrieval_retry")
            ),
            "validation": validation_payload,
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
        if public_expansion:
            response["query_expansion"] = public_expansion
        return response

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
    sys_prompt, user_prompt, session = _build_prompts(req, state, context, q, ctx_items, classification)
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

    with get_llm_inference_lock():
        out = llm.create_chat_completion(**chat_kwargs)
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)

    raw_ans = out["choices"][0]["message"]["content"] or ""
    ctx_articles = _collect_context_article_evidence(ctx_items)
    ans = clean_response_text(
        raw_ans,
        question=req.question,
        ctx_articles=ctx_articles,
        num_passages=len(ctx_items),
    )

    # Validate response quality — retry/fallback if echo or false not-found
    ans, validation_feedback = validate_response_with_feedback(
        ans=ans, context=context, question=req.question,
        ctx_items=ctx_items, llm=llm, config=get_config(),
        clean_response_text=clean_response_text, nice_title=nice_title,
    )
    # H9-sec — strip XSS at the response boundary. Defence-in-depth even
    # when the frontend sanitises; the server is the authoritative trust
    # boundary against stored-XSS via KB chunks bleeding through the LLM.
    ans = sanitize_answer(ans)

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
        state.conversation_manager.save_exchange(session.session_id, escape_user_query(req.question), ans)

    response = {"answer": ans, "citations": cites, "mode": "rag", "kb": req.kb}
    if pipe_cfg.get("retrieval_retry"):
        response["retrieval_retry"] = _public_retrieval_retry_metadata(
            pipe_cfg["retrieval_retry"]
        )
    public_expansion = _public_query_expansion_metadata(pipe_cfg.get("query_expansion"))
    if public_expansion:
        response["query_expansion"] = public_expansion
    response["validation"] = _public_validation_feedback(validation_feedback)
    if auto.routing_metadata:
        response["routing_metadata"] = auto.routing_metadata

    # Intent metadata — reuse the single classification from above (no re-classify).
    if classification is not None:
        response["intent"] = {
            "name": classification.intent, "confidence": classification.confidence,
            "matched_keywords": classification.matched_keywords,
        }
    response["metrics"] = {
        "total_time": total_time,
        "generation_time": generation_time,
        "retrieval_time": retrieval_time,
        "tokens_used": tokens_used,
        "tokens_per_second": tokens_per_second,
        "context_length": len(context),
        "citations_count": len(cites),
    }

    if session:
        response["session_id"] = session.session_id
    if hasattr(req, "include_debug") and req.include_debug:
        response["debug"] = {
            "session_id": debug_session_id,
            "summary": debug_summary.summary if debug_summary else None,
            "retrieval_retry": _public_retrieval_retry_metadata(
                pipe_cfg.get("retrieval_retry")
            ),
            "validation": _public_validation_feedback(validation_feedback),
        }

    # Cache the response (skip for multi-turn follow-ups)
    if not bypass_cache:
        try:
            _cache = cache or get_cache()
            _kb_ver = kb_version if kb_version is not None else state.get_kb_version(req.kb)
            _cache.put(
                query=req.question,
                response=_cacheable_response(response),
                kb=req.kb,
                kb_version=_kb_ver,
                cache_scope=cache_scope,
                query_embedding=q_emb,
            )
        except Exception as e:
            rag_logger.warning("CACHE", f"Failed to cache response: {e}")

    return response


__all__ = ["AskReq", "router", "api_ask", "api_ask_stream"]

