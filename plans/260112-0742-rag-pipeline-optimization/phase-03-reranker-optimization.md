# Phase 3: Reranker Optimization

## Context
- **Parent Plan**: [plan.md](plan.md)
- **Dependencies**: Phase 2 (rerank cache)
- **Effort**: 3 hours
- **Priority**: P2
- **Status**: completed (2026-01-12)

## Overview
Optimize reranking step from 3.89s to <2s (CPU) or <0.5s (GPU). Reduce candidates, enable GPU option, tune batch processing.

## Key Insights (from research)
- Current: 3.89s for 6 passages = ~650ms/passage
- BGE-reranker-v2-m3 on CPU is slow
- Batch processing already implemented but not optimal
- GPU offload can achieve 10-20x speedup
- Reducing candidates from 6 to 4 saves ~33% time

## Requirements
1. Reduce rerank candidates from 6 to 4
2. Add GPU option for reranker (USE_RERANKER_GPU config)
3. Optimize batch size tuning
4. Add min_score threshold optimization
5. Consider lighter model option (bge-reranker-base vs v2-m3)

## Related Code Files

### `index_and_run.py` (L1070-1129)
```python
def rerank_passages(query, passages, top_k=5, session_id=None, min_score=0.15):
    # L1081-1082: Compute scores
    pairs = [(query, p["text"]) for p in passages]
    scores = rr.compute_score(pairs, normalize=True)
```

### `index_and_run.py` (L267-290)
```python
@lru_cache(maxsize=1)
def load_reranker():
    if FlagReranker is None:
        return None
    try:
        rr = FlagReranker(str(RERANKER_PATH), use_fp16=False)
        return rr
    except Exception as e:
        rag_logger.error("RERANKER", f"Failed to load: {e}")
        return None
```

### `core/config_values.py` (L52-54)
```python
self.RERANKER_PATH = os.environ.get(
    "RERANKER_PATH", str(self.MODELS_DIR / "bge-reranker-v2-m3")
)
```

### `routes/ask.py` (L456-471, L704-720)
```python
# fetch_top_k controls candidates sent to reranker:
fetch_top_k = min(req.top_k * 2, 6)  # Currently max 6
```

## Implementation Steps

### Step 1: Add reranker config options
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`

```python
# After L54 (RERANKER_PATH), add:
self.RERANKER_USE_GPU = self._safe_bool("RERANKER_USE_GPU", False)
self.RERANKER_USE_FP16 = self._safe_bool("RERANKER_USE_FP16", True)  # Faster on GPU
self.RERANKER_BATCH_SIZE = self._safe_int("RERANKER_BATCH_SIZE", 8)
self.RERANKER_MAX_CANDIDATES = self._safe_int("RERANKER_MAX_CANDIDATES", 4)  # was 6
self.RERANKER_MIN_SCORE = self._safe_float("RERANKER_MIN_SCORE", 0.15)
```

### Step 2: Update load_reranker with GPU support
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# Replace load_reranker() around L267:

@lru_cache(maxsize=1)
def load_reranker():
    """Load reranker with optional GPU acceleration."""
    if FlagReranker is None:
        rag_logger.warning("RERANKER", "FlagReranker not installed")
        return None

    from core.config_values import get_config
    config = get_config()

    try:
        # Determine device
        device = "cuda" if config.RERANKER_USE_GPU else "cpu"
        use_fp16 = config.RERANKER_USE_FP16 and config.RERANKER_USE_GPU

        rag_logger.info("RERANKER", f"Loading on {device}, fp16={use_fp16}")

        rr = FlagReranker(
            str(config.RERANKER_PATH),
            use_fp16=use_fp16,
            device=device
        )

        rag_logger.info("RERANKER", f"Loaded successfully on {device}")
        return rr

    except Exception as e:
        rag_logger.error("RERANKER", f"Failed to load: {e}")
        # Fallback to CPU
        if config.RERANKER_USE_GPU:
            rag_logger.warning("RERANKER", "GPU failed, falling back to CPU")
            try:
                rr = FlagReranker(str(config.RERANKER_PATH), use_fp16=False)
                return rr
            except Exception as e2:
                rag_logger.error("RERANKER", f"CPU fallback also failed: {e2}")
        return None
```

### Step 3: Optimize rerank_passages with batching
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# Replace rerank_passages() around L1070:

def rerank_passages(query, passages, top_k=5, session_id=None, min_score=None):
    """Rerank passages with threshold filtering using cross-encoder model."""
    from core.config_values import get_config
    config = get_config()

    if min_score is None:
        min_score = config.RERANKER_MIN_SCORE

    rag_logger.start_timer("reranking")
    rr = load_reranker()

    if rr is None or not passages:
        rag_logger.info("RERANK", f"Skipping: reranker={rr is not None}, passages={len(passages) if passages else 0}")
        return passages[:top_k]

    # Check cache first (from Phase 2)
    from core.cache import get_rerank_cache
    rerank_cache = get_rerank_cache()
    doc_texts = [p["text"] for p in passages]
    cached_scores, uncached_indices = rerank_cache.get_batch(query, doc_texts)

    if not uncached_indices:
        # All cached - fast path
        rag_logger.step_debugging(f"Rerank cache HIT for all {len(passages)} passages")
        for p, s in zip(passages, cached_scores):
            p["rerank_score"] = s
    else:
        # Compute only uncached with batching
        uncached_pairs = [(query, doc_texts[i]) for i in uncached_indices]
        batch_size = config.RERANKER_BATCH_SIZE

        new_scores = []
        for i in range(0, len(uncached_pairs), batch_size):
            batch = uncached_pairs[i:i + batch_size]
            batch_scores = rr.compute_score(batch, normalize=True)
            if isinstance(batch_scores, (int, float)):
                batch_scores = [batch_scores]
            new_scores.extend(batch_scores)

        # Merge scores
        final_scores = list(cached_scores)
        for idx, score in zip(uncached_indices, new_scores):
            final_scores[idx] = score

        # Cache new scores
        rerank_cache.put_batch(query,
                               [doc_texts[i] for i in uncached_indices],
                               new_scores)

        for p, s in zip(passages, final_scores):
            p["rerank_score"] = s

        rag_logger.step_debugging(
            f"Rerank: {len(passages)-len(uncached_indices)} cached, {len(uncached_indices)} computed"
        )

    # Filter by min score
    filtered_passages = [p for p in passages if p.get("rerank_score", 0) >= min_score]
    if not filtered_passages:
        rag_logger.warning("RERANK", f"No passages >= min_score={min_score}, using all")
        filtered_passages = passages

    # Sort and return top_k
    out = sorted(filtered_passages, key=lambda p: p.get("rerank_score", 0), reverse=True)[:top_k]

    rerank_time = rag_logger.end_timer("reranking", log_result=False)

    # Debug breakpoint
    rag_debugger.breakpoint(
        "reranking",
        session_id=session_id,
        query=query,
        input_count=len(passages),
        output_count=len(out),
        cached_count=len(passages) - len(uncached_indices) if uncached_indices else len(passages),
        rerank_time=rerank_time,
        min_score=min_score,
        top_scores=[p.get("rerank_score", 0) for p in out[:3]],
    )

    rag_logger.timing_benchmark(f"Reranking: {rerank_time:.3f}s for {len(passages)} passages")
    rag_logger.track_metric("rerank_time", rerank_time, "performance")

    return out
```

### Step 4: Reduce candidates in ask.py
**File**: `d:/NCKH_2025/rag_vi_cpu_full/routes/ask.py`

```python
# Around L456 and L704, change:
# OLD:
fetch_top_k = min(req.top_k * 2, 6)

# NEW:
from core.config_values import get_config
config = get_config()
fetch_top_k = min(req.top_k * 2, config.RERANKER_MAX_CANDIDATES)  # default 4
```

### Step 5: Add lighter model config option
**File**: `d:/NCKH_2025/rag_vi_cpu_full/.env.example`

```bash
# Reranker Configuration
RERANKER_PATH=models/bge-reranker-v2-m3
# For faster but slightly less accurate:
# RERANKER_PATH=models/bge-reranker-base
RERANKER_USE_GPU=false
RERANKER_USE_FP16=true
RERANKER_BATCH_SIZE=8
RERANKER_MAX_CANDIDATES=4
RERANKER_MIN_SCORE=0.15
```

## Success Criteria
- [ ] GPU option working when available
- [ ] Rerank time reduced from 3.89s to <2s (CPU)
- [ ] Rerank time <0.5s with GPU
- [ ] Cache integration from Phase 2 working
- [ ] All tests pass

## Validation Commands
```bash
# Test reranker loading
python -c "
from index_and_run import load_reranker
rr = load_reranker()
print(f'Reranker loaded: {rr is not None}')
"

# Benchmark reranking
python -c "
from index_and_run import load_reranker, rerank_passages
import time
rr = load_reranker()
passages = [{'text': 'Test passage ' + str(i), 'meta': {'source': 'test'}} for i in range(6)]
t0 = time.perf_counter()
result = rerank_passages('điều kiện giảng viên', passages, top_k=3)
print(f'Time: {time.perf_counter()-t0:.2f}s, Results: {len(result)}')
"

# With GPU (if available)
RERANKER_USE_GPU=true python -c "..."
```

## Risk Assessment
- **Risk Level**: Medium
- **Rollback**: Set RERANKER_USE_GPU=false, revert MAX_CANDIDATES to 6
- **Side Effects**: Fewer candidates may miss relevant passages
- **Mitigation**: A/B test quality with 50 sample queries

## Unresolved Questions
1. bge-reranker-base vs v2-m3 quality difference for Vietnamese
2. Optimal batch size for GPU vs CPU
3. Whether min_score 0.15 is appropriate threshold
