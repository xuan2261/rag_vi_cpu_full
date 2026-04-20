"""
Tests for Phase 2: Context Budget & Passage Control.
TDD — tests for get_context_budget_for_model, max_passages in format_context.
"""

import os
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig, get_config


class TestContextBudgetForModel(unittest.TestCase):
    """Test get_context_budget_for_model method."""

    def setUp(self):
        RAGConfig.reset()

    def tearDown(self):
        RAGConfig.reset()

    def test_qwen3_budget(self):
        """Qwen3 model should get restricted context budget."""
        config = RAGConfig()
        budget = config.get_context_budget_for_model("models/qwen3-1.7b-Q4_K_M.gguf")
        self.assertEqual(budget["max_context_tokens"], 1200)
        self.assertEqual(budget["max_passages"], 3)

    def test_default_budget(self):
        """Unknown model should get default budget."""
        config = RAGConfig()
        budget = config.get_context_budget_for_model("models/unknown-model.gguf")
        self.assertEqual(budget["max_context_tokens"], config.MAX_CONTEXT_TOKENS)
        self.assertEqual(budget["max_passages"], 10)

    def test_empty_path_returns_defaults(self):
        """Empty model path should return defaults."""
        config = RAGConfig()
        budget = config.get_context_budget_for_model("")
        self.assertEqual(budget["max_context_tokens"], config.MAX_CONTEXT_TOKENS)

    def test_case_insensitive_matching(self):
        """Model matching should be case-insensitive."""
        config = RAGConfig()
        budget = config.get_context_budget_for_model("models/QWEN3-1.7B.gguf")
        self.assertEqual(budget["max_context_tokens"], 1200)


class TestFormatContextWithMaxPassages(unittest.TestCase):
    """Test max_passages parameter in format_context_with_token_limit."""

    def _make_items(self, n):
        """Create n mock context items."""
        return [
            {
                "meta": {"source": f"doc{i}.txt", "article": f"Dieu {i}"},
                "text": f"Noi dung passage so {i}. " * 10,
            }
            for i in range(1, n + 1)
        ]

    def test_max_passages_limits_items(self):
        """max_passages should limit the number of passages formatted."""
        from core.search import format_context_with_token_limit

        items = self._make_items(10)
        context = format_context_with_token_limit(items, max_tokens=10000, max_passages=3)
        # Should only contain 3 passage headers
        self.assertEqual(context.count("[1]"), 1)
        self.assertEqual(context.count("[2]"), 1)
        self.assertEqual(context.count("[3]"), 1)
        self.assertNotIn("[4]", context)

    def test_max_passages_none_uses_all(self):
        """max_passages=None should use all items (up to token limit)."""
        from core.search import format_context_with_token_limit

        items = self._make_items(5)
        context = format_context_with_token_limit(items, max_tokens=50000, max_passages=None)
        self.assertIn("[5]", context)

    def test_max_passages_larger_than_items(self):
        """max_passages > len(items) should not error."""
        from core.search import format_context_with_token_limit

        items = self._make_items(3)
        context = format_context_with_token_limit(items, max_tokens=50000, max_passages=10)
        self.assertIn("[3]", context)


class TestPipelineExecutorWrapper(unittest.TestCase):
    """Test pipeline_executor format_context wrapper accepts max_passages."""

    def test_wrapper_accepts_max_passages(self):
        """format_context_with_token_limit wrapper should accept max_passages kwarg."""
        from core.pipeline_executor import format_context_with_token_limit
        items = [
            {
                "meta": {"source": "doc1.txt", "article": "Dieu 1"},
                "text": "Content " * 20,
            }
        ]
        # Should not raise
        result = format_context_with_token_limit(items, max_tokens=5000, max_passages=2)
        self.assertIsInstance(result, str)


if __name__ == "__main__":
    unittest.main()
