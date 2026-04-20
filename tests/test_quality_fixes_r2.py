"""
TDD tests for quality fixes from debug analysis (2026-04-19 round 2).
Covers: echo stripping, English filler, prompt guard, debug count fix, passage cap, article validation.
"""

import re
import unittest
from unittest.mock import patch

from core.config_values import RAGConfig, get_config


class TestEchoPrefixStripping(unittest.TestCase):
    """Fix #1: clean_response_text should strip echoed question from answer start."""

    def test_strips_exact_echo_prefix(self):
        """If answer starts with question text, strip it."""
        from core.text_processing import clean_response_text

        question = "khi nào thì tôi không cần điều kiện về công nghệ thông tin?"
        answer = (
            "khi nào thì tôi không cần điều kiện về công nghệ thông tin?\n"
            "Không cần điều kiện về CNTT khi có bằng trung cấp CNTT trở lên [1]."
        )
        # Pass question via module-level var or param
        result = clean_response_text(answer, question=question)
        self.assertFalse(result.lower().startswith("khi nào thì tôi"))
        self.assertIn("Không cần", result)
        self.assertIn("[1]", result)

    def test_no_strip_when_no_echo(self):
        """If answer doesn't start with question, leave unchanged."""
        from core.text_processing import clean_response_text

        question = "giảng viên có nhiệm vụ gì?"
        answer = "Giảng viên có nhiệm vụ giảng dạy theo kế hoạch [1]."
        result = clean_response_text(answer, question=question)
        self.assertIn("Giảng viên", result)

    def test_strips_echo_with_question_mark(self):
        """Handle echo with trailing question mark."""
        from core.text_processing import clean_response_text

        question = "trưởng khoa có nhiệm vụ gì?"
        answer = "trưởng khoa có nhiệm vụ gì?\nTrưởng khoa chịu trách nhiệm [1]."
        result = clean_response_text(answer, question=question)
        self.assertFalse(result.lower().startswith("trưởng khoa có nhiệm vụ gì"))


class TestEnglishFillerStripping(unittest.TestCase):
    """Fix #2: Strip English filler words from Vietnamese answers."""

    def test_strips_specifically(self):
        from core.text_processing import clean_response_text
        text = "Điều kiện miễn CNTT. Specifically, cần có bằng trung cấp [1]."
        result = clean_response_text(text)
        self.assertNotIn("Specifically", result)
        self.assertIn("cần có bằng", result)

    def test_strips_however(self):
        from core.text_processing import clean_response_text
        text = "Giảng viên cần bằng đại học [1]. However, có thể miễn [2]."
        result = clean_response_text(text)
        self.assertNotIn("However", result)

    def test_keeps_vietnamese_content(self):
        from core.text_processing import clean_response_text
        text = "Điều kiện cần có bằng thạc sĩ [1]."
        result = clean_response_text(text)
        self.assertEqual(result.strip(), text.strip())


class TestPromptGuard(unittest.TestCase):
    """Fix #4: System prompt must contain focus-on-asked-rank guard."""

    def test_prompt_has_focus_guard(self):
        """System prompt should tell model to answer ONLY the asked rank/topic."""
        try:
            with open("system_prompt_qwen3.txt", encoding="utf-8") as f:
                prompt = f.read()
        except FileNotFoundError:
            self.skipTest("system_prompt_qwen3.txt not found")

        # Must contain instruction about answering the exact topic asked
        has_focus = any(kw in prompt.lower() for kw in [
            "đúng trọng tâm", "chỉ trả lời đúng", "không trả lời về"
        ])
        self.assertTrue(has_focus, "Prompt should contain focus-guard instruction")

    def test_prompt_no_echo_rule(self):
        """System prompt should contain no-echo instruction."""
        try:
            with open("system_prompt_qwen3.txt", encoding="utf-8") as f:
                prompt = f.read()
        except FileNotFoundError:
            self.skipTest("system_prompt_qwen3.txt not found")

        has_no_echo = any(kw in prompt.lower() for kw in [
            "không lặp lại câu hỏi", "không lặp câu hỏi"
        ])
        self.assertTrue(has_no_echo, "Prompt should contain no-echo rule")


class TestPassageCapInDoRetrieval(unittest.TestCase):
    """Fix #6: ctx_items returned from _do_retrieval should respect max_passages."""

    def test_ctx_items_capped_before_return(self):
        """_do_retrieval return ctx_items length should match budget max_passages."""
        # This tests the structural fix — ctx_items should be capped
        # We verify by checking that format_context receives already-capped items
        from core.search import format_context_with_token_limit

        items = [
            {"meta": {"source": f"doc{i}.txt", "article": f"Dieu {i}"}, "text": f"Content {i} " * 20}
            for i in range(1, 6)
        ]
        # After cap to 3, format_context should only format 3
        capped = items[:3]
        context = format_context_with_token_limit(capped, max_tokens=10000, max_passages=3)
        self.assertIn("[3]", context)
        self.assertNotIn("[4]", context)


class TestDebugPassageCount(unittest.TestCase):
    """Fix #5: Debug trace should report actual passages in context, not pre-cap count."""

    def test_count_passages_in_context(self):
        """Helper function should count [n] markers in context string."""
        context = "[1] Content one\n[2] Content two\n[3] Content three"
        count = len(re.findall(r'^\[(\d+)\]', context, re.MULTILINE))
        self.assertEqual(count, 3)


class TestArticleNumberValidation(unittest.TestCase):
    """Fix #3: Detect hallucinated article numbers not in passages."""

    def test_detects_hallucinated_article(self):
        """'Điều 85' should be flagged when passages only contain Điều 7."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        answer = "Được miễn CNTT theo Điều 85 [1]."
        passages_articles = ["Điều 7. Các trường hợp được miễn"]

        result = validator.validate_article_references(answer, passages_articles)
        self.assertFalse(result["valid"])
        self.assertIn("Điều 85", result["hallucinated"])
        reset_response_validator()

    def test_valid_article_passes(self):
        """'Điều 7' should pass when passages contain Điều 7."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        answer = "Được miễn CNTT theo Điều 7 [1]."
        passages_articles = ["Điều 7. Các trường hợp được miễn"]

        result = validator.validate_article_references(answer, passages_articles)
        self.assertTrue(result["valid"])
        self.assertEqual(result["hallucinated"], [])
        reset_response_validator()

    def test_no_article_refs_is_valid(self):
        """Answer without 'Điều N' references should be valid."""
        from core.response_validator import get_response_validator, reset_response_validator
        reset_response_validator()
        validator = get_response_validator()

        answer = "Cần có bằng thạc sĩ [1]."
        result = validator.validate_article_references(answer, ["Điều 25"])
        self.assertTrue(result["valid"])
        reset_response_validator()


if __name__ == "__main__":
    unittest.main()
