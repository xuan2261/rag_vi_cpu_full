"""
RAG Response Caching Module
Two-tier cache: ExactQueryCache (hash) + SemanticCache (embedding similarity)
"""

import hashlib
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .config_values import get_config

try:
    from cachetools import TTLCache
except ImportError:
    # Fallback to simple dict if cachetools not installed
    TTLCache = None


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
        enabled: bool = True,
    ):
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self.semantic_threshold = semantic_threshold
        self.embedding_model = embedding_model
        self.enabled = enabled

        # Tier 1: Exact match cache
        if TTLCache is not None:
            self._exact_cache: Dict = TTLCache(maxsize=max_entries, ttl=ttl_seconds)
        else:
            self._exact_cache: Dict = {}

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
        if not self.enabled:
            return None, "disabled"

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
        if not self.enabled:
            return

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
                # Evict old entries BEFORE adding new one
                if len(self._semantic_entries) >= self.max_entries:
                    self._evict_semantic()

                self._semantic_entries.append(entry)
                self._rebuild_semantic_index()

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
            k for k, v in list(self._exact_cache.items())
            if hasattr(v, 'kb') and v.kb == kb
        ]
        for k in keys_to_remove:
            try:
                del self._exact_cache[k]
            except KeyError:
                pass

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
                "enabled": self.enabled,
                "exact_hits": self.stats.exact_hits,
                "semantic_hits": self.stats.semantic_hits,
                "misses": self.stats.misses,
                "total_queries": self.stats.total_queries,
                "hit_rate": round(self.stats.hit_rate, 4),
                "invalidations": self.stats.invalidations,
                "exact_cache_size": len(self._exact_cache),
                "semantic_cache_size": len(self._semantic_entries),
            }


# Singleton instance
_cache_instance: Optional[RAGCache] = None
_cache_lock = threading.Lock()


def get_cache(embedding_model=None, **kwargs) -> RAGCache:
    """Get or create singleton cache instance using config values."""
    global _cache_instance
    with _cache_lock:
        if _cache_instance is None:
            config = get_config()
            # Use config values with kwargs overrides
            cache_kwargs = {
                "max_entries": getattr(config, "CACHE_MAX_ENTRIES", 1000),
                "ttl_seconds": getattr(config, "CACHE_TTL_SECONDS", 86400),
                "semantic_threshold": getattr(config, "CACHE_SEMANTIC_THRESHOLD", 0.88),
                "enabled": getattr(config, "CACHE_ENABLED", True),
            }
            cache_kwargs.update(kwargs)  # Allow overrides
            _cache_instance = RAGCache(
                embedding_model=embedding_model,
                **cache_kwargs
            )
        elif embedding_model is not None and _cache_instance.embedding_model is None:
            _cache_instance.embedding_model = embedding_model
        return _cache_instance


def reset_cache() -> None:
    """Reset cache instance (for testing)."""
    global _cache_instance
    with _cache_lock:
        if _cache_instance:
            _cache_instance.invalidate_all()
        _cache_instance = None


# =============================================================================
#                    Phase 2: Enhanced Caching Layer
# =============================================================================


class EmbeddingCache:
    """
    LRU cache for text embeddings.
    Thread-safe with stats tracking.
    """

    def __init__(self, maxsize: int = 5000):
        self.maxsize = maxsize
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()  # LRU via OrderedDict
        self._lock = threading.RLock()

        # Stats
        self._hits = 0
        self._misses = 0

    def _make_key(self, text: str) -> str:
        """Generate cache key from text using SHA256 hash."""
        normalized = text.strip().lower()
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def get(self, text: str) -> Optional[np.ndarray]:
        """Get cached embedding for text."""
        key = self._make_key(text)
        with self._lock:
            if key in self._cache:
                self._hits += 1
                # Move to end for LRU (O(1) operation)
                self._cache.move_to_end(key)
                return self._cache[key]
            self._misses += 1
            return None

    def put(self, text: str, embedding: np.ndarray) -> None:
        """Store embedding in cache."""
        key = self._make_key(text)
        with self._lock:
            # If key exists, move to end
            if key in self._cache:
                self._cache.move_to_end(key)
                self._cache[key] = embedding
                return

            # Evict oldest if at capacity (O(1) with popitem)
            while len(self._cache) >= self.maxsize:
                self._cache.popitem(last=False)

            self._cache[key] = embedding

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            return {
                "type": "embedding_cache",
                "size": len(self._cache),
                "maxsize": self.maxsize,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(self._hits / total, 4) if total > 0 else 0.0,
            }

    def clear(self) -> None:
        """Clear all cached embeddings."""
        with self._lock:
            self._cache.clear()


class RerankCache:
    """
    TTL-based cache for rerank scores.
    Key format: "{query_hash}:{doc_hash}" -> score
    Thread-safe with batch operations.
    """

    def __init__(self, maxsize: int = 10000, ttl_seconds: int = 1800):
        self.maxsize = maxsize
        self.ttl_seconds = ttl_seconds
        self._lock = threading.RLock()

        # Use TTLCache if available, else fallback to dict with manual TTL
        if TTLCache is not None:
            self._cache: Dict = TTLCache(maxsize=maxsize, ttl=ttl_seconds)
        else:
            self._cache: Dict[str, Tuple[float, float]] = {}  # key -> (score, timestamp)

        self._has_ttlcache = TTLCache is not None

        # Stats
        self._hits = 0
        self._misses = 0

    def _make_key(self, query: str, doc_text: str) -> str:
        """Generate cache key from query and document."""
        q_hash = hashlib.sha256(query.strip().lower().encode()).hexdigest()[:16]
        d_hash = hashlib.sha256(doc_text.strip().encode()).hexdigest()[:16]
        return f"{q_hash}:{d_hash}"

    def _is_expired(self, timestamp: float) -> bool:
        """Check if entry is expired (for non-TTLCache fallback)."""
        return time.time() - timestamp > self.ttl_seconds

    def get(self, query: str, doc_text: str) -> Optional[float]:
        """Get cached rerank score."""
        key = self._make_key(query, doc_text)
        with self._lock:
            if key in self._cache:
                if self._has_ttlcache:
                    self._hits += 1
                    return self._cache[key]
                else:
                    score, timestamp = self._cache[key]
                    if not self._is_expired(timestamp):
                        self._hits += 1
                        return score
                    else:
                        del self._cache[key]
            self._misses += 1
            return None

    def put(self, query: str, doc_text: str, score: float) -> None:
        """Store rerank score in cache."""
        key = self._make_key(query, doc_text)
        with self._lock:
            if self._has_ttlcache:
                self._cache[key] = score
            else:
                # Manual eviction for fallback
                if len(self._cache) >= self.maxsize:
                    # Remove oldest entries
                    sorted_items = sorted(self._cache.items(), key=lambda x: x[1][1])
                    for old_key, _ in sorted_items[:len(self._cache) // 4]:
                        del self._cache[old_key]
                self._cache[key] = (score, time.time())

    def batch_get(self, query: str, doc_texts: List[str]) -> Dict[int, float]:
        """
        Batch get rerank scores.
        Returns dict of {index: score} for cache hits.
        """
        results = {}
        for i, doc_text in enumerate(doc_texts):
            score = self.get(query, doc_text)
            if score is not None:
                results[i] = score
        return results

    def batch_put(self, query: str, doc_texts: List[str], scores: List[float]) -> None:
        """Batch store rerank scores."""
        for doc_text, score in zip(doc_texts, scores):
            self.put(query, doc_text, score)

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            return {
                "type": "rerank_cache",
                "size": len(self._cache),
                "maxsize": self.maxsize,
                "ttl_seconds": self.ttl_seconds,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(self._hits / total, 4) if total > 0 else 0.0,
                "using_ttlcache": self._has_ttlcache,
            }

    def clear(self) -> None:
        """Clear all cached scores."""
        with self._lock:
            self._cache.clear()


# Singleton instances for enhanced caches
_embedding_cache: Optional[EmbeddingCache] = None
_rerank_cache: Optional[RerankCache] = None
_enhanced_cache_lock = threading.Lock()


def get_embedding_cache() -> EmbeddingCache:
    """Get or create singleton EmbeddingCache instance."""
    global _embedding_cache
    with _enhanced_cache_lock:
        if _embedding_cache is None:
            config = get_config()
            maxsize = getattr(config, "CACHE_EMBEDDING_SIZE", 5000)
            _embedding_cache = EmbeddingCache(maxsize=maxsize)
        return _embedding_cache


def get_rerank_cache() -> RerankCache:
    """Get or create singleton RerankCache instance."""
    global _rerank_cache
    with _enhanced_cache_lock:
        if _rerank_cache is None:
            config = get_config()
            maxsize = getattr(config, "CACHE_RERANK_SIZE", 10000)
            ttl = getattr(config, "CACHE_RETRIEVAL_TTL", 1800)
            _rerank_cache = RerankCache(maxsize=maxsize, ttl_seconds=ttl)
        return _rerank_cache


def get_all_cache_stats() -> Dict[str, Any]:
    """Get combined stats from all cache layers."""
    stats = {
        "rag_cache": get_cache().get_stats(),
    }

    # Only include enhanced caches if they've been initialized
    global _embedding_cache, _rerank_cache
    if _embedding_cache is not None:
        stats["embedding_cache"] = _embedding_cache.get_stats()
    if _rerank_cache is not None:
        stats["rerank_cache"] = _rerank_cache.get_stats()

    return stats


def reset_all_caches() -> None:
    """Reset all cache instances (for testing)."""
    global _embedding_cache, _rerank_cache
    reset_cache()  # Reset RAGCache
    with _enhanced_cache_lock:
        if _embedding_cache:
            _embedding_cache.clear()
        _embedding_cache = None
        if _rerank_cache:
            _rerank_cache.clear()
        _rerank_cache = None
