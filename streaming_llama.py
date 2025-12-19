# -*- coding: utf-8 -*-
"""
=============================================================================
                    STREAMING LLAMA.CPP INTEGRATION
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Helper functions để tích hợp streaming với llama-cpp-python.

Phiên bản: 1.0
Ngày tạo: 19/12/2025

SỬ DỤNG:
--------
from streaming_llama import stream_rag_response, create_llama_streaming_endpoint

# Option 1: Direct streaming generator
for chunk in stream_rag_response(question, context, llm):
    print(chunk, end="", flush=True)

# Option 2: Create FastAPI endpoint
create_llama_streaming_endpoint(app, llm, retrieval_fn)
"""

import json
from datetime import datetime
from typing import Generator, Callable, Any, Optional, List

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


def create_llama_cpp_streaming_generator(
    llm,
    prompt: str,
    max_tokens: int = 512,
    temperature: float = 0.7
) -> Generator[str, None, None]:
    """
    Tạo streaming generator cho llama.cpp LLM.
    
    Args:
        llm: Llama instance từ llama-cpp-python
        prompt: Prompt đầy đủ
        max_tokens: Số tokens tối đa
        temperature: Temperature cho sampling
        
    Yields:
        SSE formatted strings
    """
    try:
        rag_logger.info("STREAMING", "Starting llama.cpp streaming generation")
        
        token_count = 0
        start_time = datetime.now()
        
        # Sử dụng streaming mode của llama-cpp
        for output in llm(
            prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True
        ):
            # llama-cpp returns dict với 'choices'
            if 'choices' in output and len(output['choices']) > 0:
                token = output['choices'][0].get('text', '')
                if token:
                    token_count += 1
                    yield f"data: {json.dumps({'token': token})}\n\n"
        
        # Completion stats
        duration = (datetime.now() - start_time).total_seconds()
        tokens_per_second = token_count / duration if duration > 0 else 0
        
        yield f"data: {json.dumps({'done': True, 'stats': {'total_tokens': token_count, 'duration': duration, 'tokens_per_second': tokens_per_second}})}\n\n"
        
        rag_logger.info("STREAMING", 
                       f"llama.cpp streaming completed: {token_count} tokens in {duration:.2f}s")
        
    except Exception as e:
        rag_logger.error("STREAMING", f"llama.cpp streaming error: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


def stream_rag_response(
    question: str,
    context: str,
    llm,
    system_prompt: str = "",
    max_tokens: int = 512,
    temperature: float = 0.7
) -> Generator[str, None, None]:
    """
    High-level function để stream RAG response.
    
    Args:
        question: Câu hỏi của user
        context: Context từ documents
        llm: Llama instance
        system_prompt: System prompt
        max_tokens: Số tokens tối đa
        temperature: Temperature
        
    Yields:
        SSE formatted strings
    """
    # Build prompt
    if system_prompt:
        full_prompt = f"{system_prompt}\n\n"
    else:
        full_prompt = ""
    
    full_prompt += f"""Dựa vào thông tin sau đây để trả lời câu hỏi:

=== THÔNG TIN ===
{context}
=== HẾT THÔNG TIN ===

Câu hỏi: {question}

Trả lời:"""
    
    # Stream response
    yield from create_llama_cpp_streaming_generator(
        llm=llm,
        prompt=full_prompt,
        max_tokens=max_tokens,
        temperature=temperature
    )


def build_context_from_chunks(chunks: List[dict], max_length: int = 8000) -> str:
    """
    Build context string từ chunks retrieved.
    
    Args:
        chunks: List of chunks từ retrieval
        max_length: Độ dài tối đa
        
    Returns:
        Context string
    """
    context_parts = []
    current_length = 0
    
    for idx, chunk in enumerate(chunks):
        text = chunk.get("text", "")
        source = chunk.get("meta", {}).get("source", "unknown")
        
        chunk_text = f"[Nguồn {idx+1}: {source}]\n{text}\n"
        
        if current_length + len(chunk_text) > max_length:
            break
            
        context_parts.append(chunk_text)
        current_length += len(chunk_text)
    
    return "\n".join(context_parts)


# =============================================================================
#                    FASTAPI ENDPOINT HELPER
# =============================================================================

def create_streaming_endpoint(app, get_llm_fn, search_fn, build_prompt_fn):
    """
    Tạo FastAPI streaming endpoint.
    
    Args:
        app: FastAPI app instance
        get_llm_fn: Function để lấy LLM instance
        search_fn: Function để search (query, kb, top_k) -> chunks
        build_prompt_fn: Function để build prompt (question, context, system_prompt) -> str
        
    Example:
        from streaming_llama import create_streaming_endpoint
        
        create_streaming_endpoint(
            app=app,
            get_llm_fn=load_llm,
            search_fn=lambda q, kb, k: hybrid_search(q, ...),
            build_prompt_fn=lambda q, ctx, sys: f"{sys}\n{ctx}\n{q}"
        )
    """
    from fastapi import Query
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel
    
    class StreamRequest(BaseModel):
        question: str
        kb: str = "default"
        top_k: int = 5
        max_tokens: int = 512
        temperature: float = 0.7
    
    @app.post("/ask/stream")
    async def ask_stream(req: StreamRequest):
        """Streaming endpoint for RAG queries."""
        try:
            # Get LLM
            llm = get_llm_fn()
            
            # Search documents
            chunks = search_fn(req.question, req.kb, req.top_k)
            
            # Build context
            context = build_context_from_chunks(chunks)
            
            # Build prompt
            prompt = build_prompt_fn(req.question, context, "")
            
            # Return streaming response
            return StreamingResponse(
                create_llama_cpp_streaming_generator(
                    llm=llm,
                    prompt=prompt,
                    max_tokens=req.max_tokens,
                    temperature=req.temperature
                ),
                media_type="text/event-stream"
            )
            
        except Exception as e:
            rag_logger.error("STREAMING", f"Streaming endpoint error: {e}")
            return StreamingResponse(
                iter([f"data: {json.dumps({'error': str(e)})}\n\n"]),
                media_type="text/event-stream"
            )
    
    rag_logger.info("STREAMING", "Created streaming endpoint: POST /ask/stream")
    return app
