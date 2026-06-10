"""A single oversized passage must still yield non-empty context.

`format_context_with_token_limit` packs passages until the running token total
would exceed `max_tokens`, then breaks. If the very first passage already
exceeds the budget, the loop broke immediately and returned an empty string —
dropping all retrieved evidence. The formatter must always keep at least one
passage (truncating it if needed) so the LLM never gets an empty context.
"""

from __future__ import annotations

from core.search import format_context_with_token_limit


def _item(text):
    return {
        "text": text,
        "meta": {"source": "quy_che_dao_tao.docx", "article_full": "Điều 9"},
        "rerank_score": 0.9,
    }


def test_single_oversized_passage_still_yields_context():
    # One passage far larger than a tiny token budget.
    big = "Nội dung điều khoản rất dài. " * 500
    out = format_context_with_token_limit([_item(big)], max_tokens=10)

    assert out.strip(), "context must not be empty when the only passage is oversized"
    assert "Điều 9" in out
