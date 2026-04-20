"""
TDD tests for Round 3 fixes: retry on missing citations, strip hallucinated articles,
and 'khởi đầu' rank detection.
"""

import re
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig


class TestRetryOnMissingCitations(unittest.TestCase):
    """Fix C: Missing citations should trigger retry in validate_and_retry_response."""

    def test_missing_citations_triggers_retry_condition(self):
        """validate_and_retry should NOT return ans as-is when citations missing."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        ans = "Không cần CNTT khi có bằng trung cấp CNTT theo Điều 85."
        validation = validator.validate(ans, context="[1] Điều 7...", question="miễn CNTT?")

        # Missing citations should be in issues
        self.assertTrue(
            any("Missing citations" in i for i in validation.issues),
            f"Expected 'Missing citations' in issues, got: {validation.issues}"
        )
        self.assertFalse(validation.is_valid)
        reset_response_validator()


class TestHallucinatedArticleInRetry(unittest.TestCase):
    """Fix C: Hallucinated article numbers should trigger retry."""

    def test_hallucinated_article_detected_in_validate(self):
        """validate_article_references should catch Điều 85 when only Điều 7 in passages."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        ans = "Miễn CNTT theo Điều 85."
        passages_articles = ["Điều 7. Các trường hợp được miễn"]
        result = validator.validate_article_references(ans, passages_articles)

        self.assertFalse(result["valid"])
        self.assertIn("Điều 85", result["hallucinated"])
        reset_response_validator()


class TestStripHallucinatedArticles(unittest.TestCase):
    """Fix D: clean_response_text should strip hallucinated Điều N references."""

    def test_strips_hallucinated_dieu(self):
        """Strip 'theo Điều 85' when ctx_articles only has Điều 7."""
        from core.text_processing import clean_response_text

        text = "Miễn CNTT khi đáp ứng các trường hợp theo Điều 85."
        ctx_articles = ["Điều 7"]
        result = clean_response_text(text, ctx_articles=ctx_articles)
        self.assertNotIn("Điều 85", result)
        self.assertIn("Miễn CNTT", result)

    def test_keeps_valid_dieu(self):
        """Keep 'Điều 7' when ctx_articles has Điều 7."""
        from core.text_processing import clean_response_text

        text = "Miễn CNTT theo Điều 7 khoản 2 [1]."
        ctx_articles = ["Điều 7"]
        result = clean_response_text(text, ctx_articles=ctx_articles)
        self.assertIn("Điều 7", result)

    def test_no_strip_without_ctx_articles(self):
        """Without ctx_articles param, keep all Điều N references."""
        from core.text_processing import clean_response_text

        text = "Theo Điều 85 cần có bằng thạc sĩ."
        result = clean_response_text(text)
        self.assertIn("Điều 85", result)


class TestKhoiDauRankDetection(unittest.TestCase):
    """Fix E: 'khởi đầu' rank should be detected in filter_context_by_query_intent."""

    def test_detects_khoi_dau_rank(self):
        """Query with 'khởi đầu' should filter out 'chính' and 'cao cấp' passages."""
        from core.context import filter_context_by_query_intent

        query = "giảng viên ngạch khởi đầu cần điều kiện gì?"
        ctx_items = [
            {
                "text": "Điều 25. Giảng viên trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 25. Giảng viên trường cao đẳng"},
                "rerank_score": 0.390,
            },
            {
                "text": "Điều 26. Giảng viên chính trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 26. Giảng viên chính trường cao đẳng"},
                "rerank_score": 0.704,
            },
            {
                "text": "Điều 27. Giảng viên cao cấp trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 27. Giảng viên cao cấp trường cao đẳng"},
                "rerank_score": 0.514,
            },
        ]

        filtered, warnings = filter_context_by_query_intent(query, ctx_items)

        # Should keep Điều 25 (khởi đầu), filter out Điều 26 (chính) and 27 (cao cấp)
        articles = [item["meta"]["article"] for item in filtered]
        self.assertTrue(
            any("Điều 25" in a for a in articles),
            f"Should keep Điều 25 (khởi đầu). Got: {articles}"
        )
        # Điều 26 (chính) should be filtered
        self.assertFalse(
            any("chính" in a.lower() for a in articles),
            f"Should filter 'chính'. Got: {articles}"
        )

    def test_khoi_dau_with_typo(self):
        """Query with 'khời đầu' (typo) should also work."""
        from core.context import filter_context_by_query_intent

        query = "giảng viên ngạch khời đầu cần điều kiện gì?"
        ctx_items = [
            {
                "text": "Điều 25. Giảng viên trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 25. Giảng viên trường cao đẳng"},
                "rerank_score": 0.390,
            },
            {
                "text": "Điều 26. Giảng viên chính trường cao đẳng\n1. Yêu cầu...",
                "meta": {"source": "doc.txt", "article": "Điều 26. Giảng viên chính trường cao đẳng"},
                "rerank_score": 0.704,
            },
        ]

        filtered, _ = filter_context_by_query_intent(query, ctx_items)
        articles = [item["meta"]["article"] for item in filtered]
        self.assertTrue(any("Điều 25" in a for a in articles))


if __name__ == "__main__":
    unittest.main()
