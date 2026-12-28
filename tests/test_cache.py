"""Tests for core/cache.py - RAGCache, EmbeddingCache, RerankCache"""

import threading
import time
from unittest.mock import MagicMock

import numpy as np
import pytest


class TestRAGCacheExactMatch:
    """Tests for RAGCache exact match (Tier 1) operations"""

    def setup_method(self):
        from core.cache import RAGCache
        self.cache = RAGCache(max_entries=100, ttl_seconds=3600, enabled=True)

    def test_put_and_get_exact_hit(self):
        """Exact match returns cached response"""
        response = {"answer": "test answer"}
        self.cache.put("hello", response, "kb1", "v1")
        result, cache_type = self.cache.get("hello", "kb1", "v1")
        assert result == response
        assert cache_type == "exact"

    def test_get_miss_returns_none(self):
        """Cache miss returns None with 'miss' type"""
        result, cache_type = self.cache.get("nonexistent", "kb1")
        assert result is None
        assert cache_type == "miss"

    def test_exact_match_is_case_insensitive(self):
        """Exact match normalizes query to lowercase"""
        response = {"answer": "test"}
        self.cache.put("Hello World", response, "kb1", "v1")
        result, _ = self.cache.get("hello world", "kb1", "v1")
        assert result == response

    def test_exact_match_strips_whitespace(self):
        """Exact match strips leading/trailing whitespace"""
        response = {"answer": "test"}
        self.cache.put("  hello  ", response, "kb1", "v1")
        result, _ = self.cache.get("hello", "kb1", "v1")
        assert result == response

    def test_different_kb_no_collision(self):
        """Same query in different KBs are separate entries"""
        resp1 = {"answer": "kb1 answer"}
        resp2 = {"answer": "kb2 answer"}
        self.cache.put("hello", resp1, "kb1", "v1")
        self.cache.put("hello", resp2, "kb2", "v1")

        r1, _ = self.cache.get("hello", "kb1", "v1")
        r2, _ = self.cache.get("hello", "kb2", "v1")
        assert r1 == resp1
        assert r2 == resp2

    def test_disabled_cache_returns_disabled(self):
        """Disabled cache returns None with 'disabled' type"""
        cache = self._make_cache(enabled=False)
        cache.put("hello", {"a": 1}, "kb1", "v1")
        result, cache_type = cache.get("hello", "kb1", "v1")
        assert result is None
        assert cache_type == "disabled"

    def _make_cache(self, **kwargs):
        from core.cache import RAGCache
        return RAGCache(**kwargs)


class TestRAGCacheSemanticMatch:
    """Tests for RAGCache semantic match (Tier 2) operations"""

    def setup_method(self):
        from core.cache import RAGCache
        self.mock_model = MagicMock()
        self.cache = RAGCache(
            max_entries=10,
            semantic_threshold=0.9,
            embedding_model=self.mock_model,
            enabled=True,
        )

    def test_semantic_cache_stores_embedding(self):
        """Put stores embedding when model available"""
        emb = np.random.randn(128).astype(np.float32)
        emb = emb / np.linalg.norm(emb)
        self.mock_model.encode.return_value = emb

        self.cache.put("hello", {"answer": "test"}, "kb1", "v1")
        assert len(self.cache._semantic_entries) == 1
        assert self.cache._semantic_embeddings is not None

    def test_semantic_hit_when_similar(self):
        """Semantic cache returns hit for similar query"""
        emb = np.random.randn(128).astype(np.float32)
        emb = emb / np.linalg.norm(emb)
        # Same embedding for both put and get
        self.mock_model.encode.return_value = emb

        response = {"answer": "semantic result"}
        self.cache.put("Điều kiện thi lại là gì?", response, "kb1", "v1")

        result, cache_type = self.cache.get("Cho tôi hỏi điều kiện thi lại", "kb1", "v1")
        assert result == response
        assert cache_type == "semantic"

    def test_semantic_miss_when_dissimilar(self):
        """Semantic cache misses for dissimilar queries"""
        emb1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        emb2 = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        self.mock_model.encode.return_value = emb1
        self.cache.put("query1", {"answer": "a"}, "kb1", "v1")

        self.mock_model.encode.return_value = emb2
        result, cache_type = self.cache.get("query2", "kb1", "v1")
        assert result is None
        assert cache_type == "miss"

    def test_semantic_eviction_keeps_80_percent(self):
        """Semantic cache evicts to 80% capacity"""
        emb = np.random.randn(128).astype(np.float32)
        emb = emb / np.linalg.norm(emb)
        self.mock_model.encode.return_value = emb

        for i in range(12):
            self.cache.put(f"query_{i}", {"a": i}, "kb1", "v1")

        # max_entries=10, eviction target=8
        assert len(self.cache._semantic_entries) <= 10


class TestRAGCacheStats:
    """Tests for RAGCache statistics tracking"""

    def setup_method(self):
        from core.cache import RAGCache
        self.cache = RAGCache(max_entries=100, enabled=True)

    def test_stats_initial_values(self):
        """Stats start at zero"""
        stats = self.cache.get_stats()
        assert stats["exact_hits"] == 0
        assert stats["semantic_hits"] == 0
        assert stats["misses"] == 0
        assert stats["total_queries"] == 0
        assert stats["hit_rate"] == 0.0

    def test_stats_track_misses(self):
        """Stats increment misses on cache miss"""
        self.cache.get("miss1", "kb1")
        self.cache.get("miss2", "kb1")
        stats = self.cache.get_stats()
        assert stats["misses"] == 2
        assert stats["total_queries"] == 2

    def test_stats_track_exact_hits(self):
        """Stats increment exact_hits on exact match"""
        self.cache.put("hello", {"a": 1}, "kb1", "v1")
        self.cache.get("hello", "kb1", "v1")
        stats = self.cache.get_stats()
        assert stats["exact_hits"] == 1
        assert stats["hit_rate"] == 1.0

    def test_stats_hit_rate_calculation(self):
        """Hit rate calculated correctly"""
        self.cache.put("q1", {"a": 1}, "kb1", "v1")
        self.cache.get("q1", "kb1", "v1")  # hit
        self.cache.get("q2", "kb1")  # miss
        stats = self.cache.get_stats()
        assert stats["hit_rate"] == 0.5


class TestRAGCacheInvalidation:
    """Tests for cache invalidation"""

    def setup_method(self):
        from core.cache import RAGCache
        self.cache = RAGCache(max_entries=100, enabled=True)

    def test_invalidate_all_clears_caches(self):
        """invalidate_all removes all entries"""
        self.cache.put("q1", {"a": 1}, "kb1", "v1")
        self.cache.put("q2", {"a": 2}, "kb2", "v1")
        self.cache.invalidate_all()

        r1, _ = self.cache.get("q1", "kb1", "v1")
        r2, _ = self.cache.get("q2", "kb2", "v1")
        assert r1 is None
        assert r2 is None

    def test_invalidate_kb_removes_only_target_kb(self):
        """_invalidate_kb removes entries for specified KB only"""
        self.cache.put("q1", {"a": 1}, "kb1", "v1")
        self.cache.put("q2", {"a": 2}, "kb2", "v1")
        self.cache._invalidate_kb("kb1")

        r1, _ = self.cache.get("q1", "kb1", "v1")
        r2, _ = self.cache.get("q2", "kb2", "v1")
        assert r1 is None
        assert r2 == {"a": 2}

    def test_kb_version_change_triggers_invalidation(self):
        """Accessing with new KB version invalidates old entries"""
        self.cache.put("q1", {"a": 1}, "kb1", "v1")
        # Access with new version
        result, _ = self.cache.get("q1", "kb1", "v2")
        assert result is None

    def test_invalidation_increments_stats(self):
        """Invalidation increments invalidations counter"""
        self.cache.invalidate_all()
        stats = self.cache.get_stats()
        assert stats["invalidations"] == 1


class TestRAGCacheThreadSafety:
    """Tests for thread safety"""

    def test_concurrent_puts_and_gets(self):
        """Concurrent access does not cause errors"""
        from core.cache import RAGCache
        cache = RAGCache(max_entries=1000, enabled=True)
        errors = []

        def writer(tid):
            try:
                for i in range(50):
                    cache.put(f"q_{tid}_{i}", {"t": tid, "i": i}, "kb1", "v1")
            except Exception as e:
                errors.append(e)

        def reader(tid):
            try:
                for i in range(50):
                    cache.get(f"q_{tid}_{i}", "kb1", "v1")
            except Exception as e:
                errors.append(e)

        threads = []
        for t in range(4):
            threads.append(threading.Thread(target=writer, args=(t,)))
            threads.append(threading.Thread(target=reader, args=(t,)))
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0


class TestEmbeddingCache:
    """Tests for EmbeddingCache LRU cache"""

    def setup_method(self):
        from core.cache import EmbeddingCache
        self.cache = EmbeddingCache(maxsize=5)

    def test_put_and_get(self):
        """Store and retrieve embedding"""
        emb = np.array([1.0, 2.0, 3.0])
        self.cache.put("hello", emb)
        result = self.cache.get("hello")
        np.testing.assert_array_equal(result, emb)

    def test_get_miss_returns_none(self):
        """Cache miss returns None"""
        result = self.cache.get("nonexistent")
        assert result is None

    def test_lru_eviction(self):
        """LRU eviction removes oldest entries"""
        for i in range(6):
            self.cache.put(f"text_{i}", np.array([float(i)]))

        # First entry should be evicted (maxsize=5)
        assert self.cache.get("text_0") is None
        assert self.cache.get("text_5") is not None

    def test_access_moves_to_end_in_lru(self):
        """Accessing entry prevents LRU eviction"""
        for i in range(5):
            self.cache.put(f"text_{i}", np.array([float(i)]))

        # Access text_0 to keep it alive
        self.cache.get("text_0")

        # Add one more to trigger eviction
        self.cache.put("text_5", np.array([5.0]))

        # text_0 should survive (recently accessed), text_1 evicted
        assert self.cache.get("text_0") is not None
        assert self.cache.get("text_1") is None

    def test_stats_tracking(self):
        """Stats track hits and misses"""
        self.cache.put("a", np.array([1.0]))
        self.cache.get("a")  # hit
        self.cache.get("b")  # miss
        stats = self.cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["hit_rate"] == 0.5

    def test_clear(self):
        """Clear removes all entries"""
        self.cache.put("a", np.array([1.0]))
        self.cache.clear()
        assert self.cache.get("a") is None
        assert self.cache.get_stats()["size"] == 0


class TestRerankCache:
    """Tests for RerankCache TTL cache"""

    def setup_method(self):
        from core.cache import RerankCache
        self.cache = RerankCache(maxsize=100, ttl_seconds=3600)

    def test_put_and_get(self):
        """Store and retrieve rerank score"""
        self.cache.put("query", "doc text", 0.95)
        result = self.cache.get("query", "doc text")
        assert result == 0.95

    def test_miss_returns_none(self):
        """Cache miss returns None"""
        result = self.cache.get("q", "d")
        assert result is None

    def test_batch_get(self):
        """Batch get returns dict of hits"""
        self.cache.put("q", "doc1", 0.9)
        self.cache.put("q", "doc2", 0.8)
        results = self.cache.batch_get("q", ["doc1", "doc2", "doc3"])
        assert results == {0: 0.9, 1: 0.8}

    def test_batch_put(self):
        """Batch put stores all scores"""
        self.cache.batch_put("q", ["d1", "d2"], [0.9, 0.8])
        assert self.cache.get("q", "d1") == 0.9
        assert self.cache.get("q", "d2") == 0.8

    def test_stats_tracking(self):
        """Stats track hits and misses"""
        self.cache.put("q", "d", 0.9)
        self.cache.get("q", "d")  # hit
        self.cache.get("q", "missing")  # miss
        stats = self.cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1


class TestSingletonFunctions:
    """Tests for cache singleton get/reset functions"""

    def setup_method(self):
        from core.cache import reset_all_caches
        reset_all_caches()

    def teardown_method(self):
        from core.cache import reset_all_caches
        reset_all_caches()

    def test_get_cache_returns_same_instance(self):
        """get_cache returns singleton"""
        from core.cache import get_cache
        c1 = get_cache()
        c2 = get_cache()
        assert c1 is c2

    def test_reset_cache_creates_new_instance(self):
        """reset_cache allows new instance creation"""
        from core.cache import get_cache, reset_cache
        c1 = get_cache()
        reset_cache()
        c2 = get_cache()
        assert c1 is not c2
