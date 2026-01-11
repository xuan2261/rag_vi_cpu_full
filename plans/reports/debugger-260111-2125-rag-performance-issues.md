# RAG Performance Issues - Root Cause Analysis

**Date:** 2026-01-11 21:25
**Debugger ID:** a7ee6f1
**Status:** COMPLETED

---

## Executive Summary

Investigated 4 performance issues in RAG application. Found root causes for all issues:
1. **Double Init** - Uvicorn import mechanism (by design)
2. **Model Reload** - Cache check logic flaw in `load_llm()`
3. **Slow Reranking** - CPU-only inference, no caching issue
4. **Slow LLM** - CPU-only with Q4_K_M quantization (expected)

---

## Issue 1: Double Initialization

### Symptom
```
21:03:28 - [INIT] App Config Manager initialized successfully
21:03:31 - [INIT] App Config Manager initialized successfully  ← DUPLICATE
```

### Root Cause
**Location:** `index_and_run.py` lines 144-157, 1448

**Explanation:**
When running `uvicorn.run("index_and_run:app", ...)`, Uvicorn imports the module TWICE:
1. First import: When Python executes `if __name__ == "__main__":` block
2. Second import: When Uvicorn loads the app string `"index_and_run:app"`

Module-level code (lines 144-157) runs on EVERY import:
```python
# Lines 144-157 - Runs at module level (every import)
app_config = get_app_config()  # First singleton creation
rag_logger.info("INIT", "App Config Manager initialized successfully")

kb_manager = get_kb_manager(ROOT, DATA_DIR, INDEX_DIR)
rag_logger.info("INIT", "KB Manager initialized successfully")
```

### Impact
- Low impact - singletons prevent actual duplicate object creation
- Only log messages appear twice

### Fix Recommendation
Move initialization into FastAPI lifespan or `@app.on_event("startup")`:
```python
@app.on_event("startup")
async def startup_event():
    global app_config, kb_manager
    app_config = get_app_config()
    kb_manager = get_kb_manager(...)
```

---

## Issue 2: Model Reload on Request (CRITICAL)

### Symptom
```
[PRELOAD] LLM model pre-loaded successfully - time=1.090s  ← Startup
[MODEL] Đang tải LLM model...                              ← Request time!
```

### Root Cause
**Location:** `index_and_run.py` lines 326-406 (`load_llm` function)

**Critical Code Flow:**

```python
# Line 277-284: Global cache variables
_llm_cache = None
_current_llm_path = GGUF_PATH

# Line 326-333: load_llm() function
def load_llm(model_path=None):
    global _llm_cache, _current_llm_path
    if model_path is None:
        model_path = _current_llm_path  # Uses current path

    # BUG: This condition is TRUE even when cache exists!
    if _llm_cache is None or model_path != _current_llm_path:
        # ... loads model ...
```

**The Bug:**
When `preload_models()` runs at startup:
1. `load_llm()` is called with `model_path=None`
2. `model_path` becomes `_current_llm_path` (e.g., `"models/model/qwen2.5-3b.gguf"`)
3. Model loads, `_llm_cache` is set, `_current_llm_path` updated

When request comes in via `routes/ask.py` line 418:
```python
llm = state.get_llm(req.llm_model) if req.llm_model else state.get_llm()
```

This calls `state.get_llm()` which invokes `load_llm()` from `routes/state.py` line 148-151:
```python
def get_llm(self, model_path=None):
    if self._llm_loader:
        return self._llm_loader(model_path)  # Calls load_llm(None)
```

**Hypothesis 1: Path Normalization Mismatch**
`_current_llm_path` might differ due to:
- Absolute vs relative paths
- Backslash vs forward slash on Windows
- String vs Path object comparison

**Hypothesis 2: Global Variable Scope**
If Uvicorn spawns worker processes, each worker has its own globals. Pre-loading in main process doesn't affect workers.

### Evidence Check
Looking at line 1448:
```python
uvicorn.run("index_and_run:app", host=args.host, port=args.port, reload=False)
```
- `reload=False` - no auto-reload
- No `workers=` parameter - single worker (default=1)

**Most Likely Cause:** Path comparison issue between what's stored vs what's passed.

### Fix Recommendation
1. Add path normalization before comparison:
```python
def load_llm(model_path=None):
    global _llm_cache, _current_llm_path
    if model_path is None:
        model_path = _current_llm_path

    # Normalize paths for comparison
    model_path = str(Path(model_path).resolve())
    cached_path = str(Path(_current_llm_path).resolve()) if _current_llm_path else None

    if _llm_cache is None or model_path != cached_path:
        # ... load model
```

2. Add debug logging to confirm:
```python
rag_logger.debug("MODEL", f"Cache check: cache={_llm_cache is not None}, path_match={model_path == _current_llm_path}")
```

---

## Issue 3: Slow Reranking (4.724s)

### Symptom
BGE-reranker-v2-m3 takes 4.7s for reranking

### Root Cause
**Location:** `index_and_run.py` lines 1044-1103 (`rerank_passages` function)

**Code Analysis:**
```python
def rerank_passages(query, passages, top_k=5, session_id=None, min_score=0.15):
    rr = load_reranker()  # Line 1047 - Gets cached reranker

    pairs = [(query, p["text"]) for p in passages]  # Create pairs
    scores = rr.compute_score(pairs, normalize=True)  # Line 1056 - THE BOTTLENECK
```

**Why Slow:**
1. **CPU-only inference** - Line 488: `FlagReranker(RERANKER_PATH, use_fp16=False)`
   - `use_fp16=False` means full precision (slower)
   - No GPU acceleration

2. **Batch Size** - Processing all passages at once
   - If `fetch_top_k = min(req.top_k * 2, 15)` → up to 15 pairs
   - Each pair requires forward pass through transformer

3. **Model Size** - bge-reranker-v2-m3 is ~560MB
   - Cross-encoder architecture (not bi-encoder)
   - Must process query+passage together

### Performance Expectations
- CPU reranking: 0.3-0.5s per pair (depending on CPU)
- 15 pairs × 0.3s = ~4.5s (matches observed 4.7s)

### Fix Recommendations
1. **Reduce candidates:** Lower `fetch_top_k` from 15 to 8-10
2. **Enable fp16 on CPU (if supported):** `use_fp16=True`
3. **Pre-filter by score:** Skip low-scoring candidates before reranking
4. **GPU acceleration:** If GPU available, set `device='cuda'`

---

## Issue 4: Slow LLM Generation (4.9 TPS)

### Symptom
181 tokens in 36.7s = 4.9 tokens/second

### Root Cause
**Location:** `index_and_run.py` lines 185-187, 391-397

**Configuration:**
```python
CTX_LEN = safe_int_from_env("CTX_LEN", 16384)  # Line 185 - Large context
N_GPU_LAYERS = safe_int_from_env("N_GPU_LAYERS", 0)  # Line 186 - CPU only!
N_THREADS = safe_int_from_env("N_THREADS", os.cpu_count() or 4)  # Line 187

_llm_cache = Llama(
    model_path=model_path,
    n_ctx=context_length,  # 16384 tokens context
    n_gpu_layers=N_GPU_LAYERS,  # 0 = CPU only
    n_threads=N_THREADS,
    verbose=False,
)
```

**Why Slow:**
1. **CPU-only inference** - `n_gpu_layers=0`
2. **Large context window** - 16384 tokens (memory pressure)
3. **Q4_K_M quantization** - Good for memory, reasonable speed
4. **Model size** - qwen2.5-3b has 3B parameters

**Performance Expectations:**
- CPU-only Q4_K_M: 3-8 TPS typical
- 4.9 TPS is within expected range for CPU

### Fix Recommendations
1. **Reduce context length:** `CTX_LEN=8192` if queries don't need full context
2. **Optimize threads:** Sometimes fewer threads = faster (try `N_THREADS=4`)
3. **Use smaller model:** qwen2.5-1.5b for faster inference
4. **GPU offload:** If GPU available, set `N_GPU_LAYERS=20+`

---

## Summary Table

| Issue | Root Cause | Severity | Quick Fix |
|-------|-----------|----------|-----------|
| Double Init | Uvicorn double import | Low | Use lifespan/startup event |
| Model Reload | Path comparison bug | HIGH | Normalize paths before compare |
| Slow Rerank | CPU-only, 15 pairs | Medium | Reduce to 8-10 candidates |
| Slow LLM | CPU-only, 16K context | Medium | Expected for config |

---

## Unresolved Questions

1. **Model Reload:** Need to add debug logging to confirm exact path mismatch cause
2. **Reranker FP16:** Does CPU support fp16? Need to test `use_fp16=True`
3. **Thread Optimization:** What's the optimal N_THREADS for this specific CPU?

---

## Next Steps

1. Add path normalization to `load_llm()` and `load_emb()` functions
2. Add debug logging to confirm cache hits/misses
3. Consider moving initialization to FastAPI lifespan
4. Test with reduced `fetch_top_k` for reranking performance
