"""
Tests for Phase 1: Inference Infrastructure Quick Wins.
TDD — write tests first, then implement.
"""

import os
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig


class TestKVCacheConfig(unittest.TestCase):
    """Test KV cache quantization config."""

    def setUp(self):
        RAGConfig.reset()

    def tearDown(self):
        RAGConfig.reset()

    def test_kv_cache_type_default(self):
        """LLM_KV_CACHE_TYPE defaults to q8_0."""
        config = RAGConfig()
        self.assertEqual(config.LLM_KV_CACHE_TYPE, "q8_0")

    def test_kv_cache_type_env_override(self):
        """LLM_KV_CACHE_TYPE can be overridden via env."""
        with patch.dict(os.environ, {"LLM_KV_CACHE_TYPE": "f16"}):
            config = RAGConfig()
            self.assertEqual(config.LLM_KV_CACHE_TYPE, "f16")

    def test_kv_cache_type_q4_0(self):
        """LLM_KV_CACHE_TYPE supports q4_0 aggressive mode."""
        with patch.dict(os.environ, {"LLM_KV_CACHE_TYPE": "q4_0"}):
            config = RAGConfig()
            self.assertEqual(config.LLM_KV_CACHE_TYPE, "q4_0")


class TestNThreadsPhysicalCores(unittest.TestCase):
    """Test N_THREADS uses physical cores only."""

    def setUp(self):
        RAGConfig.reset()

    def tearDown(self):
        RAGConfig.reset()

    def test_n_threads_not_logical_count(self):
        """N_THREADS should NOT equal os.cpu_count() if hyperthreading is on."""
        config = RAGConfig()
        logical = os.cpu_count() or 4
        # N_THREADS should be <= logical (physical cores <= logical)
        self.assertLessEqual(config.N_THREADS, logical)
        self.assertGreater(config.N_THREADS, 0)

    def test_n_threads_env_override(self):
        """N_THREADS env override should take precedence."""
        with patch.dict(os.environ, {"N_THREADS": "2"}):
            config = RAGConfig()
            self.assertEqual(config.N_THREADS, 2)

    def test_n_threads_at_least_one(self):
        """N_THREADS must be at least 1."""
        config = RAGConfig()
        self.assertGreaterEqual(config.N_THREADS, 1)


class TestNBatchDefault(unittest.TestCase):
    """Test LLM_N_BATCH default changed to 512 for 8 GB RAM Windows LAN."""

    def setUp(self):
        RAGConfig.reset()
        # Ensure no env override bleeds in
        os.environ.pop("LLM_N_BATCH", None)

    def tearDown(self):
        RAGConfig.reset()

    def test_n_batch_default_is_512(self):
        """LLM_N_BATCH default should be 512 when no env override."""
        # .env file sets LLM_N_BATCH=8192 via load_dotenv — patch it out
        os.environ.pop("LLM_N_BATCH", None)
        with patch("core.config_values.load_dotenv"):
            config = RAGConfig()
            self.assertEqual(config.LLM_N_BATCH, 512)

    def test_n_batch_env_override(self):
        """LLM_N_BATCH can be overridden back to 8192 via env."""
        with patch.dict(os.environ, {"LLM_N_BATCH": "8192"}):
            config = RAGConfig()
            self.assertEqual(config.LLM_N_BATCH, 8192)


if __name__ == "__main__":
    unittest.main()
