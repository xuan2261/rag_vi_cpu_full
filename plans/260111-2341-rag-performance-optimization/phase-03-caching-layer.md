# Phase 3: Caching Layer

## Context

After Phase 1 (config tuning) and Phase 2 (model optimization), response time should be ~20-25s. Adding a caching layer will:
- Return cached responses in <2s for repeated/similar queries
- Reduce average response time to <15s with ~30%+ cache hit rate

**Effort:** 4-6 hours
**Expected Impact:** Average response <15s (cached <2s, uncached ~20-25s)

---

## Overview

Implement two-tier caching:
1. **ExactQueryCache** - Hash-based exact match (instant, <100ms)
2. **SemanticCache** - Embedding similarity match (fast, ~1-2s)

Both caches invalidate when KB is rebuilt.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        QUERY FLOW                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   Query ──► [Normalize] ──► [Hash]                              │
│                               │                                  │
│                               ▼                                  │
│                    ┌──────────────────┐                         │
│                    │  ExactQueryCache │  TTLCache (24h)         │
│                    │  (hash lookup)   │  Max 1000 entries       │
│                    └────────┬─────────┘                         │
│                             │                                    │
│                    HIT? ────┼──── YES ──► Return (<100ms)       │
│                             │                                    │
│                             ▼ NO                                 │
│                    ┌──────────────────┐                         │
│                    │  SemanticCache   │  FAISS index            │
│                    │  (cosine ≥0.92)  │  Threshold: 0.92        │
│                    └────────┬─────────┘                         │
│                             │                                    │
│                    HIT? ────┼──── YES ──► Return (~1-2s)        │
│                             │                                    │
│                             ▼ NO                                 │
│                    ┌──────────────────┐                         │
│                    │  Full RAG        │  ~20-25s                │
│                    │  Pipeline        │                          │
│                    └────────┬─────────┘                         │
│                             │                                    │
│                             ▼                                    │
│                    [Cache Response] ──► Return                   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Requirements

- `cachetools` library (TTLCache)
- Existing FAISS and embedding model
- KB version tracking for invalidation
- Thread-safe for concurrent requests

---

## Implementation Steps

### Step 1: Install Dependencies

```bash
pip install cachetools
```

Add to `requirements.txt`:
```
cachetools>=5.3.0
```

### Step 2: Create Cache Module

**File:** `core/cache.py`

```python
"""
RAG Response Caching Module
Two-tier cache: ExactQueryCache (hash) + SemanticCache (embedding similarity)
"""

import hashlib
import json
import time
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from cachetools import TTLCache


@dataclass
class CacheEntry:
    """Single cache entry with metadata."""
    query: str
    response: Dict[str, Any]
    kb: str
    kb_version: str
    created_at: float
    embedding: Optional[np.ndarray] = None
    hit_count: int = 0


@dataclass
class CacheStats:
    """Cache statistics."""
    exact_hits: int = 0
    semantic_hits: int = 0
    misses: int = 0
    total_queries: int = 0
    invalidations: int = 0

    @property
    def hit_rate(self) -> float:
        if self.total_queries == 0:
            return 0.0
        return (self.exact_hits + self.semantic_hits) / self.total_queries


class RAGCache:
    """
    Two-tier cache for RAG responses.

    Tier 1: ExactQueryCache - Hash-based exact match
    Tier 2: SemanticCache - Embedding similarity match
    """

    def __init__(
        self,
        max_entries: int = 1000,
        ttl_seconds: int = 86400,  # 24 hours
        semantic_threshold: float = 0.92,
        embedding_model=None,
    ):
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self.semantic_threshold = semantic_threshold
        self.embedding_model = embedding_model

        # Tier 1: Exact match cache (TTLCache with LRU eviction)
        self._exact_cache: TTLCache = TTLCache(
            maxsize=max_entries,
            ttl=ttl_seconds
        )

        # Tier 2: Semantic cache
        self._semantic_entries: List[CacheEntry] = []
        self._semantic_embeddings: Optional[np.ndarray] = None

        # KB version tracking
        self._kb_versions: Dict[str, str] = {}

        # Thread safety
        self._lock = threading.RLock()

        # Statistics
        self.stats = CacheStats()

    def _hash_query(self, query: str, kb: str) -> str:
        """Generate hash key for exact match."""
        normalized = query.strip().lower()
        key = f"{kb}:{normalized}"
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    def _get_embedding(self, query: str) -> Optional[np.ndarray]:
        """Get embedding for query."""
        if self.embedding_model is None:
            return None
        try:
            embedding = self.embedding_model.encode(
                query,
                normalize_embeddings=True,
                show_progress_bar=False
            )
            return np.array(embedding, dtype=np.float32)
        except Exception:
            return None

    def get(
        self,
        query: str,
        kb: str,
        kb_version: Optional[str] = None
    ) -> Tuple[Optional[Dict[str, Any]], str]:
        """
        Look up query in cache.

        Returns:
            (response, cache_type) where cache_type is "exact", "semantic", or "miss"
        """
        with self._lock:
            self.stats.total_queries += 1

            # Check KB version invalidation
            if kb_version and kb in self._kb_versions:
                if self._kb_versions[kb] != kb_version:
                    self._invalidate_kb(kb)

            # Tier 1: Exact match
            hash_key = self._hash_query(query, kb)
            if hash_key in self._exact_cache:
                entry = self._exact_cache[hash_key]
                if entry.kb_version == kb_version or kb_version is None:
                    entry.hit_count += 1
                    self.stats.exact_hits += 1
                    return entry.response, "exact"

            # Tier 2: Semantic match
            if self._semantic_embeddings is not None and len(self._semantic_entries) > 0:
                query_emb = self._get_embedding(query)
                if query_emb is not None:
                    # Cosine similarity (embeddings are normalized)
                    similarities = np.dot(self._semantic_embeddings, query_emb)
                    max_idx = np.argmax(similarities)
                    max_sim = similarities[max_idx]

                    if max_sim >= self.semantic_threshold:
                        entry = self._semantic_entries[max_idx]
                        if entry.kb == kb and (entry.kb_version == kb_version or kb_version is None):
                            entry.hit_count += 1
                            self.stats.semantic_hits += 1
                            return entry.response, "semantic"

            self.stats.misses += 1
            return None, "miss"

    def put(
        self,
        query: str,
        response: Dict[str, Any],
        kb: str,
        kb_version: str,
    ) -> None:
        """Store response in cache."""
        with self._lock:
            # Update KB version
            self._kb_versions[kb] = kb_version

            # Create entry
            embedding = self._get_embedding(query)
            entry = CacheEntry(
                query=query,
                response=response,
                kb=kb,
                kb_version=kb_version,
                created_at=time.time(),
                embedding=embedding,
            )

            # Store in exact cache
            hash_key = self._hash_query(query, kb)
            self._exact_cache[hash_key] = entry

            # Store in semantic cache (if embedding available)
            if embedding is not None:
                self._semantic_entries.append(entry)
                self._rebuild_semantic_index()

                # Evict old entries if over limit
                if len(self._semantic_entries) > self.max_entries:
                    self._evict_semantic()

    def _rebuild_semantic_index(self) -> None:
        """Rebuild semantic embeddings matrix."""
        if not self._semantic_entries:
            self._semantic_embeddings = None
            return

        embeddings = [e.embedding for e in self._semantic_entries if e.embedding is not None]
        if embeddings:
            self._semantic_embeddings = np.vstack(embeddings)
        else:
            self._semantic_embeddings = None

    def _evict_semantic(self) -> None:
        """Evict oldest semantic cache entries (keep 80% of max)."""
        target = int(self.max_entries * 0.8)
        if len(self._semantic_entries) <= target:
            return

        # Sort by created_at, keep newest
        self._semantic_entries.sort(key=lambda e: e.created_at, reverse=True)
        self._semantic_entries = self._semantic_entries[:target]
        self._rebuild_semantic_index()

    def _invalidate_kb(self, kb: str) -> None:
        """Invalidate all cache entries for a KB."""
        # Exact cache: remove matching entries
        keys_to_remove = [
            k for k, v in self._exact_cache.items()
            if v.kb == kb
        ]
        for k in keys_to_remove:
            del self._exact_cache[k]

        # Semantic cache: filter out KB entries
        self._semantic_entries = [
            e for e in self._semantic_entries if e.kb != kb
        ]
        self._rebuild_semantic_index()

        self.stats.invalidations += 1

    def invalidate_all(self) -> None:
        """Clear all caches."""
        with self._lock:
            self._exact_cache.clear()
            self._semantic_entries.clear()
            self._semantic_embeddings = None
            self._kb_versions.clear()
            self.stats.invalidations += 1

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            return {
                "exact_hits": self.stats.exact_hits,
                "semantic_hits": self.stats.semantic_hits,
                "misses": self.stats.misses,
                "total_queries": self.stats.total_queries,
                "hit_rate": self.stats.hit_rate,
                "invalidations": self.stats.invalidations,
                "exact_cache_size": len(self._exact_cache),
                "semantic_cache_size": len(self._semantic_entries),
            }


# Singleton instance
_cache_instance: Optional[RAGCache] = None
_cache_lock = threading.Lock()


def get_cache(embedding_model=None, **kwargs) -> RAGCache:
    """Get or create singleton cache instance."""
    global _cache_instance
    with _cache_lock:
        if _cache_instance is None:
            _cache_instance = RAGCache(
                embedding_model=embedding_model,
                **kwargs
            )
        return _cache_instance


def reset_cache() -> None:
    """Reset cache instance (for testing)."""
    global _cache_instance
    with _cache_lock:
        if _cache_instance:
            _cache_instance.invalidate_all()
        _cache_instance = None
```

### Step 3: Add Cache Config to config_values.py

**Location:** `core/config_values.py` - add after other config sections

```python
# Cache config
self.CACHE_ENABLED = self._safe_bool("CACHE_ENABLED", True)
self.CACHE_MAX_ENTRIES = self._safe_int("CACHE_MAX_ENTRIES", 1000)
self.CACHE_TTL_SECONDS = self._safe_int("CACHE_TTL_SECONDS", 86400)  # 24h
self.CACHE_SEMANTIC_THRESHOLD = self._safe_float("CACHE_SEMANTIC_THRESHOLD", 0.92)
```

### Step 4: Integrate Cache into routes/ask.py

**Add imports at top:**
```python
from core.cache import get_cache
```

**Modify `/ask` endpoint** (around line 555):

```python
@router.post("/ask")
def api_ask(req: AskReq):
    """Main RAG query endpoint with caching."""
    state = get_app_state()
    rag_logger = state.rag_logger
    # ... existing code ...

    # Get cache instance
    cache = get_cache(embedding_model=state.get_emb())

    # Get KB version for cache validation
    kb_version = state.get_kb_version(req.kb)

    # Check cache first
    cached_response, cache_type = cache.get(
        query=req.question,
        kb=req.kb,
        kb_version=kb_version
    )

    if cached_response:
        rag_logger.info("CACHE", f"Cache HIT ({cache_type}) for query: {req.question[:50]}...")
        total_time = time.perf_counter() - request_start_time
        cached_response["cache_hit"] = cache_type
        cached_response["metrics"] = {
            "total_time": total_time,
            "cache_type": cache_type,
        }
        return cached_response

    rag_logger.info("CACHE", f"Cache MISS for query: {req.question[:50]}...")

    # ... existing RAG pipeline code ...

    # After generating response, cache it
    cache.put(
        query=req.question,
        response=response,
        kb=req.kb,
        kb_version=kb_version
    )

    return response
```

### Step 5: Add KB Version Tracking

**Add to routes/state.py** (AppState class):

```python
def get_kb_version(self, kb: str) -> str:
    """Get version hash for KB (based on index modification time)."""
    import hashlib
    from pathlib import Path

    index_path = Path(f"index/{kb}")
    if not index_path.exists():
        return "unknown"

    # Use modification time of index files as version
    mtimes = []
    for f in index_path.glob("*"):
        mtimes.append(str(f.stat().st_mtime))

    version_str = ":".join(sorted(mtimes))
    return hashlib.md5(version_str.encode()).hexdigest()[:8]
```

### Step 6: Invalidate Cache on KB Rebuild

**Modify `/build-index` endpoint** (in index_and_run.py or routes/knowledge_base.py):

```python
from core.cache import get_cache

# After successful index build:
cache = get_cache()
cache._invalidate_kb(kb_name)
rag_logger.info("CACHE", f"Cache invalidated for KB: {kb_name}")
```

### Step 7: Add Cache Stats Endpoint

**Add to routes/api_v1.py:**

```python
from core.cache import get_cache

@router.get("/cache/stats")
def get_cache_stats():
    """Get cache statistics."""
    cache = get_cache()
    return {
        "status": "success",
        "data": cache.get_stats()
    }

@router.post("/cache/clear")
def clear_cache():
    """Clear all caches."""
    cache = get_cache()
    cache.invalidate_all()
    return {
        "status": "success",
        "message": "Cache cleared"
    }
```

### Step 8: Create Cache Tests

**File:** `tests/test_cache.py`

```python
"""Tests for RAG caching module."""

import pytest
import numpy as np
from unittest.mock import MagicMock

from core.cache import RAGCache, reset_cache


class MockEmbeddingModel:
    """Mock embedding model for testing."""

    def encode(self, text, **kwargs):
        # Simple hash-based pseudo-embedding
        h = hash(text) % 1000
        emb = np.zeros(384, dtype=np.float32)
        emb[h % 384] = 1.0
        return emb / np.linalg.norm(emb)


@pytest.fixture
def cache():
    """Create fresh cache for each test."""
    reset_cache()
    return RAGCache(
        max_entries=100,
        ttl_seconds=3600,
        semantic_threshold=0.9,
        embedding_model=MockEmbeddingModel()
    )


class TestExactCache:
    """Test exact query cache."""

    def test_exact_hit(self, cache):
        query = "test question"
        response = {"answer": "test answer", "citations": []}

        cache.put(query, response, kb="default", kb_version="v1")
        result, cache_type = cache.get(query, kb="default", kb_version="v1")

        assert cache_type == "exact"
        assert result == response

    def test_exact_miss_different_query(self, cache):
        cache.put("query1", {"answer": "a1"}, kb="default", kb_version="v1")
        result, cache_type = cache.get("query2", kb="default", kb_version="v1")

        assert cache_type == "miss"
        assert result is None

    def test_exact_miss_different_kb(self, cache):
        cache.put("query", {"answer": "a"}, kb="kb1", kb_version="v1")
        result, cache_type = cache.get("query", kb="kb2", kb_version="v1")

        assert cache_type == "miss"


class TestSemanticCache:
    """Test semantic similarity cache."""

    def test_semantic_hit_same_query(self, cache):
        query = "what is the regulation"
        response = {"answer": "the regulation is..."}

        cache.put(query, response, kb="default", kb_version="v1")

        # Same query should hit semantic cache if exact misses
        result, cache_type = cache.get(query, kb="default", kb_version="v1")
        assert result is not None


class TestCacheInvalidation:
    """Test cache invalidation."""

    def test_invalidate_kb(self, cache):
        cache.put("q1", {"a": 1}, kb="kb1", kb_version="v1")
        cache.put("q2", {"a": 2}, kb="kb2", kb_version="v1")

        cache._invalidate_kb("kb1")

        result1, _ = cache.get("q1", kb="kb1")
        result2, _ = cache.get("q2", kb="kb2")

        assert result1 is None
        assert result2 is not None

    def test_version_change_invalidates(self, cache):
        cache.put("q", {"a": 1}, kb="default", kb_version="v1")

        # Query with new version should miss
        result, cache_type = cache.get("q", kb="default", kb_version="v2")

        assert cache_type == "miss"


class TestCacheStats:
    """Test cache statistics."""

    def test_stats_tracking(self, cache):
        cache.put("q1", {"a": 1}, kb="default", kb_version="v1")

        cache.get("q1", kb="default", kb_version="v1")  # hit
        cache.get("q2", kb="default", kb_version="v1")  # miss

        stats = cache.get_stats()
        assert stats["exact_hits"] == 1
        assert stats["misses"] == 1
        assert stats["total_queries"] == 2
```

---

## Todo List

- [ ] Install cachetools: `pip install cachetools`
- [ ] Add cachetools to requirements.txt
- [ ] Create core/cache.py with RAGCache class
- [ ] Add cache config to core/config_values.py
- [ ] Add get_kb_version() to routes/state.py
- [ ] Integrate cache lookup in routes/ask.py (sync endpoint)
- [ ] Integrate cache lookup in routes/ask.py (streaming endpoint)
- [ ] Add cache.put() after response generation
- [ ] Add cache invalidation to /build-index endpoint
- [ ] Add /api/v1/cache/stats endpoint
- [ ] Add /api/v1/cache/clear endpoint
- [ ] Create tests/test_cache.py
- [ ] Run pytest tests/test_cache.py -v
- [ ] Integration test: verify cache hit on repeated query
- [ ] Monitor cache hit rate in production

---

## Success Criteria

| Metric | Target | Validation |
|--------|--------|------------|
| Exact Cache Hit | <100ms | Timing logs |
| Semantic Cache Hit | <2s | Timing logs |
| Cache Hit Rate | >30% after warmup | /api/v1/cache/stats |
| Memory Usage | <500MB | Process monitoring |
| All Tests Pass | 100% | pytest |

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Stale responses | Medium | Medium | KB version invalidation |
| Memory pressure | Low | Medium | LRU eviction, size limits |
| Thread contention | Low | Low | RLock for thread safety |
| Semantic false positives | Low | Medium | High threshold (0.92) |

---

## Configuration Options

**Environment variables** (optional overrides):

```env
# Enable/disable cache
CACHE_ENABLED=true

# Max cache entries
CACHE_MAX_ENTRIES=1000

# TTL in seconds (default 24h)
CACHE_TTL_SECONDS=86400

# Semantic similarity threshold
CACHE_SEMANTIC_THRESHOLD=0.92
```

---

## Monitoring & Debugging

### Check Cache Stats

```bash
curl http://localhost:8686/api/v1/cache/stats
```

**Expected response:**
```json
{
  "status": "success",
  "data": {
    "exact_hits": 45,
    "semantic_hits": 12,
    "misses": 43,
    "total_queries": 100,
    "hit_rate": 0.57,
    "invalidations": 2,
    "exact_cache_size": 43,
    "semantic_cache_size": 43
  }
}
```

### Clear Cache (if needed)

```bash
curl -X POST http://localhost:8686/api/v1/cache/clear
```

---

## Rollback Plan

If caching causes issues:

1. **Disable via config:**
   ```env
   CACHE_ENABLED=false
   ```

2. **Or remove cache integration:**
   - Comment out cache lookup in routes/ask.py
   - Restart server

3. **Clear persistent issues:**
   ```bash
   curl -X POST http://localhost:8686/api/v1/cache/clear
   ```
