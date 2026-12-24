"""
SSE streaming response handler for /ask/stream endpoint.
"""

import asyncio
import json
import re
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Dict, Iterator, List, Optional

from fastapi import Request

from core.config_values import get_config
from core.output_safety import sanitize_answer
from core.text_processing import normalize_streaming_answer_text
from core.prompt_safety import escape_user_query
from core.response_validator import validate_response_with_feedback
from .ask_pipeline import (
    _public_query_expansion_metadata,
    _public_retrieval_retry_metadata,
)
from .state import get_app_state


def _model_basename(path: Optional[str]) -> Optional[str]:
    return Path(path).name if path else path


def _inference_lock_ctx():
    try:
        from core.model_initializer import get_llm_inference_lock

        lock = get_llm_inference_lock()
        return lock if lock is not None else nullcontext()
    except Exception:
        return nullcontext()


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


def _collect_context_article_evidence(ctx_items: List[Dict]) -> List[str]:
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


_TAG_START_RE = re.compile(r"<(?:[a-zA-Z/!]|$)")
_BLOCK_OPEN_RE = re.compile(r"^<(script|style)\b", re.IGNORECASE)
_SELF_CLOSING_BLOCK_RE = re.compile(r"^<(?:script|style)\b[^>]*/>", re.IGNORECASE)


class _StreamingSanitizer:
    """Tag-aware streaming wrapper around ``sanitize_answer()``.

    Emits plain text without ``<[a-zA-Z/!]`` directly (preserving expressions
    like ``x < 5`` or ``data: value``), while buffering HTML tags and
    ``<script>``/``<style>`` blocks across chunk boundaries.
    """

    def __init__(self) -> None:
        self._buf = ""

    def feed(self, text: str) -> str:
        if not text:
            return ""
        self._buf += text
        out: List[str] = []

        while self._buf:
            m = _TAG_START_RE.search(self._buf)
            if m is None:
                out.append(self._buf)
                self._buf = ""
                break

            if m.start() > 0:
                out.append(self._buf[: m.start()])
                self._buf = self._buf[m.start() :]

            if self._buf == "<":
                break

            block_m = _BLOCK_OPEN_RE.match(self._buf)
            if block_m is not None:
                tag = block_m.group(1).lower()
                close_m = re.search(rf"</{tag}\s*>", self._buf, re.IGNORECASE)
                if close_m is not None:
                    segment = self._buf[: close_m.end()]
                    self._buf = self._buf[close_m.end() :]
                    out.append(sanitize_answer(segment))
                    continue
                sc_m = _SELF_CLOSING_BLOCK_RE.match(self._buf)
                if sc_m is not None:
                    segment = self._buf[: sc_m.end()]
                    self._buf = self._buf[sc_m.end() :]
                    out.append(sanitize_answer(segment))
                    continue
                break

            gt_idx = self._buf.find(">")
            if gt_idx == -1:
                break

            segment = self._buf[: gt_idx + 1]
            self._buf = self._buf[gt_idx + 1 :]
            out.append(sanitize_answer(segment))

        return "".join(out)

    def flush(self) -> str:
        if not self._buf:
            return ""
        rem = self._buf
        self._buf = ""
        return sanitize_answer(rem)


def create_streaming_response_generator(
    req,
    pipe_cfg: Dict,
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
    cache_put_callback=None,
) -> Iterator[str]:
    """Generator for streaming LLM response, yields JSON-encoded SSE chunks.

    Yields initial metadata immediately before LLM starts for reduced perceived latency.
    Tracks time to first token (TTFT) for performance monitoring.
    """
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

        # Yield initial metadata immediately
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
                    "llm": _model_basename(req.llm_model or current_llm_path),
                    "embedding": _model_basename(req.emb_model or current_emb_path),
                },
            },
        }
        yield f"data: {json.dumps(initial_data, ensure_ascii=False)}\n\n"
        rag_logger.info("STREAMING", f"Yielded initial metadata in {(time.perf_counter() - metadata_start)*1000:.1f}ms")

        # Start LLM generation
        rag_logger.start_timer("llm_generation")
        rag_logger.info("STREAMING", "Starting LLM generation")

        llm_start_time = time.perf_counter()
        time_to_first_token = None

        # Get model-specific generation params
        gen_params = get_config().get_generation_params(
            req.llm_model or current_llm_path or ""
        )
        max_tokens = min(gen_params["max_tokens"], pipe_cfg.get("max_tokens", gen_params["max_tokens"]))

        chat_kwargs = {
            "messages": [
                {"role": "system", "content": sys},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": gen_params["temperature"],
            "max_tokens": max_tokens,
            "top_p": gen_params.get("top_p", get_config().TOP_P),
            "repeat_penalty": gen_params.get("repeat_penalty", get_config().REPEAT_PENALTY),
            "stream": True,
        }
        # top_k chi them khi co gia tri (llama-cpp-python ho tro top_k)
        if "top_k" in gen_params:
            chat_kwargs["top_k"] = gen_params["top_k"]

        full_answer = ""
        tokens_count = 0
        is_thinking = False
        buffer = ""
        streaming_sanitizer = _StreamingSanitizer()

        def emit_sanitized_chunk(safe_content: str):
            nonlocal tokens_count
            if not safe_content:
                return None
            tokens_count += 1
            chunk_data = {
                "type": "content",
                "data": {
                    "content": safe_content,
                    "tokens_so_far": tokens_count,
                },
            }
            if tokens_count == 1:
                chunk_data["data"]["time_to_first_token"] = time_to_first_token
            return f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

        def stream_content(content: str):
            return emit_sanitized_chunk(streaming_sanitizer.feed(content))

        with _inference_lock_ctx():
            stream = llm.create_chat_completion(**chat_kwargs)

            for chunk in stream:
                if chunk and "choices" in chunk and len(chunk["choices"]) > 0:
                    delta = chunk["choices"][0].get("delta", {})
                    content = delta.get("content", "")

                    if content:
                        if time_to_first_token is None:
                            time_to_first_token = time.perf_counter() - llm_start_time
                            rag_logger.info("STREAMING", f"Time to first token: {time_to_first_token*1000:.1f}ms")

                        full_answer += content
                        buffer += content

                        while buffer:
                            if not is_thinking:
                                think_idx = buffer.find("<think>")
                                if think_idx != -1:
                                    if think_idx > 0:
                                        chunk_data = stream_content(buffer[:think_idx])
                                        if chunk_data:
                                            yield chunk_data

                                    is_thinking = True
                                    buffer = buffer[think_idx + len("<think>"):]
                                else:
                                    partial = False
                                    for i in range(1, len("<think>")):
                                        if buffer.endswith("<think>"[:i]):
                                            safe_part = buffer[:-i]
                                            if safe_part:
                                                chunk_data = stream_content(safe_part)
                                                if chunk_data:
                                                    yield chunk_data
                                            buffer = buffer[-i:]
                                            partial = True
                                            break

                                    if not partial:
                                        chunk_data = stream_content(buffer)
                                        if chunk_data:
                                            yield chunk_data
                                        buffer = ""
                                    else:
                                        break
                            else:
                                end_idx = buffer.find("</think>")
                                if end_idx != -1:
                                    is_thinking = False
                                    buffer = buffer[end_idx + len("</think>"):]
                                    if buffer.startswith("\n"):
                                        buffer = buffer[1:]
                                    if buffer.startswith("\n"):
                                        buffer = buffer[1:]
                                else:
                                    break

        if not is_thinking and buffer:
            tail_chunk = stream_content(buffer)
            if tail_chunk:
                yield tail_chunk
            buffer = ""
        flushed_chunk = emit_sanitized_chunk(streaming_sanitizer.flush())
        if flushed_chunk:
            yield flushed_chunk

        try:
            generation_time = rag_logger.end_timer("llm_generation", log_result=False)
        except Exception:
            rag_logger.debug("STREAMING", "Non-critical: failed to end llm_generation timer")
            generation_time = 0.0

        raw_stream_answer = full_answer
        ctx_articles = _collect_context_article_evidence(ctx_items)
        cleaned_answer = clean_response_text(
            raw_stream_answer,
            question=req.question,
            ctx_articles=ctx_articles,
        )
        ans, normalization_actions = normalize_streaming_answer_text(
            cleaned_answer,
            question=req.question,
            context=context,
            num_passages=len(ctx_items),
        )
        ans, validation_feedback = validate_response_with_feedback(
            ans,
            context,
            req.question,
            ctx_items,
            llm,
            get_config(),
            clean_response_text,
            nice_title,
        )
        # H9-sec — strip XSS payloads at the response boundary. Defense-in-
        # depth even if the frontend also sanitises; the server is the
        # authoritative trust boundary for stored-XSS via KB chunks.
        ans = sanitize_answer(ans)
        raw_to_clean_changed = raw_stream_answer.strip() != cleaned_answer.strip()
        clean_to_final_changed = cleaned_answer.strip() != ans.strip()

        total_time = time.perf_counter() - request_start_time
        tokens_per_second = tokens_count / generation_time if generation_time > 0 else 0

        if time_to_first_token is not None:
            rag_logger.track_metric("time_to_first_token", time_to_first_token, "performance")
            # Categorize TTFT for monitoring
            if time_to_first_token < 3:
                ttft_bucket = "fast"
            elif time_to_first_token < 8:
                ttft_bucket = "normal"
            elif time_to_first_token < 15:
                ttft_bucket = "slow"
            else:
                ttft_bucket = "critical"
            rag_logger.track_metric("ttft_bucket", ttft_bucket, "performance")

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
            article = s["meta"].get("article", "") or s["meta"].get("article_full", "")
            citation = {
                "source": source_path,
                "title": title,
                "article": article,
                "citation_number": i + 1,
            }
            cites.append(citation)

        # Debug breakpoints
        rag_debugger.breakpoint(
            "llm_generation", session_id=debug_session_id,
            prompt_length=len(user_prompt), context_length=len(context),
            generation_time=generation_time, tokens_used=tokens_count,
            tokens_per_second=tokens_per_second, answer_length=len(ans),
            llm_model=req.llm_model or current_llm_path,
            temperature=gen_params["temperature"],
            max_tokens=gen_params["max_tokens"],
            time_to_first_token=time_to_first_token or 0,
            raw_stream_answer=raw_stream_answer,
            cleaned_answer=cleaned_answer,
            final_answer=ans,
            raw_to_clean_changed=raw_to_clean_changed,
            clean_to_final_changed=clean_to_final_changed,
            normalization_actions=normalization_actions,
            answer_preview=ans[:200] + "..." if ans and len(ans) > 200 else ans,
        )
        rag_debugger.breakpoint(
            "response_complete", session_id=debug_session_id,
            answer=ans, answer_length=len(ans), citations_count=len(cites),
            total_time=total_time, generation_time=generation_time,
            retrieval_time=retrieval_time, tokens_used=tokens_count,
            tokens_per_second=tokens_per_second, context_length=len(context),
            context_passages_count=len(re.findall(r'^\[\d+\]', context, re.MULTILINE)),
            raw_stream_answer=raw_stream_answer,
            cleaned_answer=cleaned_answer,
            final_answer=ans,
            raw_to_clean_changed=raw_to_clean_changed,
            clean_to_final_changed=clean_to_final_changed,
            normalization_actions=normalization_actions,
            llm_model_used=req.llm_model or current_llm_path,
            emb_model_used=req.emb_model or current_emb_path,
            reranker_used=req.use_reranker, hybrid_search_used=req.use_hybrid,
            multi_hop_used=req.multi_hop, kb_used=req.kb,
            response_mode="rag_streaming",
        )

        # Log and track metrics
        rag_logger.llm_generation(
            f"Streaming generation completed - tokens={tokens_count}, gen_time={generation_time:.3f}s, total_time={total_time:.3f}s, tps={tokens_per_second:.1f}"
        )
        rag_logger.track_metric("generation_time", generation_time, "performance")
        rag_logger.track_metric("total_request_time", total_time, "performance")
        rag_logger.track_metric("tokens_used", tokens_count, "usage")
        rag_logger.track_metric("context_length", len(context), "usage")
        rag_logger.track_metric("citations_count", len(cites), "usage")
        rag_logger.track_metric("tokens_per_second", tokens_per_second, "performance")

        # Yield final response
        public_expansion = _public_query_expansion_metadata(
            pipe_cfg.get("query_expansion")
        )
        public_validation = _public_validation_feedback(validation_feedback)
        final_data = {
            "type": "complete",
            "data": {
                "answer": ans,
                "citations": cites,
                "mode": "rag_streaming",
                "kb": req.kb,
                "validation": public_validation,
                "retrieval_retry": _public_retrieval_retry_metadata(
                    pipe_cfg.get("retrieval_retry")
                ),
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
        if public_expansion:
            final_data["data"]["query_expansion"] = public_expansion

        if conversation_session:
            conversation_session.add_exchange(escape_user_query(req.question), ans)
            final_data["data"]["session_id"] = conversation_session.session_id

        if hasattr(req, "include_debug") and req.include_debug:
            debug_summary = rag_debugger.end_session(debug_session_id)
            final_data["data"]["debug"] = {
                "session_id": debug_session_id,
                "summary": debug_summary.summary if debug_summary else None,
                "raw_to_clean_changed": raw_to_clean_changed,
                "clean_to_final_changed": clean_to_final_changed,
                "retrieval_retry": _public_retrieval_retry_metadata(
                    pipe_cfg.get("retrieval_retry")
                ),
                "validation": _public_validation_feedback(validation_feedback),
            }
        else:
            rag_debugger.end_session(debug_session_id)

        if cache_put_callback is not None and ans:
            try:
                cache_put_callback(final_data["data"])
            except Exception as _cache_err:
                rag_logger.warning("STREAMING", f"Cache put callback failed: {_cache_err}")

        yield f"data: {json.dumps(final_data, ensure_ascii=False)}\n\n"

    except Exception as e:
        # Never stream raw exception text to the client — it can carry paths,
        # model names, and stack detail. Log the real error server-side keyed
        # by a correlation_id; hand the client only the opaque id.
        import uuid as _uuid
        correlation_id = str(_uuid.uuid4())
        rag_logger.error(
            "STREAMING",
            f"[correlation_id={correlation_id}] Error in streaming response: {e!r}",
        )
        error_data = {
            "type": "error",
            "data": {
                "error": "An internal error occurred while generating the answer.",
                "correlation_id": correlation_id,
                "session_id": debug_session_id,
            },
        }
        yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
    finally:
        if emb_session_id:
            try:
                model_tracker.end_session(emb_session_id)
            except Exception:
                pass
        if llm_session_id:
            try:
                model_tracker.end_session(llm_session_id)
            except Exception:
                pass


async def create_streaming_response_generator_async(
    request: Optional[Request],
    *args,
    **kwargs,
):
    """Async wrapper around the sync SSE generator.

    Iterates the underlying sync generator on a worker thread (so the event
    loop stays free) and polls `request.is_disconnected()` between chunks.
    When the client hangs up we stop pulling from the LLM, bounding wasted
    work — combined with the Phase 01 SSE concurrency cap this prevents an
    attacker from pinning workers via half-open streams.
    """
    state = get_app_state()
    model_tracker = state.model_tracker
    
    # Store session IDs locally at startup
    emb_session_id = kwargs.get("emb_session_id")
    llm_session_id = kwargs.get("llm_session_id")
    
    sync_gen = create_streaming_response_generator(*args, **kwargs)
    sentinel = object()

    def _next_chunk():
        try:
            return next(sync_gen)
        except StopIteration:
            return sentinel

    try:
        while True:
            if request is not None:
                try:
                    if await request.is_disconnected():
                        break
                except Exception:
                    # Best-effort disconnect probe — never let it kill the stream.
                    pass

            chunk = await asyncio.to_thread(_next_chunk)
            if chunk is sentinel:
                break
            yield chunk
    finally:
        if emb_session_id:
            try:
                model_tracker.end_session(emb_session_id)
            except Exception:
                pass
        if llm_session_id:
            try:
                model_tracker.end_session(llm_session_id)
            except Exception:
                pass

        # Actively close the sync generator to release its internal state
        try:
            sync_gen.close()
        except BaseException:
            pass

