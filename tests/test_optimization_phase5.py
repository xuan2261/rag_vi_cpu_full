"""
Tests for Phase 5: Quality & Prompt Engineering.
TDD — tests for streaming think-block buffer and citation range validation.
"""

import unittest
from unittest.mock import MagicMock, patch

from core.response_validator import ResponseValidator, get_response_validator, reset_response_validator


class TestThinkBlockStripping(unittest.TestCase):
    """Test streaming think-block buffer logic."""

    def test_strip_think_block_full(self):
        """Full <think>...</think> block should be stripped."""
        from routes.ask import _strip_think_blocks
        text = "<think>Internal reasoning here</think>Actual response [1]"
        result = _strip_think_blocks(text)
        self.assertEqual(result, "Actual response [1]")

    def test_strip_think_block_multiline(self):
        """Multi-line think block should be stripped."""
        from routes.ask import _strip_think_blocks
        text = "<think>\nStep 1: analyze\nStep 2: reason\n</think>\n**Trả lời:** Nội dung [1]"
        result = _strip_think_blocks(text)
        self.assertNotIn("<think>", result)
        self.assertIn("Trả lời", result)

    def test_no_think_block_passthrough(self):
        """Text without think block passes through unchanged."""
        from routes.ask import _strip_think_blocks
        text = "Normal response without think block [1]"
        result = _strip_think_blocks(text)
        self.assertEqual(result, text)

    def test_empty_think_block(self):
        """Empty <think></think> should be stripped."""
        from routes.ask import _strip_think_blocks
        text = "<think></think>Response here"
        result = _strip_think_blocks(text)
        self.assertEqual(result, "Response here")

    def test_multiple_think_blocks(self):
        """Multiple think blocks should all be stripped."""
        from routes.ask import _strip_think_blocks
        text = "<think>first</think>Part1<think>second</think>Part2"
        result = _strip_think_blocks(text)
        self.assertEqual(result, "Part1Part2")


class TestCitationRangeValidation(unittest.TestCase):
    """Test citation number validation against available passages."""

    def setUp(self):
        reset_response_validator()

    def tearDown(self):
        reset_response_validator()

    def test_valid_citations_in_range(self):
        """Citations [1], [2], [3] valid when 3 passages available."""
        validator = get_response_validator()
        response = "Theo quy định [1], cán bộ phải [2] thực hiện [3]"
        result = validator.validate_citation_range(response, num_passages=3)
        self.assertTrue(result["valid"])
        self.assertEqual(result["out_of_range"], [])

    def test_citation_out_of_range(self):
        """Citation [5] invalid when only 3 passages available."""
        validator = get_response_validator()
        response = "Theo quy định [1], và [5] nêu rõ"
        result = validator.validate_citation_range(response, num_passages=3)
        self.assertFalse(result["valid"])
        self.assertIn(5, result["out_of_range"])

    def test_no_citations(self):
        """No citations should return valid (not a citation error)."""
        validator = get_response_validator()
        response = "Không tìm thấy thông tin"
        result = validator.validate_citation_range(response, num_passages=3)
        self.assertTrue(result["valid"])

    def test_zero_passages(self):
        """Zero passages: any citation is out of range."""
        validator = get_response_validator()
        response = "Theo [1] quy định"
        result = validator.validate_citation_range(response, num_passages=0)
        self.assertFalse(result["valid"])

    def test_duplicate_citations_counted_once(self):
        """Repeated [1] should only appear once in results."""
        validator = get_response_validator()
        response = "[1] abc [1] def [1] ghi"
        result = validator.validate_citation_range(response, num_passages=1)
        self.assertTrue(result["valid"])
        self.assertEqual(result["citation_numbers"], [1])


if __name__ == "__main__":
    unittest.main()
