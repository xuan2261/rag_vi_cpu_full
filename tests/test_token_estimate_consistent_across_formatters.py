"""Token estimation must use one chars-per-token ratio everywhere.

`core.search` sizes its char budget at ~3 chars/token, and the shared
`estimate_tokens` helper uses `len(text) // 3`. The LLM context formatter
historically used `// 4`, producing a different passage-packing budget for
the same `max_tokens`. This locks the formatter to the shared 3-char ratio.
"""

from __future__ import annotations

from core.context_pkg.formatter import format_context_for_llm
from core.text_pkg.basics import estimate_tokens


def _ctx_item(text):
    return {"text": text, "meta": {"source": "doc.docx", "article_title": "Dieu 1"}}


def test_char_per_token_ratio_is_three():
    # 300 chars of body → estimate_tokens ~ 100 (300 // 3), not 75 (300 // 4).
    assert estimate_tokens("a" * 300) == 100


def test_formatter_packing_uses_three_char_ratio():
    # Two identical entries (~312 chars each). max_tokens=200 fits both under a
    # //4 ratio (78 tok each → 156) but only one under //3 (104 tok each → 208).
    # The formatter must use //3, so exactly one entry survives.
    body = "a" * 300
    items = [_ctx_item(body), _ctx_item(body)]

    out = format_context_for_llm(items, max_tokens=200)

    assert out.count("Dieu 1") == 1, (
        f"expected //3 packing to keep 1 of 2 entries, got: {out!r}"
    )

