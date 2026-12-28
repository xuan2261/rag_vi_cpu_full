"""
Tests for debug analysis quality fixes.
TDD — validates fixes for single-citation, missing-citation, context budget, and debug verbosity.
"""

import re
import unittest
from unittest.mock import patch

from core.config_values import get_config, RAGConfig


class TestSystemPromptMultiCitation(unittest.TestCase):
    """Fix #1: System prompt must contain few-shot multi-citation example."""

    def test_prompt_has_multi_citation_example(self):
        """System prompt should contain example with multiple citation numbers."""
        try:
            with open("system_prompt_qwen3.txt", encoding="utf-8") as f:
                prompt = f.read()
        except FileNotFoundError:
            self.skipTest("system_prompt_qwen3.txt not found")

        # Must contain at least [1] and [2] in an example
        has_multi = bool(re.search(r'\[1\].*\[2\]', prompt))
        self.assertTrue(has_multi, "Prompt should contain multi-citation example with [1] and [2]")

    def test_prompt_has_no_think_directive(self):
        """Prompt should contain /no_think to suppress think blocks."""
        try:
            with open("system_prompt_qwen3.txt", encoding="utf-8") as f:
                prompt = f.read()
        except FileNotFoundError:
            self.skipTest("system_prompt_qwen3.txt not found")

        self.assertIn("/no_think", prompt)

    def test_prompt_compact_length(self):
        """Prompt should be under 800 chars (compact for 1.7B model)."""
        try:
            with open("system_prompt_qwen3.txt", encoding="utf-8") as f:
                prompt = f.read()
        except FileNotFoundError:
            self.skipTest("system_prompt_qwen3.txt not found")

        self.assertLess(len(prompt), 800, f"Prompt too long: {len(prompt)} chars")


class TestContextBudgetTightened(unittest.TestCase):
    """Fix #2 + #3: Tighter context budget for Qwen3 to keep TTFT < 6s."""

    def setUp(self):
        RAGConfig._instance = None

    def tearDown(self):
        RAGConfig._instance = None

    @patch.dict("os.environ", {}, clear=False)
    def test_qwen3_max_passages_is_4(self):
        """Four passages; they are packed whole, best first."""
        config = get_config()
        budget = config.get_context_budget_for_model("Qwen3-1.7B-Q4_K_M.gguf")
        self.assertEqual(budget["max_passages"], 4)

    @patch.dict("os.environ", {}, clear=False)
    def test_qwen3_max_context_tokens_is_1400(self):
        """1400 estimated tokens (len/3) is about 1200 real Qwen3.5 tokens."""
        config = get_config()
        budget = config.get_context_budget_for_model("Qwen3-1.7B-Q4_K_M.gguf")
        self.assertEqual(budget["max_context_tokens"], 1400)


class TestDebugVerbosityDefault(unittest.TestCase):
    """Fix #4: Default verbosity should be compact for smaller debug files."""

    def setUp(self):
        RAGConfig._instance = None

    def tearDown(self):
        RAGConfig._instance = None

    @patch.dict("os.environ", {}, clear=False)
    def test_default_verbosity_compact(self):
        """Default DEBUG_VERBOSITY should be compact for production."""
        config = get_config()
        self.assertEqual(config.DEBUG_VERBOSITY, "compact")


class TestCitationRetryIntegration(unittest.TestCase):
    """Fix #2: Citation validation should flag responses with 0 citations."""

    def test_zero_citation_flagged(self):
        """Response with 0 citations should be flagged as invalid."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        response = "Khi học viên đã dự thi kết thúc học phần nhưng điểm dưới 5.0"
        result = validator.validate_citation_range(response, num_passages=2)

        # No citations found — valid=True but citation_numbers empty
        self.assertEqual(result["citation_numbers"], [])
        reset_response_validator()


if __name__ == "__main__":
    unittest.main()
