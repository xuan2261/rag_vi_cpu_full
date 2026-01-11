# RAG Caching Strategies Research

## 1. Query Caching (Exact Match)

**Pattern**: Hash query string -> lookup in cache -> return cached response

```python
from cachetools import TTLCache
import hashlib

class ExactQueryCache:
    def __init__(self, maxsize=1000, ttl=3600):
        self.cache = TTLCache(maxsize=maxsize, ttl=ttl)

    def _hash(self, query: str, kb_id: str) -> str:
        return hashlib.md5(f"{query}:{kb_id}".encode()).hexdigest()

    def get(self, query: str, kb_id: str):
        return self.cache.get(self._hash(query, kb_id))

    def set(self, query: str, kb_id: str, response):
        self.cache[self._hash(query, kb_id)] = response
```

**Recommendation**: Use for FAQ-style systems with repetitive queries.

---

## 2. Semantic Caching (Embedding Similarity)

**Threshold Tuning Guidelines**:
| Threshold | Use Case | Trade-off |
|-----------|----------|-----------|
| 0.95+ | High precision required | Low hit rate, accurate |
| 0.90 | Balanced (recommended start) | Good balance |
| 0.85 | High traffic, cost savings | Risk of false positives |
| <0.80 | Not recommended | Too many incorrect matches |

**Implementation with FAISS**:
```python
import faiss
import numpy as np

class SemanticCache:
    def __init__(self, dim=1024, threshold=0.90):
        self.index = faiss.IndexFlatIP(dim)  # Inner product for cosine
        self.responses = []
        self.threshold = threshold

    def search(self, query_embedding: np.ndarray):
        if self.index.ntotal == 0:
            return None
        scores, indices = self.index.search(query_embedding.reshape(1, -1), 1)
        if scores[0][0] >= self.threshold:
            return self.responses[indices[0][0]]
        return None

    def add(self, embedding: np.ndarray, response):
        faiss.normalize_L2(embedding.reshape(1, -1))
        self.index.add(embedding.reshape(1, -1))
        self.responses.append(response)
```

---

## 3. LRU vs TTL Eviction

| Strategy | Pros | Cons | Best For |
|----------|------|------|----------|
| **LRU** | Keeps popular items | Stale data possible | Static KB |
| **TTL** | Guarantees freshness | May evict popular items | Dynamic KB |
| **LRU+TTL** | Best of both | More complex | Production RAG |

**Recommendation**: Use `TTLCache` from cachetools (combines both).

---

## 4. Cache Invalidation on KB Updates

**Strategies**:
1. **Full invalidation**: Clear all cache on any KB change (simple, safe)
2. **Document-level**: Track doc_id -> cache entries mapping, invalidate affected
3. **Version-based**: Store KB version with cache, reject mismatched versions

**Recommended Pattern**:
```python
class KBVersionedCache:
    def __init__(self):
        self.cache = {}
        self.kb_versions = {}  # kb_id -> version

    def get(self, query_hash, kb_id, current_version):
        if self.kb_versions.get(kb_id) != current_version:
            self._invalidate_kb(kb_id)
            return None
        return self.cache.get((query_hash, kb_id))

    def on_kb_update(self, kb_id, new_version):
        self.kb_versions[kb_id] = new_version
        self._invalidate_kb(kb_id)
```

---

## 5. Python Libraries Comparison

| Library | Type | Persistence | Best For |
|---------|------|-------------|----------|
| **cachetools** | In-memory | No | Simple, fast, single-process |
| **diskcache** | Disk-based | Yes | Large cache, persistence needed |
| **GPTCache** | Semantic | Optional | Full LLM caching solution |
| **Redis** | External | Yes | Distributed, multi-process |

**Recommendations for this project**:
- **Phase 1**: `cachetools.TTLCache` - zero dependencies, fits current architecture
- **Phase 2**: `diskcache` if persistence needed across restarts
- **Phase 3**: Consider GPTCache for full semantic caching

---

## Implementation Recommendation for HVHQ RAG

```python
# Hybrid approach: Exact + Semantic cache
from cachetools import TTLCache

class HybridRAGCache:
    def __init__(self, exact_size=500, semantic_size=200, ttl=1800):
        self.exact_cache = TTLCache(maxsize=exact_size, ttl=ttl)
        self.semantic_cache = SemanticCache(threshold=0.92)
        self.kb_version = {}

    def lookup(self, query, query_embedding, kb_id, kb_version):
        # Check KB version first
        if self.kb_version.get(kb_id) != kb_version:
            self.invalidate_kb(kb_id)

        # Try exact match first (fast)
        exact_key = f"{hash(query)}:{kb_id}"
        if exact_key in self.exact_cache:
            return self.exact_cache[exact_key], "exact"

        # Try semantic match (slower but catches paraphrases)
        semantic_result = self.semantic_cache.search(query_embedding)
        if semantic_result:
            return semantic_result, "semantic"

        return None, None
```

---

## Sources
- [Medium - RAG Caching Strategies](https://medium.com)
- [Redis Semantic Cache](https://redis.io)
- [GPTCache GitHub](https://github.com/zilliz-pub/GPTCache)
- [Zilliz GPTCache](https://zilliz.com)
