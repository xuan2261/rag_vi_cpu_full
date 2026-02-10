# Phase 5: Architecture Improvements

## Context
- **Parent Plan**: [plan.md](plan.md)
- **Dependencies**: Phase 1-4 (builds on all optimizations)
- **Effort**: 3 hours
- **Priority**: P2
- **Status**: completed (2026-01-12)

## Overview
Architectural improvements for async operations, early streaming, and query routing. These are polish optimizations after core bottlenecks addressed.

## Key Insights (from research)
- FAISS and BM25 search can run in parallel (currently sequential)
- First token latency matters for UX (streaming already implemented)
- Query complexity can route to different pipelines
- Tiered response: fast summary first, details later

## Requirements
1. Parallel FAISS + BM25 execution with asyncio/threading
2. Early streaming optimization (reduce time to first token)
3. Query complexity classification for pipeline routing
4. Optional: tiered response (summary + detailed)

## Related Code Files

### `index_and_run.py` (L759-992)
```python
def hybrid_search(...):
    # L803-810: FAISS search (sequential)
    q_emb = emb_model.encode([q_aug], ...)
    D, I = index.search(q_emb, effective_pool)

    # L828-843: BM25 search (sequential after FAISS)
    if bm25 is not None:
        scores = bm25.get_scores(token_q)
```

### `routes/ask.py` (L76-303)
```python
def create_streaming_response_generator(...):
    # Streaming already implemented
    # Can optimize time to first yield
```

### `routes/ask.py` (L445-535)
```python
def api_ask_stream(req: AskReq):
    # Retrieval phase blocks before streaming starts
    ctx_items = state.hybrid_search(...)
    ctx_items = state.rerank_passages(...)
    # Only then does streaming begin
```

## Implementation Steps

### Step 1: Create async search utilities
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/async_search.py` (NEW)

```python
"""
Async utilities for parallel search operations.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Tuple, Any
import numpy as np

# Thread pool for CPU-bound operations
_executor = ThreadPoolExecutor(max_workers=4)


async def parallel_search(
    query: str,
    query_augmented: str,
    index,
    bm25,
    emb_model,
    pool: int,
    tokenize_fn,
) -> Tuple[Dict[int, float], Dict[int, float]]:
    """
    Run FAISS and BM25 search in parallel.

    Returns:
        (faiss_scores, bm25_scores) - Dict mapping chunk_id -> score
    """
    loop = asyncio.get_event_loop()

    # Define search functions
    def faiss_search():
        q_emb = emb_model.encode(
            [query_augmented],
            normalize_embeddings=True
        ).astype("float32")
        D, I = index.search(q_emb, pool)
        return {
            int(cid): float(sc)
            for cid, sc in zip(I[0], D[0])
            if cid >= 0
        }

    def bm25_search():
        if bm25 is None:
            return {}
        tokens = tokenize_fn(query_augmented)
        if not tokens:
            return {}
        scores = bm25.get_scores(tokens)
        top_indices = np.argpartition(scores, -pool)[-pool:]
        return {
            int(i): float(scores[i])
            for i in top_indices
            if scores[i] > 0
        }

    # Run in parallel
    faiss_task = loop.run_in_executor(_executor, faiss_search)
    bm25_task = loop.run_in_executor(_executor, bm25_search)

    faiss_scores, bm25_scores = await asyncio.gather(faiss_task, bm25_task)
    return faiss_scores, bm25_scores


def parallel_search_sync(
    query: str,
    query_augmented: str,
    index,
    bm25,
    emb_model,
    pool: int,
    tokenize_fn,
) -> Tuple[Dict[int, float], Dict[int, float]]:
    """
    Synchronous wrapper for parallel search.
    Uses threading instead of asyncio for compatibility.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results = {}

    def faiss_search():
        q_emb = emb_model.encode(
            [query_augmented],
            normalize_embeddings=True
        ).astype("float32")
        D, I = index.search(q_emb, pool)
        return "faiss", {
            int(cid): float(sc)
            for cid, sc in zip(I[0], D[0])
            if cid >= 0
        }

    def bm25_search():
        if bm25 is None:
            return "bm25", {}
        tokens = tokenize_fn(query_augmented)
        if not tokens:
            return "bm25", {}
        scores = bm25.get_scores(tokens)
        top_indices = np.argpartition(scores, -pool)[-pool:]
        return "bm25", {
            int(i): float(scores[i])
            for i in top_indices
            if scores[i] > 0
        }

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(faiss_search),
            executor.submit(bm25_search),
        ]
        for future in as_completed(futures):
            name, scores = future.result()
            results[name] = scores

    return results.get("faiss", {}), results.get("bm25", {})
```

### Step 2: Update hybrid_search to use parallel search
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# At top, add import:
from core.async_search import parallel_search_sync

# In hybrid_search(), replace sequential search with parallel:
# Around L800-843, replace with:

@rag_debugger.trace_function()
def hybrid_search(
    query,
    index,
    bm25,
    chunks,
    emb_model,
    top_k=5,
    pool=None,
    alpha=None,
    bm25_boost=None,
    session_id=None,
    use_parallel=True,  # NEW: enable parallel search
):
    """Hybrid search combining FAISS vector search and BM25 keyword search."""
    t0 = time.perf_counter()

    if pool is None:
        pool = HYBRID_POOL
    if alpha is None:
        alpha = HYBRID_ALPHA
    if bm25_boost is None:
        bm25_boost = BM25_BOOST

    effective_pool = min(pool, len(chunks))
    q_aug = expand_query(query)

    # Debug: Query preprocessing
    rag_debugger.breakpoint(
        "query_preprocessing",
        session_id=session_id,
        query=query,
        augmented_query=q_aug,
        effective_pool=effective_pool,
        parallel_mode=use_parallel,
    )

    rag_logger.start_timer("search_phase")

    if use_parallel and bm25 is not None:
        # Parallel FAISS + BM25
        fa_map, bm_map = parallel_search_sync(
            query=query,
            query_augmented=q_aug,
            index=index,
            bm25=bm25,
            emb_model=emb_model,
            pool=effective_pool,
            tokenize_fn=tokenize_vi,
        )
        rag_logger.step_debugging("Used parallel FAISS+BM25 search")
    else:
        # Sequential (original code)
        # ... keep original sequential implementation as fallback
        q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
        D, I = index.search(q_emb, effective_pool)
        fa_map = {int(cid): float(sc) for cid, sc in zip(I[0], D[0]) if cid >= 0}

        bm_map = {}
        if bm25 is not None:
            token_q = tokenize_vi(q_aug)
            if token_q:
                scores = bm25.get_scores(token_q)
                top_indices = np.argpartition(scores, -effective_pool)[-effective_pool:]
                bm_map = {int(i): float(scores[i]) for i in top_indices if scores[i] > 0}

    search_time = rag_logger.end_timer("search_phase", log_result=False)
    rag_logger.timing_benchmark(f"Search phase: {search_time:.3f}s (parallel={use_parallel})")

    # ... rest of hybrid_search unchanged (score fusion, role filtering, etc.)
```

### Step 3: Add config for parallel search
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`

```python
# Add after hybrid search config (L68):
self.USE_PARALLEL_SEARCH = self._safe_bool("USE_PARALLEL_SEARCH", True)
```

### Step 4: Optimize streaming - reduce time to first token
**File**: `d:/NCKH_2025/rag_vi_cpu_full/routes/ask.py`

```python
# In create_streaming_response_generator(), optimize initial yield:
# Around L107-126, modify:

def create_streaming_response_generator(...) -> Iterator[str]:
    """Generator for streaming LLM response."""
    state = get_app_state()
    # ... existing setup ...

    try:
        # Yield initial metadata IMMEDIATELY (before LLM starts)
        initial_data = {
            "type": "metadata",
            "data": {
                "session_id": debug_session_id,
                "kb": req.kb,
                "status": "starting",
                "retrieval_time": retrieval_time,
            },
        }
        yield f"data: {json.dumps(initial_data, ensure_ascii=False)}\n\n"

        # Start LLM with reduced initial delay
        rag_logger.start_timer("llm_generation")

        # Use smaller n_predict for first chunk to get faster first token
        stream = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=600,
            top_p=0.9,
            repeat_penalty=1.1,
            stream=True,
        )

        # Track first token time
        first_token_time = None
        full_answer = ""
        tokens_count = 0

        for chunk in stream:
            if chunk and "choices" in chunk and len(chunk["choices"]) > 0:
                delta = chunk["choices"][0].get("delta", {})
                content = delta.get("content", "")

                if content:
                    if first_token_time is None:
                        first_token_time = time.perf_counter() - request_start_time
                        rag_logger.timing_benchmark(f"Time to first token: {first_token_time:.3f}s")

                    full_answer += content
                    tokens_count += 1

                    chunk_data = {
                        "type": "content",
                        "data": {"content": content, "tokens_so_far": tokens_count},
                    }
                    yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

        # ... rest unchanged
```

### Step 5: Add query routing based on complexity
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/query.py`

```python
# Add to existing classify_query_complexity function:

def get_pipeline_config(query: str) -> dict:
    """
    Get pipeline configuration based on query complexity.

    Returns config dict with recommended settings.
    """
    complexity = classify_query_complexity(query)

    if complexity == "simple":
        return {
            "top_k": 3,
            "use_reranker": True,
            "multi_hop": False,
            "max_tokens": 400,
            "use_fast_model": True,
            "context_limit": 4096,
        }
    else:  # complex
        return {
            "top_k": 5,
            "use_reranker": True,
            "multi_hop": False,  # Enable if needed
            "max_tokens": 800,
            "use_fast_model": False,
            "context_limit": 6144,
        }
```

### Step 6: Integrate query routing in api_ask
**File**: `d:/NCKH_2025/rag_vi_cpu_full/routes/ask.py`

```python
# In api_ask(), after cache lookup, add query routing:
# Around L605:

from core.query import get_pipeline_config

# Get recommended config based on query complexity
pipeline_config = get_pipeline_config(req.question)
rag_logger.info("ASK", f"Pipeline config: {pipeline_config}")

# Apply config (can be overridden by request params)
effective_top_k = req.top_k if req.top_k != 5 else pipeline_config["top_k"]
effective_max_tokens = pipeline_config["max_tokens"]

# Use in retrieval and generation...
```

## Success Criteria
- [ ] Parallel search working and faster than sequential
- [ ] Time to first token reduced
- [ ] Query routing implemented
- [ ] All tests pass
- [ ] 10-20% overall latency reduction from parallelization

## Validation Commands
```bash
# Test parallel search
python -c "
from core.async_search import parallel_search_sync
from index_and_run import load_emb, load_index
from core.text_processing import tokenize_vi
import time

emb = load_emb()
idx, chunks, bm25 = load_index('default')

t0 = time.perf_counter()
fa, bm = parallel_search_sync(
    'điều kiện giảng viên',
    'điều kiện giảng viên chính',
    idx, bm25, emb, 40, tokenize_vi
)
print(f'Parallel search: {time.perf_counter()-t0:.3f}s')
print(f'FAISS results: {len(fa)}, BM25 results: {len(bm)}')
"

# Test streaming first token time
curl -X POST http://localhost:8686/ask/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "điều kiện giảng viên"}' \
  --no-buffer | head -5
```

## Risk Assessment
- **Risk Level**: Medium
- **Rollback**: Set USE_PARALLEL_SEARCH=false
- **Side Effects**:
  - Thread pool may increase memory usage
  - Parallel execution may cause CPU contention
- **Mitigation**:
  - Limit thread pool size
  - Monitor CPU usage under load

## Performance Impact

| Optimization | Expected Gain | Complexity |
|--------------|---------------|------------|
| Parallel FAISS+BM25 | 20-30% search time | Low |
| First token optimization | Better UX | Low |
| Query routing | 10-20% for simple queries | Medium |
| Tiered response | Future enhancement | High |

## Unresolved Questions
1. Optimal thread pool size for parallel search
2. Whether async FastAPI endpoints would be beneficial
3. Tiered response UX design (how to present summary vs detailed)
4. Impact of parallel search on GPU memory if GPU is used for embeddings
