# Code Review Report: RAG Pipeline Optimization

**Date:** 2026-01-12
**Reviewer:** code-reviewer (a05d1e0)
**Score:** 8.5/10

---

## Summary

### Scope
- **Files reviewed:** 8 core files
  - `core/config_values.py` (175 lines)
  - `core/cache.py` (543 lines)
  - `core/context.py` (363 lines)
  - `core/async_search.py` (155 lines)
  - `core/query.py` (323 lines)
  - `routes/ask.py` (1019 lines)
  - `routes/api_v1.py` (524 lines)
  - `index_and_run.py` (pipeline integration, ~1500 lines reviewed)
- **Lines analyzed:** ~4600
- **Review focus:** Phase 2-5 optimizations (caching, reranker, LLM, architecture)
- **Tests:** 201 passed

### Overall Assessment
Implementation is **solid** with proper thread safety, graceful fallbacks, good separation of concerns. Minor issues found, no critical security vulnerabilities. Code follows KISS/DRY principles reasonably well.

---

## Critical Issues (MUST FIX)

**None found.**

---

## High Priority Findings (SHOULD FIX)

### H1. MD5 Hash for Cache Keys - Weak Collision Resistance
**File:** `core/cache.py:330-332, 406-410`
```python
# EmbeddingCache._make_key()
return hashlib.md5(normalized.encode()).hexdigest()

# RerankCache._make_key()
q_hash = hashlib.md5(query.strip().lower().encode()).hexdigest()[:8]
d_hash = hashlib.md5(doc_text.strip().encode()).hexdigest()[:8]
```
**Issue:** MD5 is cryptographically weak and 8-char truncation increases collision probability.
**Impact:** Cache key collisions could return wrong cached results.
**Recommendation:** Use SHA256 with longer prefix (16+ chars) for better collision resistance:
```python
hashlib.sha256(text.encode()).hexdigest()[:16]
```

### H2. LRU Cache Access Order - O(n) Performance
**File:** `core/cache.py:341-343, 358-360`
```python
if key in self._access_order:
    self._access_order.remove(key)  # O(n) operation
self._access_order.append(key)
```
**Issue:** List `remove()` is O(n), degrading performance with large caches (5000+ entries).
**Impact:** Cache operations slow down significantly under load.
**Recommendation:** Use `collections.OrderedDict` for O(1) LRU operations:
```python
from collections import OrderedDict
self._cache = OrderedDict()
# Move to end: self._cache.move_to_end(key)
```

### H3. Bare Exception Handling
**File:** `routes/ask.py:187-190`
```python
try:
    generation_time = rag_logger.end_timer("llm_generation", log_result=False)
except:
    generation_time = 0.0
```
**Issue:** Bare `except:` catches all exceptions including `KeyboardInterrupt`, `SystemExit`.
**Impact:** Could mask critical errors and make debugging difficult.
**Recommendation:** Use specific exception:
```python
except (KeyError, AttributeError):
    generation_time = 0.0
```

### H4. Global State Mutation Without Lock
**File:** `routes/api_v1.py:505-506`
```python
global _cache_clear_last_call
# Rate limiting check
now = time.time()
if now - _cache_clear_last_call < _CACHE_CLEAR_COOLDOWN:
    ...
_cache_clear_last_call = now  # Race condition possible
```
**Issue:** Two concurrent requests could both pass rate limit check.
**Impact:** Rate limiting ineffective under concurrent access.
**Recommendation:** Add lock or use atomic operation.

---

## Medium Priority Improvements (NICE TO FIX)

### M1. Semantic Cache Rebuild on Every Put
**File:** `core/cache.py:200`
```python
self._rebuild_semantic_index()  # Called on every cache.put()
```
**Issue:** `np.vstack()` rebuilds entire matrix on each insert, O(n) operation.
**Impact:** Performance degrades as cache grows.
**Recommendation:** Batch rebuilds or use incremental approach.

### M2. Missing Type Hints in Core Functions
**File:** `core/async_search.py:18-22`
```python
def _faiss_search(
    index,  # No type hint
    q_emb: np.ndarray,
    effective_pool: int,
) -> Dict[int, float]:
```
**Issue:** `index` parameter lacks type annotation.
**Impact:** Reduced IDE support and static analysis.

### M3. Hardcoded Magic Numbers
**File:** `core/context.py:241-243`
```python
start_chars = int(max_chars * 0.6)  # 60% start
end_chars = int(max_chars * 0.3)    # 30% end
```
**Issue:** Magic numbers for compression ratios.
**Recommendation:** Extract to named constants or config.

### M4. Duplicate Config Loading Pattern
**File:** Multiple locations in `index_and_run.py`
```python
from core.config_values import get_config
config = get_config()
```
**Issue:** Config imported and instantiated in multiple functions.
**Recommendation:** Import once at module level or pass as parameter.

### M5. Potential Memory Leak in Semantic Cache
**File:** `core/cache.py:80-81`
```python
self._semantic_entries: List[CacheEntry] = []
self._semantic_embeddings: Optional[np.ndarray] = None
```
**Issue:** `CacheEntry` stores full `embedding` array, duplicating data with `_semantic_embeddings`.
**Recommendation:** Consider storing only reference index or clearing individual embeddings after matrix build.

---

## Low Priority Suggestions (OPTIONAL)

### L1. Inconsistent Docstring Style
Some functions use Google style, others use simple descriptions. Standardize.

### L2. Unused Parameters in Streaming Generator
**File:** `routes/ask.py:101-102`
```python
_ = emb_model, index, chunks, bm25, q  # Suppressed warning
```
Consider refactoring to not pass unused parameters.

### L3. Vietnamese Comments Mixed with English
Consistency issue - stick to one language for maintainability.

### L4. TTLCache Fallback Complexity
**File:** `core/cache.py:395-398`
Complex fallback logic when `cachetools` not installed. Consider making it a required dependency.

---

## Positive Observations

1. **Thread Safety:** Proper use of `threading.RLock()` throughout cache implementations
2. **Graceful Degradation:** Fallbacks when GPU/FP16 not available (reranker), cachetools missing
3. **Config Centralization:** `RAGConfig` singleton provides single source of truth
4. **Comprehensive Logging:** Good debug breakpoints and timing metrics
5. **Input Validation:** Pydantic models with validators for API endpoints
6. **Cache Invalidation:** KB version tracking prevents stale cache hits
7. **Parallel Search:** ThreadPoolExecutor properly releases GIL for FAISS/BM25
8. **Performance Metrics:** TTFT tracking, tokens/second, comprehensive stats

---

## Security Checklist

| Check | Status |
|-------|--------|
| Path traversal in KB name | PASS - validated in `AskReq.validate_kb()` |
| Input length limits | PASS - max 10000 chars for question |
| Rate limiting | PARTIAL - cache clear only, consider adding to /ask |
| Error message exposure | PASS - generic errors, no stack traces to client |
| CORS headers | PASS - configured in streaming response |
| Secret exposure | PASS - no secrets in logs or responses |

---

## Performance Analysis

| Component | Implementation | Rating |
|-----------|---------------|--------|
| Embedding Cache | LRU with O(n) access | GOOD (H2 fix needed) |
| Rerank Cache | TTL-based with batch ops | EXCELLENT |
| Parallel Search | ThreadPoolExecutor | EXCELLENT |
| Context Compression | 60/30 split strategy | GOOD |
| Query Routing | Simple/Complex detection | GOOD |
| LLM Warmup | Post-load inference | EXCELLENT |

---

## Recommended Actions (Priority Order)

1. **[H2]** Replace list-based LRU with `OrderedDict` for O(1) operations
2. **[H1]** Upgrade MD5 to SHA256 with longer prefix
3. **[H3]** Replace bare `except:` with specific exceptions
4. **[H4]** Add lock for rate limiting global state
5. **[M1]** Batch semantic cache rebuilds
6. **[M2]** Add missing type hints

---

## Metrics

| Metric | Value |
|--------|-------|
| Test Coverage | 201 tests passing |
| Type Coverage | ~70% (estimated) |
| Linting Issues | 0 critical, 4 warnings (bare except, unused vars) |
| Security Issues | 0 critical, 1 low (weak hash) |

---

## Unresolved Questions

1. Should embedding cache persist across restarts? Currently in-memory only.
2. What's the expected cache hit rate threshold for production monitoring?
3. Should parallel search workers be configurable per-query or global only?
