"""
Enhanced Caching Layer: EmbeddingCache (LRU) and RerankCache (TTL)
Extracted from core/cache.py for file size reduction.

EmbeddingCache: LRU cache for text embeddings with OrderedDict.
RerankCache: TTL-based cache for rerank scores with batch operations.
"""

import hashlib
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    from cachetools import TTLCache
except ImportError:
    TTLCache = None


class EmbeddingCache:
    """
    LRU cache for text embeddings.
    Thread-safe with stats tracking.
    """

    supports_model_id = True

    def __init__(self, maxsize: int = 5000):
        self.maxsize = maxsize
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()  # LRU via OrderedDict
        self._lock = threading.RLock()

        # Stats
        self._hits = 0
        self._misses = 0

    def _make_key(self, text: str, model_id: str = "") -> str:
        """Generate cache key from model_id and text using SHA256 hash."""
        normalized = text.strip().lower()
        key_src = f"{model_id}:{normalized}" if model_id else normalized
        return hashlib.sha256(key_src.encode()).hexdigest()[:16]

    def get(self, text: str, model_id: str = "") -> Optional[np.ndarray]:
        """Get cached embedding for text."""
        key = self._make_key(text, model_id=model_id)
        with self._lock:
            if key in self._cache:
                self._hits += 1
                # Move to end for LRU (O(1) operation)
                self._cache.move_to_end(key)
                return self._cache[key]
            self._misses += 1
            return None

    def put(self, text: str, embedding: np.ndarray, model_id: str = "") -> None:
        """Store embedding in cache."""
        key = self._make_key(text, model_id=model_id)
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
    Key format: "{query_hash}:{doc_hash}" or "{model_hash}:{query_hash}:{doc_hash}" -> score
    Thread-safe with batch operations.
    """

    supports_model_id = True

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

    def _make_key(self, query: str, doc_text: str, model_id: str = "") -> str:
        """Generate cache key from optional model_id, query, and document."""
        q_hash = hashlib.sha256(query.strip().lower().encode()).hexdigest()[:16]
        d_hash = hashlib.sha256(doc_text.strip().encode()).hexdigest()[:16]
        if model_id:
            m_hash = hashlib.sha256(model_id.encode()).hexdigest()[:8]
            return f"{m_hash}:{q_hash}:{d_hash}"
        return f"{q_hash}:{d_hash}"

    def _is_expired(self, timestamp: float) -> bool:
        """Check if entry is expired (for non-TTLCache fallback)."""
        return time.time() - timestamp > self.ttl_seconds

    def get(self, query: str, doc_text: str, model_id: str = "") -> Optional[float]:
        """Get cached rerank score."""
        key = self._make_key(query, doc_text, model_id=model_id)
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

    def put(self, query: str, doc_text: str, score: float, model_id: str = "") -> None:
        """Store rerank score in cache."""
        key = self._make_key(query, doc_text, model_id=model_id)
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

    def batch_get(self, query: str, doc_texts: List[str], model_id: str = "") -> Dict[int, float]:
        """
        Batch get rerank scores.
        Returns dict of {index: score} for cache hits.
        """
        results = {}
        for i, doc_text in enumerate(doc_texts):
            score = self.get(query, doc_text, model_id=model_id)
            if score is not None:
                results[i] = score
        return results

    def batch_put(
        self, query: str, doc_texts: List[str], scores: List[float], model_id: str = ""
    ) -> None:
        """Batch store rerank scores."""
        for doc_text, score in zip(doc_texts, scores):
            self.put(query, doc_text, score, model_id=model_id)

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
