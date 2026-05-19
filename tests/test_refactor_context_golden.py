"""Phase 04 - context.py golden behaviour capture."""

from __future__ import annotations

import pytest


def _ctx_item(text, source="doc1.docx", article_number="1", article_title="Dieu 1"):
    return {
        "text": text,
        "meta": {
            "source": source,
            "article_number": article_number,
            "article_title": article_title,
        },
        "rerank_score": 0.5,
    }


class TestFormatContextForLLM:
    def test_empty_returns_empty_string(self):
        from core.context import format_context_for_llm

        assert format_context_for_llm([]) == ""

    def test_single_item_includes_text(self):
        from core.context import format_context_for_llm

        out = format_context_for_llm([_ctx_item("Some content here")])
        assert "Some content here" in out

    def test_token_limit_param(self):
        from core.context import format_context_for_llm

        out = format_context_for_llm([_ctx_item("a" * 100)], max_tokens=50)
        assert isinstance(out, str)


class TestCompressPassage:
    def test_short_passage_unchanged(self):
        from core.context import compress_passage

        text = "Short text"
        assert compress_passage(text, max_chars=800) == text

    def test_long_passage_truncated(self):
        from core.context import compress_passage

        text = "Day la mot doan van rat dai. " * 100
        out = compress_passage(text, max_chars=200)
        assert len(out) <= 250


class TestDeduplicateByArticleTopic:
    def test_distinct_articles_preserved(self):
        from core.context import deduplicate_by_article_topic

        items = [
            _ctx_item("A", article_number="1"),
            _ctx_item("B", article_number="2"),
        ]
        out = deduplicate_by_article_topic(items)
        assert len(out) == 2

    def test_handles_empty(self):
        from core.context import deduplicate_by_article_topic

        assert deduplicate_by_article_topic([]) == []
