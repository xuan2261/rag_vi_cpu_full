# Phase 2: Caching Layer Enhancement

## Context
- **Parent Plan**: [plan.md](plan.md)
- **Dependencies**: Phase 1 (config values)
- **Effort**: 4 hours
- **Priority**: P1
- **Status**: completed (2026-01-12)

## Overview
Enhance existing `core/cache.py` with embedding cache decorator and rerank score cache. Target 50-80% latency reduction for repeated/similar queries.

## Key Insights (from research)
- Existing RAGCache: two-tier (exact hash + semantic similarity)
- Current threshold 0.92 may be too conservative
- Missing: embedding cache, rerank score cache
- cachetools.TTLCache recommended for time-based expiration
- Semantic cache can achieve 40-70% hit rate for FAQ-style workloads

## Requirements
1. Lower semantic threshold from 0.92 to 0.88
2. Add `@lru_cache` decorator for embedding function
3. Add rerank score cache (query+doc_hash -> score)
4. Add retrieval results cache (query_hash -> chunks)
5. Cache warm-up on startup for common queries

## Related Code Files

### `core/cache.py` (L1-295)
```python
# Current: RAGCache with exact + semantic tiers
# L61: semantic_threshold: float = 0.92  -> 0.88
# Need to add: EmbeddingCache, RerankCache classes
```

### `core/config_values.py` (L88-92)
```python
# Current cache config:
self.CACHE_ENABLED = self._safe_bool("CACHE_ENABLED", True)
self.CACHE_MAX_ENTRIES = self._safe_int("CACHE_MAX_ENTRIES", 1000)
self.CACHE_TTL_SECONDS = self._safe_int("CACHE_TTL_SECONDS", 86400)
self.CACHE_SEMANTIC_THRESHOLD = self._safe_float("CACHE_SEMANTIC_THRESHOLD", 0.92)
```

### `index_and_run.py` (L803-810)
```python
# Embedding encode - needs caching:
q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
```

### `index_and_run.py` (L1070-1129)
```python
# Reranking - needs caching:
def rerank_passages(query, passages, top_k=5, session_id=None, min_score=0.15):
    pairs = [(query, p["text"]) for p in passages]
    scores = rr.compute_score(pairs, normalize=True)
```

### `routes/ask.py` (L577-599)
```python
# Cache lookup already implemented - enhance it
cached_response, cache_type = cache.get(...)
```

## Implementation Steps

### Step 1: Update config with new cache params
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/config_values.py`

```python
# After L92, add:
self.CACHE_SEMANTIC_THRESHOLD = self._safe_float("CACHE_SEMANTIC_THRESHOLD", 0.88)  # was 0.92
self.CACHE_EMBEDDING_SIZE = self._safe_int("CACHE_EMBEDDING_SIZE", 5000)
self.CACHE_RERANK_SIZE = self._safe_int("CACHE_RERANK_SIZE", 10000)
self.CACHE_RETRIEVAL_TTL = self._safe_int("CACHE_RETRIEVAL_TTL", 1800)  # 30 min
```

### Step 2: Add EmbeddingCache to cache.py
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/cache.py`

```python
# Add after imports (L1-18):
from functools import lru_cache
import hashlib

class EmbeddingCache:
    """LRU cache for text embeddings."""

    def __init__(self, maxsize: int = 5000):
        self.maxsize = maxsize
        self._cache: Dict[str, np.ndarray] = {}
        self._order: List[str] = []
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0

    def _hash_text(self, text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    def get(self, text: str) -> Optional[np.ndarray]:
        key = self._hash_text(text)
        with self._lock:
            if key in self._cache:
                self.hits += 1
                # Move to end (LRU)
                self._order.remove(key)
                self._order.append(key)
                return self._cache[key].copy()
            self.misses += 1
            return None

    def put(self, text: str, embedding: np.ndarray) -> None:
        key = self._hash_text(text)
        with self._lock:
            if key not in self._cache:
                if len(self._cache) >= self.maxsize:
                    # Evict oldest
                    oldest = self._order.pop(0)
                    del self._cache[oldest]
                self._order.append(key)
            self._cache[key] = embedding.copy()

    def get_stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {
            "size": len(self._cache),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": self.hits / total if total > 0 else 0
        }

# Singleton
_embedding_cache: Optional[EmbeddingCache] = None

def get_embedding_cache(maxsize: int = 5000) -> EmbeddingCache:
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = EmbeddingCache(maxsize)
    return _embedding_cache
```

### Step 3: Add RerankCache to cache.py
**File**: `d:/NCKH_2025/rag_vi_cpu_full/core/cache.py`

```python
# Add after EmbeddingCache:

class RerankCache:
    """Cache for reranker scores (query, doc_hash) -> score."""

    def __init__(self, maxsize: int = 10000, ttl: int = 3600):
        self.maxsize = maxsize
        self.ttl = ttl
        if TTLCache is not None:
            self._cache = TTLCache(maxsize=maxsize, ttl=ttl)
        else:
            self._cache: Dict[str, Tuple[float, float]] = {}  # key -> (score, timestamp)
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0

    def _make_key(self, query: str, doc_text: str) -> str:
        q_hash = hashlib.md5(query.encode()).hexdigest()[:8]
        d_hash = hashlib.md5(doc_text.encode()).hexdigest()[:8]
        return f"{q_hash}:{d_hash}"

    def get(self, query: str, doc_text: str) -> Optional[float]:
        key = self._make_key(query, doc_text)
        with self._lock:
            if key in self._cache:
                self.hits += 1
                if TTLCache is not None:
                    return self._cache[key]
                else:
                    score, ts = self._cache[key]
                    if time.time() - ts < self.ttl:
                        return score
                    del self._cache[key]
            self.misses += 1
            return None

    def put(self, query: str, doc_text: str, score: float) -> None:
        key = self._make_key(query, doc_text)
        with self._lock:
            if TTLCache is not None:
                self._cache[key] = score
            else:
                if len(self._cache) >= self.maxsize:
                    # Simple eviction: remove oldest 20%
                    sorted_keys = sorted(self._cache.keys(),
                                        key=lambda k: self._cache[k][1])
                    for k in sorted_keys[:len(sorted_keys)//5]:
                        del self._cache[k]
                self._cache[key] = (score, time.time())

    def get_batch(self, query: str, doc_texts: List[str]) -> Tuple[List[Optional[float]], List[int]]:
        """Get cached scores, return (scores, uncached_indices)."""
        scores = []
        uncached = []
        for i, doc in enumerate(doc_texts):
            score = self.get(query, doc)
            scores.append(score)
            if score is None:
                uncached.append(i)
        return scores, uncached

    def put_batch(self, query: str, doc_texts: List[str], scores: List[float]) -> None:
        for doc, score in zip(doc_texts, scores):
            self.put(query, doc, score)

# Singleton
_rerank_cache: Optional[RerankCache] = None

def get_rerank_cache(maxsize: int = 10000, ttl: int = 3600) -> RerankCache:
    global _rerank_cache
    if _rerank_cache is None:
        _rerank_cache = RerankCache(maxsize, ttl)
    return _rerank_cache
```

### Step 4: Integrate embedding cache in hybrid_search
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# At top, add import:
from core.cache import get_embedding_cache

# In hybrid_search() around L803:
def hybrid_search(...):
    # ... existing code ...

    # Replace direct encode with cached version:
    emb_cache = get_embedding_cache()
    cached_emb = emb_cache.get(q_aug)
    if cached_emb is not None:
        q_emb = cached_emb.reshape(1, -1)
        rag_logger.step_debugging("Embedding cache HIT")
    else:
        q_emb = emb_model.encode([q_aug], normalize_embeddings=True).astype("float32")
        emb_cache.put(q_aug, q_emb[0])
        rag_logger.step_debugging("Embedding cache MISS")
```

### Step 5: Integrate rerank cache in rerank_passages
**File**: `d:/NCKH_2025/rag_vi_cpu_full/index_and_run.py`

```python
# At top, add import:
from core.cache import get_rerank_cache

# In rerank_passages() around L1070:
def rerank_passages(query, passages, top_k=5, session_id=None, min_score=0.15):
    rag_logger.start_timer("reranking")
    rr = load_reranker()
    if rr is None or not passages:
        return passages[:top_k]

    # Check cache first
    rerank_cache = get_rerank_cache()
    doc_texts = [p["text"] for p in passages]
    cached_scores, uncached_indices = rerank_cache.get_batch(query, doc_texts)

    if not uncached_indices:
        # All cached
        rag_logger.step_debugging(f"Rerank cache HIT for all {len(passages)} passages")
        for p, s in zip(passages, cached_scores):
            p["rerank_score"] = s
    else:
        # Compute only uncached
        uncached_pairs = [(query, doc_texts[i]) for i in uncached_indices]
        new_scores = rr.compute_score(uncached_pairs, normalize=True)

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
            f"Rerank cache: {len(passages)-len(uncached_indices)} hits, {len(uncached_indices)} computed"
        )

    # ... rest unchanged (filtering and sorting)
```

### Step 6: Add cache stats endpoint
**File**: `d:/NCKH_2025/rag_vi_cpu_full/routes/api_v1.py`

```python
# Add endpoint:
@router.get("/cache/stats")
def get_cache_stats():
    from core.cache import get_cache, get_embedding_cache, get_rerank_cache
    return {
        "response_cache": get_cache().get_stats(),
        "embedding_cache": get_embedding_cache().get_stats(),
        "rerank_cache": get_rerank_cache().get_stats(),
    }
```

## Success Criteria
- [ ] EmbeddingCache implemented and integrated
- [ ] RerankCache implemented and integrated
- [ ] Semantic threshold lowered to 0.88
- [ ] Cache stats endpoint working
- [ ] 50%+ reduction in latency for repeated queries
- [ ] All existing tests pass

## Validation Commands
```bash
# Run tests
pytest tests/ -v

# Test cache behavior
curl -X POST http://localhost:8686/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "điều kiện giảng viên chính", "kb": "default"}'
# Run twice, second should be faster

# Check cache stats
curl http://localhost:8686/api/v1/cache/stats
```

## Risk Assessment
- **Risk Level**: Low-Medium
- **Rollback**: Set CACHE_ENABLED=false
- **Side Effects**: Memory usage increase (~300MB for full cache)
- **Mitigation**: Monitor memory, adjust maxsize if needed

## Unresolved Questions
1. Optimal semantic threshold for Vietnamese - needs A/B testing
2. Cache eviction strategy under memory pressure
3. Whether to persist cache to disk on shutdown
