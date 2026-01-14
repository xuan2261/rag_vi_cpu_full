# Caching Strategies for RAG Pipelines

**Date:** 2026-01-12 | **Researcher ID:** afefda2

---

## 1. LRU Cache Implementation in Python

### functools.lru_cache (stdlib)
- Decorator memoizes function calls, stores results in dict
- `maxsize` param controls cache size; `None` = unlimited
- `typed=True` separates cache by arg types (e.g., `f(3)` vs `f(3.0)`)
- Thread-safe; requires hashable arguments
- `functools.cache` (Python 3.9+) = unbounded, faster variant

### cachetools library
- Extends stdlib with LRU, LFU, TTL variants
- `TTLCache(maxsize=100, ttl=300)` - LRU + per-item expiration
- Custom `getsizeof` function for size-based eviction
- More flexible than stdlib for complex scenarios

**Recommendation:** Use `functools.lru_cache` for simple cases; `cachetools.TTLCache` when expiration needed.

Sources: [Python docs](https://docs.python.org/3/library/functools.html), [cachetools](https://cachetools.readthedocs.io/)

---

## 2. Semantic Caching for Embeddings

### Hash-based approach
- Hash query string as cache key
- Fast, exact match only
- Miss rate high for paraphrased queries

### Similarity-based approach
- Store query embeddings in vector DB (FAISS, Redis)
- New query: compute embedding, find nearest neighbor
- Return cached result if similarity > threshold (e.g., cosine > 0.95)
- Bypasses LLM call entirely for semantic duplicates

### Implementation pattern
```python
def semantic_cache_lookup(query_embedding, threshold=0.95):
    distances, indices = faiss_index.search(query_embedding, k=1)
    if distances[0][0] >= threshold:
        return cached_responses[indices[0][0]]
    return None  # cache miss
```

**Benefits:**
- Reduces latency from seconds to milliseconds
- Handles paraphrased queries
- 40-70% hit rate for FAQ-style workloads

Sources: [Medium](https://medium.com), [Upstash](https://upstash.com), [arXiv](https://arxiv.org)

---

## 3. Cache Invalidation Strategies

### TTL-based
- Simple: set expiration time per entry
- Adaptive TTL: stable content = longer TTL, volatile = shorter
- Risk: stale data until expiry

### Event-driven invalidation
- Invalidate on document update/delete in KB
- Requires dependency tracking (query -> doc chunks used)
- Use webhooks or message queues for distributed systems

### Version-based keys
- Include model version in cache key
- Auto-invalidate when embedding model changes
- Pattern: `f"{query_hash}_{model_version}_{kb_version}"`

### Hybrid approach (recommended)
```python
cache_key = f"{semantic_hash}:v{kb_version}:m{model_version}"
cache.set(key, value, ttl=3600)  # TTL as safety net
# Event listener invalidates on KB update
```

Sources: [Milvus](https://milvus.io), [arXiv RAGCache paper](https://arxiv.org)

---

## 4. Memory-Efficient Embedding Caching

### NumPy optimizations
- Use `float32` instead of `float64` (50% memory reduction)
- Contiguous arrays: 4-10x less memory than Python lists
- `np.memmap` for disk-backed arrays exceeding RAM

### Practical patterns
```python
# Memory-efficient embedding storage
embeddings = np.zeros((max_cache_size, embed_dim), dtype=np.float32)

# Disk-backed for large caches
embeddings = np.memmap('cache.dat', dtype='float32',
                        mode='w+', shape=(100000, 768))
```

### Size estimation
- 768-dim float32 embedding = 3KB
- 100K cached embeddings = ~300MB
- 1M cached embeddings = ~3GB (consider memmap)

**Recommendation:**
- < 500K embeddings: in-memory numpy array
- \> 500K: use `np.memmap` or dedicated vector DB

Sources: [NumPy docs](https://numpy.org), [KDnuggets](https://kdnuggets.com)

---

## 5. TTL-Based Cache Expiration Patterns

### In-memory (cachetools)
```python
from cachetools import TTLCache
cache = TTLCache(maxsize=10000, ttl=3600)  # 1 hour
```
- Fast access, volatile (lost on restart)
- Lazy eviction: expired items removed on access or when full

### Distributed (Redis)
```python
import redis
r = redis.Redis()
r.setex(key, 3600, serialized_value)  # 1 hour TTL
```
- Persistent, scalable, shared across processes
- Native TTL support with active expiration

### Tiered TTL strategy
| Content Type | TTL | Rationale |
|--------------|-----|-----------|
| Static KB responses | 24h | Rarely changes |
| Dynamic queries | 1h | Balance freshness/performance |
| User-specific | 15min | Personalization volatility |

### Cold start mitigation
- Pre-warm cache with common queries on startup
- Background job populates cache during low-traffic periods

Sources: [Redis docs](https://redis.io), [cachetools docs](https://cachetools.readthedocs.io/)

---

## Recommended Implementation for This Project

Based on existing codebase analysis:

### Layer 1: Query-level semantic cache
- Store: query embedding + response
- Backend: In-memory dict with FAISS index
- TTL: 1 hour, invalidate on KB rebuild

### Layer 2: Embedding cache
- Cache: document chunk embeddings
- Backend: `functools.lru_cache` on embedding function
- Invalidation: version-based keys

### Layer 3: Retrieval results cache
- Cache: (query_hash, kb_version) -> retrieved chunks
- Backend: `cachetools.TTLCache`
- TTL: 30 minutes

### Estimated impact
- 50-70% reduction in embedding computation
- 30-50% reduction in retrieval latency for repeated queries
- ~200MB additional memory for 50K cached queries

---

## Unresolved Questions

1. **Similarity threshold tuning:** What cosine similarity threshold balances hit rate vs accuracy for Vietnamese queries?
2. **Cache size limits:** Optimal maxsize for production workload? Need usage metrics.
3. **Distributed caching:** Redis needed if scaling to multiple workers, or in-memory sufficient?
4. **Embedding model updates:** How to handle cache warming after model version change?
