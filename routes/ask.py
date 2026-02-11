"""
RAG Ask Endpoints - Main query endpoints for the RAG system
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterator, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from model_performance_tracker import ModelInfo
from core.cache import get_cache
from core.config_values import get_config
from core.prompt_manager import get_prompt_manager
from core.conversation_memory import get_conversation_manager
from core.intent_classifier import get_intent_classifier

from .state import get_app_state


# Request model with validation
class AskReq(BaseModel):
    """Request model for RAG query with input validation"""

    question: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="The question to ask (1-10000 characters)",
    )
    kb: str = Field(
        default="default",
        min_length=1,
        max_length=100,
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

    # Session ID for conversation memory (multi-turn chat)
    session_id: Optional[str] = Field(
        default=None,
        description="Session ID for multi-turn conversation. If provided, conversation history is used.",
    )

    model_config = {"protected_namespaces": ()}

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        """Validate and sanitize question"""
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty or whitespace only")
        return v

    @field_validator("kb")
    @classmethod
    def validate_kb(cls, v: str) -> str:
        """Validate knowledge base name"""
        v = v.strip().lower()
        if not v:
            return "default"
        # Ensure no path traversal
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Invalid knowledge base name")
        return v


router = APIRouter(tags=["ask"])


def create_streaming_response_generator(
    req: AskReq,
    debug_session_id: str,
    emb_model,
    llm,
    index,
    chunks,
    bm25,
    ctx_items: List[Dict],
    context: str,
    sys: str,
    user_prompt: str,
    q: str,
    retrieval_time: float,
    emb_session_id: str,
    llm_session_id: str,
    request_start_time: float,
    conversation_session=None,
) -> Iterator[str]:
    """Generator for streaming LLM response, yields JSON-encoded chunks

    Phase 5 Optimization:
    - Yields initial metadata immediately before LLM starts
    - Tracks time to first token (TTFT) for performance monitoring
    """
    # Suppress unused parameter warnings
    _ = emb_model, index, chunks, bm25, q

    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger
    model_tracker = state.model_tracker
    clean_response_text = state.clean_response_text
    nice_title = state.nice_title
    current_llm_path = state.current_llm_path
    current_emb_path = state.current_emb_path

    try:
        rag_logger.info("STREAMING", "Starting streaming response generator")

        # Phase 5: Yield initial metadata IMMEDIATELY before LLM starts
        # This reduces perceived latency by showing progress to the user
        metadata_start = time.perf_counter()
        initial_data = {
            "type": "metadata",
            "data": {
                "session_id": debug_session_id,
                "kb": req.kb,
                "question": req.question,
                "context_length": len(context),
                "citations_count": len(ctx_items),
                "retrieval_time": retrieval_time,
                "time_to_metadata": time.perf_counter() - request_start_time,
                "models": {
                    "llm": req.llm_model or current_llm_path,
                    "embedding": req.emb_model or current_emb_path,
                },
            },
        }
        yield f"data: {json.dumps(initial_data, ensure_ascii=False)}\n\n"
        rag_logger.info("STREAMING", f"Yielded initial metadata in {(time.perf_counter() - metadata_start)*1000:.1f}ms")

        # Start LLM generation with streaming
        rag_logger.start_timer("llm_generation")
        rag_logger.info("STREAMING", "Starting LLM generation")

        # Phase 5: Track time to first token
        llm_start_time = time.perf_counter()
        time_to_first_token = None

        # Create streaming chat completion with enhanced parameters
        stream = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": user_prompt},
            ],
            temperature=get_config().TEMPERATURE,
            max_tokens=get_config().MAX_TOKENS,
            top_p=get_config().TOP_P,
            repeat_penalty=get_config().REPEAT_PENALTY,
            stream=True,
        )

        # Track streaming generation
        full_answer = ""
        tokens_count = 0

        for chunk in stream:
            if chunk and "choices" in chunk and len(chunk["choices"]) > 0:
                delta = chunk["choices"][0].get("delta", {})
                content = delta.get("content", "")

                if content:
                    # Phase 5: Track time to first token
                    if time_to_first_token is None:
                        time_to_first_token = time.perf_counter() - llm_start_time
                        rag_logger.info("STREAMING", f"Time to first token: {time_to_first_token*1000:.1f}ms")

                    full_answer += content
                    tokens_count += 1

                    # Yield content chunk with TTFT on first token
                    chunk_data = {
                        "type": "content",
                        "data": {"content": content, "tokens_so_far": tokens_count},
                    }
                    # Include TTFT in first content chunk
                    if tokens_count == 1:
                        chunk_data["data"]["time_to_first_token"] = time_to_first_token
                    yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

        try:
            generation_time = rag_logger.end_timer("llm_generation", log_result=False)
        except Exception:
            generation_time = 0.0

        # Clean the response
        ans = clean_response_text(full_answer)

        # Validate response quality (echo detection + false not-found)
        from core.response_validator import get_response_validator
        validator = get_response_validator()
        validation = validator.validate(ans, context=context, question=req.question)
        if not validation.is_valid:
            rag_logger.warning("VALIDATION", f"Response quality issues: {validation.issues}")
            # Detect false not-found: LLM says "không tìm thấy" but reranker scores are high
            top_rerank_score = max(
                (item.get("rerank_score", item.get("score", 0)) for item in ctx_items),
                default=0,
            )
            is_false_not_found = (
                validator._is_not_found_response(ans)
                and top_rerank_score > 0.9
                and len(ctx_items) > 0
            )
            should_retry = any("Echo" in issue for issue in validation.issues) or is_false_not_found
            if should_retry:
                retry_reason = "false not-found (high reranker scores)" if is_false_not_found else "echo response"
                rag_logger.warning("VALIDATION", f"Retrying due to {retry_reason}")
                # Retry LLM with explicit system instruction to prevent echo/false-not-found
                try:
                    retry_sys = (
                        "Ban la tro ly phap luat. Doc thong tin ben duoi va tra loi cau hoi. "
                        "KHONG duoc lap lai cau hoi. Chi tra loi noi dung, liet ke cac diem chinh."
                    )
                    retry_prompt = (
                        f"Thong tin:\n{context}\n\n"
                        f"Hoi: {req.question}\n\n"
                        f"Hay liet ke cac diem chinh tu thong tin tren de tra loi cau hoi."
                    )
                    retry_result = llm.create_chat_completion(
                        messages=[
                            {"role": "system", "content": retry_sys},
                            {"role": "user", "content": retry_prompt},
                        ],
                        temperature=0.05,
                        max_tokens=get_config().MAX_TOKENS,
                        top_p=get_config().TOP_P,
                        repeat_penalty=1.15,
                    )
                    retry_ans = retry_result["choices"][0]["message"]["content"].strip()
                    retry_ans = clean_response_text(retry_ans)
                    # Check retry is not echo or false not-found again
                    retry_validation = validator.validate(retry_ans, context=context, question=req.question)
                    retry_is_echo = any("Echo" in i for i in retry_validation.issues)
                    retry_is_not_found = validator._is_not_found_response(retry_ans)
                    if not retry_is_echo and not retry_is_not_found and len(retry_ans) > len(req.question) * 2:
                        rag_logger.info("VALIDATION", f"Retry succeeded: {len(retry_ans)} chars")
                        ans = retry_ans
                    else:
                        raise ValueError("Retry still invalid")
                except Exception as retry_err:
                    rag_logger.warning("VALIDATION", f"Retry failed ({retry_err}), using context extract fallback")
                    # Fallback: extract key content from top passage instead of raw dump
                    fallback_parts = []
                    fallback_sources = []
                    idx = 0
                    for item in ctx_items:
                        score = item.get("rerank_score", item.get("score", 1.0))
                        if score < 0.01:
                            continue
                        idx += 1
                        article_title = item["meta"].get("article_title", "")
                        text = item["text"]
                        # Extract bullet points and numbered items for concise fallback
                        lines = text.split("\n")
                        key_lines = []
                        for line in lines:
                            stripped = line.strip()
                            if not stripped:
                                continue
                            # Keep article headers, bullet points, and numbered items
                            if (stripped.startswith(("•", "-", "*"))
                                    or (len(stripped) > 1 and stripped[0].isdigit() and stripped[1] in ".)")
                                    or stripped.startswith("Điều")
                                    or ":" in stripped[:40]):
                                key_lines.append(stripped)
                        # Use extracted key lines, or first 500 chars if no structure found
                        if key_lines:
                            excerpt = "\n".join(key_lines[:10])
                        else:
                            excerpt = text[:500] + ("..." if len(text) > 500 else "")
                        header = f"**{article_title}** [{idx}]" if article_title else f"[{idx}]"
                        fallback_parts.append(f"{header}\n{excerpt}")
                        fallback_sources.append(f"[{idx}] {nice_title(item['meta']['source'])}")
                    if fallback_parts:
                        ans = "Theo tài liệu:\n\n" + "\n\n".join(fallback_parts) + "\n\n**Nguồn:**\n" + "\n".join(fallback_sources)
        total_time = time.perf_counter() - request_start_time
        tokens_per_second = tokens_count / generation_time if generation_time > 0 else 0

        # Phase 5: Track TTFT metric
        if time_to_first_token is not None:
            rag_logger.track_metric("time_to_first_token", time_to_first_token, "performance")

        # End performance tracking sessions
        model_tracker.end_session(
            emb_session_id,
            {
                "retrieval_time": retrieval_time,
                "context_length": len(context),
                "chunks_retrieved": len(ctx_items),
            },
        )

        model_tracker.end_session(
            llm_session_id,
            {
                "tokens_generated": tokens_count,
                "tokens_per_second": tokens_per_second,
                "answer_length": len(ans),
                "context_utilization": len(context) / 8000,
                "time_to_first_token": time_to_first_token or 0,
            },
        )

        # Create citations
        cites = []
        for i, s in enumerate(ctx_items):
            source_path = s["meta"]["source"]
            title = nice_title(source_path)
            article = s["meta"].get("article", "")

            citation = {
                "source": source_path,
                "title": title,
                "article": article,
                "citation_number": i + 1,
            }
            cites.append(citation)

        # Debug logging
        rag_debugger.breakpoint(
            "llm_generation",
            session_id=debug_session_id,
            prompt_length=len(user_prompt),
            context_length=len(context),
            generation_time=generation_time,
            tokens_used=tokens_count,
            tokens_per_second=tokens_per_second,
            answer_length=len(ans),
            llm_model=req.llm_model or current_llm_path,
            temperature=get_config().TEMPERATURE,
            max_tokens=get_config().MAX_TOKENS,
            time_to_first_token=time_to_first_token or 0,
            answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
        )

        rag_debugger.breakpoint(
            "response_complete",
            session_id=debug_session_id,
            answer=ans,
            answer_length=len(ans),
            citations_count=len(cites),
            total_time=total_time,
            generation_time=generation_time,
            retrieval_time=retrieval_time,
            tokens_used=tokens_count,
            tokens_per_second=tokens_per_second,
            context_length=len(context),
            context_passages_count=len(ctx_items),
            llm_model_used=req.llm_model or current_llm_path,
            emb_model_used=req.emb_model or current_emb_path,
            reranker_used=req.use_reranker,
            hybrid_search_used=req.use_hybrid,
            multi_hop_used=req.multi_hop,
            kb_used=req.kb,
            response_mode="rag_streaming",
        )

        # Log generation results
        rag_logger.llm_generation(
            f"Streaming generation completed - tokens={tokens_count}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
        )

        # Track metrics
        rag_logger.track_metric("generation_time", generation_time, "performance")
        rag_logger.track_metric("total_request_time", total_time, "performance")
        rag_logger.track_metric("tokens_used", tokens_count, "usage")
        rag_logger.track_metric("context_length", len(context), "usage")
        rag_logger.track_metric("citations_count", len(cites), "usage")
        rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

        # Yield final response with complete data
        final_data = {
            "type": "complete",
            "data": {
                "answer": ans,
                "citations": cites,
                "mode": "rag_streaming",
                "kb": req.kb,
                "metrics": {
                    "total_time": total_time,
                    "generation_time": generation_time,
                    "retrieval_time": retrieval_time,
                    "tokens_used": tokens_count,
                    "tokens_per_second": tokens_per_second,
                    "context_length": len(context),
                    "citations_count": len(cites),
                },
            },
        }

        # Save exchange to conversation memory if session exists
        if conversation_session:
            conversation_session.add_exchange(req.question, ans)
            final_data["data"]["session_id"] = conversation_session.session_id

        # Add debug info if requested
        if hasattr(req, "include_debug") and req.include_debug:
            debug_summary = rag_debugger.end_session(debug_session_id)
            final_data["data"]["debug"] = {
                "session_id": debug_session_id,
                "summary": debug_summary.summary if debug_summary else None,
            }
        else:
            rag_debugger.end_session(debug_session_id)

        yield f"data: {json.dumps(final_data, ensure_ascii=False)}\n\n"

    except Exception as e:
        # Handle errors in streaming
        rag_logger.error("STREAMING", f"Error in streaming response: {e}")
        error_data = {
            "type": "error",
            "data": {"error": str(e), "session_id": debug_session_id},
        }
        yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"


@router.post("/ask/stream")
def api_ask_stream(req: AskReq):
    """Streaming RAG query endpoint with real-time LLM generation"""
    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger
    model_tracker = state.model_tracker
    current_llm_path = state.current_llm_path
    current_emb_path = state.current_emb_path
    normalize_text = state.normalize_text
    filter_context_by_query_intent = state.filter_context_by_query_intent
    format_context = state.format_context
    hybrid_pool = state.hybrid_pool

    # Start debug session
    debug_session_id = rag_debugger.start_session()

    try:
        request_start_time = time.perf_counter()
        rag_logger.start_timer("total_request")

        # Log request info
        rag_logger.info(
            "ASK_STREAM",
            f"Streaming request - kb={req.kb} top_k={req.top_k} hybrid={req.use_hybrid} reranker={req.use_reranker} multi_hop={req.multi_hop}",
        )
        rag_logger.info(
            "ASK_STREAM",
            f"Models - llm={req.llm_model or current_llm_path} emb={req.emb_model or current_emb_path}",
        )

        # Debug breakpoint
        rag_debugger.breakpoint(
            "request_start",
            session_id=debug_session_id,
            question=req.question,
            kb=req.kb,
            top_k=req.top_k,
            use_hybrid=req.use_hybrid,
            use_reranker=req.use_reranker,
            multi_hop=req.multi_hop,
            llm_model=req.llm_model or current_llm_path,
            emb_model=req.emb_model or current_emb_path,
            request_timestamp=datetime.now().isoformat(),
            force_vietnamese=getattr(req, "force_vietnamese", False),
            include_debug=getattr(req, "include_debug", False),
            streaming=True,
        )

        # Load models
        rag_logger.start_timer("model_loading")
        emb_model = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
        rag_logger.end_timer("model_loading", log_result=False)

        # Get model IDs for performance tracking
        emb_model_info = ModelInfo(
            name=Path(current_emb_path).name,
            path=current_emb_path,
            type="embedding",
            size_bytes=0,
        )
        emb_model_id = model_tracker.register_model(emb_model_info)

        # Start embedding performance session
        emb_session_id = model_tracker.start_session(
            emb_model_id,
            "inference",
            {
                "question_length": len(req.question),
                "kb": req.kb,
                "top_k": req.top_k,
                "streaming": True,
            },
        )

        q_norm = normalize_text(req.question)
        canon = state.try_canonical_answer(q_norm, emb_model)
        if canon:
            # For canonical answers, return immediately without streaming
            model_tracker.end_session(emb_session_id)
            total_time = rag_logger.end_timer("total_request", log_result=False)
            rag_logger.info(
                "ASK_STREAM", f"Served from canonical QA - total_time={total_time:.3f}s"
            )

            def canonical_generator():
                data = {
                    "type": "complete",
                    "data": {
                        "answer": canon,
                        "citations": [],
                        "mode": "canonical",
                        "kb": req.kb,
                        "metrics": {
                            "total_time": total_time,
                            "generation_time": 0,
                            "retrieval_time": 0,
                            "tokens_used": 0,
                            "tokens_per_second": 0,
                            "context_length": 0,
                            "citations_count": 0,
                        },
                    },
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            rag_debugger.end_session(debug_session_id)
            return StreamingResponse(
                canonical_generator(),
                media_type="text/plain",
                headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
            )

        # Load LLM and continue with normal RAG pipeline
        llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
        index, chunks, bm25 = state.get_index(req.kb)

        # Get LLM model ID for performance tracking
        llm_model_info = ModelInfo(
            name=Path(current_llm_path).stem,
            path=current_llm_path,
            type="llm",
            size_bytes=0,
        )
        llm_model_id = model_tracker.register_model(llm_model_info)

        # Start LLM performance session
        llm_session_id = model_tracker.start_session(
            llm_model_id,
            "generation",
            {
                "question_length": len(q_norm),
                "max_tokens": 1200,
                "temperature": 0.1,
                "streaming": True,
            },
        )

        q = q_norm

        # Retrieval phase
        rag_logger.start_timer("retrieval_phase")
        if req.multi_hop:
            ctx_items = state.multi_hop_context(
                q, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
            )
            rag_logger.retrieval_performance(
                f"Multi-hop retrieval completed - items={len(ctx_items)}"
            )
        else:
            # Fetch more candidates to allow for filtering
            # Phase 3: Use config for max candidates
            config = get_config()
            fetch_top_k = min(req.top_k * 2, config.RERANKER_MAX_CANDIDATES)

            ctx_items = state.hybrid_search(
                q,
                index,
                bm25,
                chunks,
                emb_model,
                top_k=fetch_top_k,
                pool=hybrid_pool,
                session_id=debug_session_id,
            )
            if req.use_reranker:
                ctx_items = state.rerank_passages(
                    q, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
                )
                ctx_items = state.reorder_context(ctx_items)
            rag_logger.retrieval_performance(
                f"Standard retrieval completed - items={len(ctx_items)} (fetched {fetch_top_k} for filtering)"
            )

        retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

        # Filter context by query intent
        filtered_ctx_items, filter_warnings = filter_context_by_query_intent(
            q_norm, ctx_items
        )
        if filter_warnings:
            for warning in filter_warnings:
                rag_logger.info("CONTEXT_FILTER", warning)
            ctx_items = filtered_ctx_items[: req.top_k]
            rag_logger.info(
                "CONTEXT_FILTER",
                f"After filter: {len(ctx_items)} items (requested top_k={req.top_k})",
            )
        else:
            ctx_items = ctx_items[: req.top_k]

        # Context formatting
        rag_logger.start_timer("context_formatting")
        context = format_context(ctx_items)
        format_time = rag_logger.end_timer("context_formatting", log_result=False)

        # System prompt and user prompt preparation using templates
        prompt_manager = get_prompt_manager()

        # Get conversation memory and history if session_id provided
        conv_manager = get_conversation_manager()
        session = conv_manager.get_or_create_session(req.session_id) if req.session_id else None
        history = session.get_context(max_turns=5) if session else ""

        # Select template (same logic as non-streaming for consistency)
        strict_mode = getattr(req, "strict_mode", False) or state.strict_mode
        if history:
            template_name = "qa_with_history"
        elif getattr(req, "force_vietnamese", False):
            template_name = "qa_force_vietnamese"
        elif strict_mode:
            template_name = "qa_strict"
        else:
            template_name = "qa_default"

        template = prompt_manager.get_template(template_name)

        # Build tail and render kwargs
        tail = (
            "- Nếu không tìm thấy thông tin: trả lời \"Không tìm thấy trong tài liệu hiện có.\"\n- KHÔNG thêm câu kết thừa như \"cần kiểm chứng thêm\", \"tùy thuộc vào...\", \"nếu thông tin còn thiếu...\"."
            if not strict_mode
            else '- Nếu thiếu ngữ cảnh: nêu rõ "không đủ căn cứ".'
        )
        render_kwargs = {"context": context, "question": q}
        if history:
            render_kwargs["history"] = history
        else:
            render_kwargs["tail"] = tail

        rendered = template.render(**render_kwargs)

        # Merge base system prompt (v6 with source filtering rules) WITH template system prompt
        # Base prompt has general rules, template prompt has format-specific instructions
        base_sys = state.system_prompt if hasattr(state, "system_prompt") and state.system_prompt else ""
        template_sys = rendered["system"]
        sys = f"{base_sys}\n\n{template_sys}" if base_sys and template_sys else (base_sys or template_sys)
        user_prompt = rendered["user"]

        rag_logger.info(
            "ASK_STREAM",
            f"Context prepared - length={len(context)} chars, format_time={format_time:.3f}s",
        )

        # Create streaming response
        return StreamingResponse(
            create_streaming_response_generator(
                req=req,
                debug_session_id=debug_session_id,
                emb_model=emb_model,
                llm=llm,
                index=index,
                chunks=chunks,
                bm25=bm25,
                ctx_items=ctx_items,
                context=context,
                sys=sys,
                user_prompt=user_prompt,
                q=q,
                retrieval_time=retrieval_time,
                emb_session_id=emb_session_id,
                llm_session_id=llm_session_id,
                request_start_time=request_start_time,
                conversation_session=session,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Cache-Control",
            },
        )

    except Exception as e:
        error_msg = str(e)
        rag_logger.error("ASK_STREAM", f"Streaming request failed: {error_msg}")
        rag_debugger.end_session(debug_session_id)

        def error_generator():
            data = {
                "type": "error",
                "data": {"error": error_msg, "session_id": debug_session_id},
            }
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            error_generator(),
            media_type="text/plain",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )


@router.post("/ask")
def api_ask(req: AskReq):
    """Main RAG query endpoint - retrieval, context formatting, and LLM generation"""
    state = get_app_state()
    rag_logger = state.rag_logger
    rag_debugger = state.rag_debugger
    model_tracker = state.model_tracker
    current_llm_path = state.current_llm_path
    current_emb_path = state.current_emb_path
    normalize_text = state.normalize_text
    clean_response_text = state.clean_response_text
    nice_title = state.nice_title
    filter_context_by_query_intent = state.filter_context_by_query_intent
    format_context = state.format_context
    strict_mode = state.strict_mode
    hybrid_pool = state.hybrid_pool

    # Start debug session
    debug_session_id = rag_debugger.start_session()

    rag_logger.start_timer("total_request")
    request_start_time = time.perf_counter()

    # Cache lookup - check before full RAG pipeline
    try:
        cache = get_cache(embedding_model=state.get_emb())
        kb_version = state.get_kb_version(req.kb)
        cached_response, cache_type = cache.get(
            query=req.question,
            kb=req.kb,
            kb_version=kb_version
        )

        if cached_response:
            total_time = time.perf_counter() - request_start_time
            rag_logger.info("CACHE", f"Cache HIT ({cache_type}) - query: {req.question[:50]}...")
            rag_debugger.end_session(debug_session_id)
            # Add cache metadata to response
            cached_response = cached_response.copy()
            cached_response["cache_hit"] = cache_type
            cached_response["metrics"] = {
                "total_time": total_time,
                "cache_type": cache_type,
            }
            return cached_response

        rag_logger.info("CACHE", f"Cache MISS - query: {req.question[:50]}...")
    except Exception as e:
        rag_logger.warning("CACHE", f"Cache lookup failed: {e}")

    # Log request info
    rag_logger.info(
        "ASK",
        f"Request - kb={req.kb} top_k={req.top_k} hybrid={req.use_hybrid} reranker={req.use_reranker} multi_hop={req.multi_hop}",
    )
    rag_logger.info(
        "ASK",
        f"Models - llm={req.llm_model or current_llm_path} emb={req.emb_model or current_emb_path}",
    )
    rag_logger.step_debugging(
        f"Raw question: '{req.question}' | debug_session={debug_session_id}"
    )

    # Debug: Log request initialization with metadata
    rag_debugger.breakpoint(
        "request_start",
        session_id=debug_session_id,
        question=req.question,
        kb=req.kb,
        top_k=req.top_k,
        use_hybrid=req.use_hybrid,
        use_reranker=req.use_reranker,
        multi_hop=req.multi_hop,
        llm_model=req.llm_model or current_llm_path,
        emb_model=req.emb_model or current_emb_path,
        request_timestamp=datetime.now().isoformat(),
        force_vietnamese=getattr(req, "force_vietnamese", False),
        include_debug=getattr(req, "include_debug", False),
    )

    # Load models with optional custom paths
    rag_logger.start_timer("model_loading")
    emb_model = state.get_emb(req.emb_model) if req.emb_model else state.get_emb()
    rag_logger.end_timer("model_loading", log_result=False)

    # Get model IDs for performance tracking
    emb_model_info = ModelInfo(
        name=Path(current_emb_path).name,
        path=current_emb_path,
        type="embedding",
        size_bytes=0,
    )
    emb_model_id = model_tracker.register_model(emb_model_info)

    # Start embedding performance session
    emb_session_id = model_tracker.start_session(
        emb_model_id,
        "inference",
        {"question_length": len(req.question), "kb": req.kb, "top_k": req.top_k},
    )

    q_norm = normalize_text(req.question)
    canon = state.try_canonical_answer(q_norm, emb_model)
    if canon:
        model_tracker.end_session(emb_session_id)
        total_time = rag_logger.end_timer("total_request", log_result=False)
        rag_logger.info(
            "ASK", f"Served from canonical QA - total_time={total_time:.3f}s"
        )
        rag_logger.track_metric("canonical_answers", 1, "usage")

        # Debug: Canonical answer served
        rag_debugger.breakpoint(
            "canonical_answer",
            session_id=debug_session_id,
            answer=canon,
            total_time=total_time,
        )

        rag_debugger.end_session(debug_session_id)
        return {"answer": canon, "citations": [], "mode": "canonical"}

    llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
    index, chunks, bm25 = state.get_index(req.kb)

    # Get LLM model ID for performance tracking
    llm_model_info = ModelInfo(
        name=Path(current_llm_path).stem,
        path=current_llm_path,
        type="llm",
        size_bytes=Path(current_llm_path).stat().st_size
        if Path(current_llm_path).exists()
        else 0,
    )
    llm_model_id = model_tracker.register_model(llm_model_info)

    q = q_norm

    # Retrieval phase
    rag_logger.start_timer("retrieval_phase")
    if req.multi_hop:
        ctx_items = state.multi_hop_context(
            q, req.kb, emb_model, llm, top_k=req.top_k, session_id=debug_session_id
        )
        rag_logger.retrieval_performance(
            f"Multi-hop retrieval completed - items={len(ctx_items)}"
        )
    else:
        # Fetch more candidates to allow for filtering
        # Use config for max candidates (consistent with streaming endpoint)
        config = get_config()
        fetch_top_k = min(req.top_k * 2, config.RERANKER_MAX_CANDIDATES)

        ctx_items = state.hybrid_search(
            q,
            index,
            bm25,
            chunks,
            emb_model,
            top_k=fetch_top_k,
            pool=hybrid_pool,
            session_id=debug_session_id,
        )
        if req.use_reranker:
            ctx_items = state.rerank_passages(
                q, ctx_items, top_k=fetch_top_k, session_id=debug_session_id
            )
            ctx_items = state.reorder_context(ctx_items)
        rag_logger.retrieval_performance(
            f"Standard retrieval completed - items={len(ctx_items)} (fetched {fetch_top_k} for filtering)"
        )

    retrieval_time = rag_logger.end_timer("retrieval_phase", log_result=False)

    # Filter context by query intent
    filtered_ctx_items, filter_warnings = filter_context_by_query_intent(
        q_norm, ctx_items
    )
    if filter_warnings:
        for warning in filter_warnings:
            rag_logger.info("CONTEXT_FILTER", warning)
        ctx_items = filtered_ctx_items[: req.top_k]
        rag_logger.info(
            "CONTEXT_FILTER",
            f"After filter: {len(ctx_items)} items (requested top_k={req.top_k})",
        )
    else:
        ctx_items = ctx_items[: req.top_k]

    # Context formatting
    rag_logger.start_timer("context_formatting")
    context = format_context(ctx_items)
    format_time = rag_logger.end_timer("context_formatting", log_result=False)

    # Debug: Context formatting
    rag_debugger.breakpoint(
        "context_formatting",
        session_id=debug_session_id,
        raw_passages_count=len(ctx_items),
        formatted_context_length=len(context),
        formatting_time=format_time,
        context_preview=context[:500] + "..." if len(context) > 500 else context,
        passages_sources=[
            item["meta"].get("source", "unknown") for item in ctx_items[:5]
        ],
    )

    rag_logger.info(
        "ASK",
        f"Context prepared - length={len(context)} chars, format_time={format_time:.3f}s",
    )
    rag_logger.step_debugging(f"Formatted context:\n{context}")

    # End embedding session with retrieval metrics
    model_tracker.end_session(
        emb_session_id,
        {
            "retrieval_time": retrieval_time,
            "context_length": len(context),
            "chunks_retrieved": len(ctx_items),
        },
    )

    # Use prompt templates for system and user prompts
    prompt_manager = get_prompt_manager()

    # Get conversation memory and history if session_id provided
    conv_manager = get_conversation_manager()
    session = conv_manager.get_or_create_session(req.session_id) if req.session_id else None
    history = session.get_context(max_turns=5) if session else ""

    # Select template based on request options and history
    if history:
        template_name = "qa_with_history"
    elif req.force_vietnamese:
        template_name = "qa_force_vietnamese"
    elif strict_mode:
        template_name = "qa_strict"
    else:
        template_name = "qa_default"

    template = prompt_manager.get_template(template_name)

    # Build tail based on strict mode
    tail = (
        "- Nếu không tìm thấy thông tin: trả lời \"Không tìm thấy trong tài liệu hiện có.\"\n- KHÔNG thêm câu kết thừa như \"cần kiểm chứng thêm\", \"tùy thuộc vào...\", \"nếu thông tin còn thiếu...\"."
        if not strict_mode
        else '- Nếu thiếu ngữ cảnh: nêu rõ "không đủ căn cứ".'
    )

    # Render template with history if available
    render_kwargs = {"context": context, "question": q}
    if history:
        render_kwargs["history"] = history
    else:
        render_kwargs["tail"] = tail

    rendered = template.render(**render_kwargs)

    # Merge base system prompt (v6 with source filtering rules) WITH template system prompt
    # Base prompt has general rules, template prompt has format-specific instructions
    base_sys = state.system_prompt if hasattr(state, "system_prompt") and state.system_prompt else ""
    template_sys = rendered["system"]
    sys = f"{base_sys}\n\n{template_sys}" if base_sys and template_sys else (base_sys or template_sys)
    user_prompt = rendered["user"]

    # Log prompts for debugging
    rag_logger.step_debugging(f"System prompt:\n{sys}")
    rag_logger.step_debugging(f"User prompt:\n{user_prompt}")

    # Start LLM performance tracking session
    llm_session_id = model_tracker.start_session(
        llm_model_id,
        "generation",
        {
            "question_length": len(q),
            "context_length": len(context),
            "max_tokens": 1500,
            "temperature": 0.1,
        },
    )

    # LLM generation phase
    rag_logger.start_timer("llm_generation")
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": sys},
            {"role": "user", "content": user_prompt},
        ],
        temperature=get_config().TEMPERATURE,
        max_tokens=get_config().MAX_TOKENS,
        top_p=get_config().TOP_P,
        repeat_penalty=get_config().REPEAT_PENALTY,
        stream=False,
    )
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)

    raw_ans = out["choices"][0]["message"]["content"] or ""  # type: ignore

    # Clean response text
    ans = clean_response_text(raw_ans)

    total_time = rag_logger.end_timer("total_request", log_result=False)

    # Calculate tokens per second if available
    tokens_used = out.get("usage", {}).get("total_tokens", 0)  # type: ignore
    tokens_per_second = (
        tokens_used / generation_time
        if generation_time > 0 and isinstance(tokens_used, (int, float))
        else 0
    )

    # End LLM performance tracking with detailed metrics
    model_tracker.end_session(
        llm_session_id,
        {
            "tokens_generated": tokens_used,
            "tokens_per_second": tokens_per_second,
            "answer_length": len(ans),
            "context_utilization": len(context) / 8000,
        },
    )

    # Debug: LLM generation
    rag_debugger.breakpoint(
        "llm_generation",
        session_id=debug_session_id,
        prompt_length=len(user_prompt),
        context_length=len(context),
        generation_time=generation_time,
        tokens_used=tokens_used,
        tokens_per_second=tokens_per_second,
        answer_length=len(ans) if ans else 0,
        llm_model=req.llm_model or current_llm_path,
        temperature=get_config().TEMPERATURE,
        max_tokens=get_config().MAX_TOKENS,
        answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
    )

    # Log generation results
    rag_logger.llm_generation(
        f"Generation completed - tokens={tokens_used}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
    )
    rag_logger.step_debugging(f"Generated answer:\n{ans}")

    # Track comprehensive metrics
    rag_logger.track_metric("generation_time", generation_time, "performance")
    rag_logger.track_metric("total_request_time", total_time, "performance")
    rag_logger.track_metric(
        "tokens_used",
        tokens_used if isinstance(tokens_used, (int, float)) else 0,
        "usage",
    )
    rag_logger.track_metric("context_length", len(context), "usage")
    rag_logger.track_metric("citations_count", len(ctx_items), "usage")
    rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

    # System resource tracking
    system_info = rag_logger.get_system_info()
    rag_logger.track_metric("cpu_usage", system_info.get("cpu_percent", 0), "system")
    rag_logger.track_metric(
        "memory_usage", system_info.get("memory_percent", 0), "system"
    )

    # Create citations in exact order of ctx_items to match citation numbers in context
    cites = []
    for i, s in enumerate(ctx_items):
        source_path = s["meta"]["source"]
        title = nice_title(source_path)
        article = s["meta"].get("article", "")

        # Extract article from text if not in metadata
        if not article:
            text = s.get("text", "")
            # Find pattern "Điều X" or "Điều X. Title"
            match = re.search(r"Điều\s+(\d+)(?:\.\s*([^\.]{0,50}))?", text)
            if match:
                dieu_num = match.group(1)
                dieu_title = match.group(2).strip() if match.group(2) else ""
                article = f"Điều {dieu_num}" + (f". {dieu_title}" if dieu_title else "")

        citation = {
            "source": source_path,
            "title": title,
            "article": article,
            "citation_number": i + 1,
        }
        cites.append(citation)

    # Debug logging for citation mapping
    rag_logger.info(
        "CITATIONS",
        f"Created {len(cites)} citations for {len(ctx_items)} context items",
    )
    for i, cite in enumerate(cites[:5]):
        rag_logger.debug(
            "CITATION_MAP",
            f"[{i + 1}] -> {cite['title']} (article: {cite.get('article', 'N/A')})",
        )

    # Debug: Final response with metrics
    rag_debugger.breakpoint(
        "response_complete",
        session_id=debug_session_id,
        answer=ans,
        answer_length=len(ans) if ans else 0,
        citations_count=len(cites),
        citations_data=[
            {
                "source": cite.get("source", ""),
                "title": cite.get("title", ""),
                "article": cite.get("article", ""),
            }
            for cite in cites[:5]
        ],
        total_time=total_time,
        generation_time=generation_time,
        retrieval_time=retrieval_time,
        tokens_used=tokens_used,
        tokens_per_second=tokens_per_second,
        context_length=len(context),
        context_passages_count=len(ctx_items),
        llm_model_used=req.llm_model or current_llm_path,
        emb_model_used=req.emb_model or current_emb_path,
        reranker_used=req.use_reranker,
        hybrid_search_used=req.use_hybrid,
        multi_hop_used=req.multi_hop,
        kb_used=req.kb,
        response_mode="rag",
    )

    # End debug session
    debug_summary = rag_debugger.end_session(debug_session_id)

    # Save exchange to conversation memory if session exists
    if session:
        session.add_exchange(req.question, ans)

    response = {"answer": ans, "citations": cites, "mode": "rag", "kb": req.kb}

    # Add intent classification to response (Phase 4: Semantic Router)
    try:
        classifier = get_intent_classifier()
        classification = classifier.classify(req.question)
        response["intent"] = {
            "name": classification.intent,
            "confidence": classification.confidence,
            "matched_keywords": classification.matched_keywords,
            "pipeline": classification.pipeline,
        }
    except Exception as e:
        rag_logger.warning("INTENT", f"Intent classification failed: {e}")

    # Add session_id to response for frontend tracking
    if session:
        response["session_id"] = session.session_id

    # Add debug info if requested
    if hasattr(req, "include_debug") and req.include_debug:
        response["debug"] = {
            "session_id": debug_session_id,
            "summary": debug_summary.summary if debug_summary else None,
        }

    # Cache the response
    try:
        cache = get_cache()
        kb_version = state.get_kb_version(req.kb)
        cache.put(
            query=req.question,
            response=response.copy(),  # Don't cache debug info
            kb=req.kb,
            kb_version=kb_version
        )
    except Exception as e:
        rag_logger.warning("CACHE", f"Failed to cache response: {e}")

    return response


# ==================== Session Management Endpoints ====================


class ClearHistoryRequest(BaseModel):
    """Request model for clearing conversation history."""
    session_id: str = Field(..., description="Session ID to clear history for")


class SessionInfoResponse(BaseModel):
    """Response model for session information."""
    session_id: str
    created_at: float
    last_active: float
    message_count: int
    history_preview: Optional[str] = None


@router.post("/ask/clear-history")
def clear_conversation_history(req: ClearHistoryRequest):
    """Clear conversation history for a session while keeping the session active."""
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
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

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
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    return {"success": True, "session_id": session_id, "message": "Session deleted"}


@router.get("/ask/sessions/stats")
def get_sessions_stats():
    """Get conversation manager statistics."""
    conv_manager = get_conversation_manager()
    return conv_manager.get_stats()


# ==================== Intent Classification Endpoints (Phase 4) ====================


class ClassifyRequest(BaseModel):
    """Request model for intent classification."""
    question: str = Field(..., min_length=1, max_length=10000, description="Query to classify")


@router.post("/ask/classify")
def classify_intent(req: ClassifyRequest):
    """
    Classify query intent without executing RAG pipeline.

    Returns intent classification result with:
    - intent: The detected intent name (legal, technical, comparison, definition, general)
    - confidence: Confidence score (0-1)
    - matched_keywords: Keywords that matched
    - pipeline: Recommended pipeline
    - search_config: Optimized search parameters for this intent
    """
    try:
        classifier = get_intent_classifier()
        result = classifier.classify(req.question)

        return {
            "success": True,
            "question": req.question,
            "classification": {
                "intent": result.intent,
                "confidence": result.confidence,
                "matched_keywords": result.matched_keywords,
                "pipeline": result.pipeline,
                "prompt_template": result.prompt_template,
                "search_config": result.search_config,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Classification failed: {str(e)}")


@router.get("/ask/intents")
def list_intents():
    """List all available intents with their descriptions."""
    try:
        classifier = get_intent_classifier()
        return {
            "success": True,
            "intents": classifier.list_intents(),
            "default_intent": classifier.default_intent,
            "confidence_threshold": classifier.confidence_threshold,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list intents: {str(e)}")


@router.post("/ask/intents/reload")
def reload_intents():
    """Reload intent configuration from disk (hot-reload)."""
    try:
        classifier = get_intent_classifier()
        classifier.reload()
        return {
            "success": True,
            "message": "Intents reloaded",
            "intents": classifier.list_intents(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload intents: {str(e)}")
