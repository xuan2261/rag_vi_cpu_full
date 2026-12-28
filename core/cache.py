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
    cache_scope: str = ""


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


_FILLER_WORDS = frozenset(
    "a oi cho hoi xin toi em anh chi ban minh biet voi thi la gi nao the nhu sao ra a nhe vay "
    "duoc co phai khong can nhung cac mot ve cua o tai trong theo hay va muon de hien nay "
    "quy dinh bao nhieu may".split()
)


def _same_key_terms(query_a: str, query_b: str) -> bool:
    """True when two questions differ only in filler words.

    Embeddings put "Giảng viên chính cần gì?" and "Giảng viên cao cấp cần gì?" very
    close together, so similarity alone would serve the wrong cached answer.
    """
    from .text_pkg.basics import _normalize_vi_for_match, tokenize_vi

    def key(q: str) -> set:
        return {_normalize_vi_for_match(t) for t in tokenize_vi(q)} - _FILLER_WORDS

    return key(query_a) == key(query_b)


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
        self._uses_ttlcache = TTLCache is not None
        if self._uses_ttlcache:
            self._exact_cache: Dict = TTLCache(maxsize=max_entries, ttl=ttl_seconds)
        else:
            self._exact_cache = OrderedDict()

        # Tier 2: Semantic cache
        self._semantic_entries: List[CacheEntry] = []
        self._semantic_embeddings: Optional[np.ndarray] = None

        # KB version tracking
        self._kb_versions: Dict[str, str] = {}

        # Thread safety
        self._lock = threading.RLock()

        # Statistics
        self.stats = CacheStats()

    def _hash_query(self, query: str, kb: str, cache_scope: str = "") -> str:
        """Generate hash key for exact match."""
        normalized = query.strip().lower()
        key = f"{kb}:{cache_scope}:{normalized}"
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
            import logging
            logging.getLogger(__name__).debug("Non-critical: failed to get embedding for cache", exc_info=True)
            return None

    def get(
        self,
        query: str,
        kb: str,
        kb_version: Optional[str] = None,
        cache_scope: str = "",
        query_embedding: Optional[np.ndarray] = None,
        embedding_fn=None,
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

            # Tier 1: Exact match (zero encoding)
            hash_key = self._hash_query(query, kb, cache_scope=cache_scope)
            if hash_key in self._exact_cache:
                entry = self._exact_cache[hash_key]
                if (
                    entry.cache_scope == cache_scope
                    and (entry.kb_version == kb_version or kb_version is None)
                ):
                    entry.hit_count += 1
                    self.stats.exact_hits += 1
                    return entry.response, "exact"

            # Tier 2: Semantic match
            if self._semantic_embeddings is not None and len(self._semantic_entries) > 0:
                if query_embedding is not None:
                    query_emb = np.asarray(query_embedding, dtype=np.float32).reshape(-1)
                elif embedding_fn is not None:
                    try:
                        raw_emb = embedding_fn()
                        query_emb = (
                            np.asarray(raw_emb, dtype=np.float32).reshape(-1)
                            if raw_emb is not None
                            else None
                        )
                    except Exception:
                        import logging
                        logging.getLogger(__name__).debug(
                            "Non-critical: failed to get embedding from embedding_fn",
                            exc_info=True,
                        )
                        query_emb = None
                else:
                    query_emb = self._get_embedding(query)
                if query_emb is not None:
                    # Skip semantic lookup if stored embeddings have a different dimension
                    if (
                        self._semantic_embeddings.ndim != 2
                        or self._semantic_embeddings.shape[1] != query_emb.shape[0]
                    ):
                        self.stats.misses += 1
                        return None, "miss"
                    # Cosine similarity (embeddings are normalized)
                    similarities = np.dot(self._semantic_embeddings, query_emb)
                    max_idx = np.argmax(similarities)
                    max_sim = similarities[max_idx]

                    if max_sim >= self.semantic_threshold:
                        entry = self._semantic_entries[max_idx]
                        if (
                            entry.kb == kb
                            and entry.cache_scope == cache_scope
                            and (entry.kb_version == kb_version or kb_version is None)
                            and _same_key_terms(query, entry.query)
                        ):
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
        cache_scope: str = "",
        query_embedding: Optional[np.ndarray] = None,
    ) -> None:
        """Store response in cache."""
        if not self.enabled:
            return

        safe_response = dict(response)
        safe_response.pop("session_id", None)
        safe_response.pop("debug", None)

        with self._lock:
            # Update KB version
            self._kb_versions[kb] = kb_version

            # Create entry
            if query_embedding is not None:
                embedding = np.asarray(query_embedding, dtype=np.float32).reshape(-1)
            else:
                embedding = self._get_embedding(query)
            entry = CacheEntry(
                query=query,
                response=safe_response,
                kb=kb,
                kb_version=kb_version,
                created_at=time.time(),
                embedding=embedding,
                cache_scope=cache_scope,
            )

            # Store in exact cache (enforce max_entries when TTLCache is unavailable)
            hash_key = self._hash_query(query, kb, cache_scope=cache_scope)
            if not self._uses_ttlcache:
                if self.max_entries <= 0:
                    return
                if hash_key in self._exact_cache and isinstance(self._exact_cache, OrderedDict):
                    self._exact_cache.move_to_end(hash_key)
                else:
                    while len(self._exact_cache) >= self.max_entries:
                        if isinstance(self._exact_cache, OrderedDict):
                            self._exact_cache.popitem(last=False)
                        else:
                            del self._exact_cache[next(iter(self._exact_cache))]
            self._exact_cache[hash_key] = entry

            # Store in semantic cache (if embedding available)
            if embedding is not None:
                # Reset stale semantic vectors if embedding width changed (e.g., model swap)
                if (
                    self._semantic_embeddings is not None
                    and self._semantic_embeddings.ndim == 2
                    and self._semantic_embeddings.shape[1] != embedding.shape[0]
                ):
                    self._semantic_entries.clear()
                    self._semantic_embeddings = None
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
#                    (Classes extracted to core/embedding_rerank_cache.py)
# =============================================================================

# Re-export for backward compatibility
from core.embedding_rerank_cache import EmbeddingCache, RerankCache  # noqa: F401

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
