"""Phase 02 Cycle 7 — pre-compile hot regex patterns at module level.

Recompiling the same regex on every call is observable in our hot path
(normalize_text and the streaming-answer normaliser run per request).
This test asserts that key patterns are exposed as module-level
`_PAT_*` constants and that the corresponding functions use them.
"""

from __future__ import annotations

import inspect
import re

import pytest


REQUIRED_COMPILED_NAMES = [
    "_PAT_WHITESPACE_RUN",     # r"\s+" used inside normalize_text
    "_PAT_WORD_TOKEN",         # r"\w+" used inside vi_tokens
    "_PAT_CITATION",           # r"\[\d+\]" used by clean_response_text + bullet helpers
    "_PAT_THINK_BLOCK",        # r"<think>.*?</think>\s*" stripped before validation
    "_PAT_THINK_OPEN",         # r"<think>.*$" tail-strip
    "_PAT_BULLET_LINE",        # r"^\s*(?:[-*•]|\d+[.)])\s+" recognised everywhere
]


class TestCompiledPatternsExposed:
    def test_module_exposes_required_compiled_patterns(self):
        from core import text_processing as tp

        missing = [name for name in REQUIRED_COMPILED_NAMES if not hasattr(tp, name)]
        assert not missing, (
            f"core.text_processing must expose pre-compiled regex constants; "
            f"missing: {missing}"
        )

    def test_required_patterns_are_pattern_objects(self):
        from core import text_processing as tp

        for name in REQUIRED_COMPILED_NAMES:
            obj = getattr(tp, name)
            assert isinstance(obj, re.Pattern), (
                f"{name} must be a compiled regex (re.Pattern); got {type(obj)!r}"
            )


class TestHotFunctionsUseCompiledPatterns:
    def test_normalize_text_uses_compiled_whitespace(self):
        r"""normalize_text must reuse the compiled whitespace-run pattern,
        not call re.sub(r"\s+", ...) inline each invocation."""
        from core import text_processing as tp

        src = inspect.getsource(tp.normalize_text)
        # Compiled pattern method calls: _PAT_WHITESPACE_RUN.sub(...)
        assert "_PAT_WHITESPACE_RUN" in src, (
            "normalize_text must use _PAT_WHITESPACE_RUN.sub; still recompiles inline"
        )

    def test_vi_tokens_uses_compiled_token_pattern(self):
        from core import text_processing as tp

        src = inspect.getsource(tp.tokenize_vi)
        assert "_PAT_WORD_TOKEN" in src, (
            "tokenize_vi must use _PAT_WORD_TOKEN.findall; still recompiles inline"
        )


class TestCompiledPatternsAreCorrect:
    def test_whitespace_pattern_collapses_runs(self):
        from core.text_processing import _PAT_WHITESPACE_RUN

        assert _PAT_WHITESPACE_RUN.sub(" ", "a   b\n\nc\td") == "a b c d"

    def test_word_token_pattern_extracts_words(self):
        from core.text_processing import _PAT_WORD_TOKEN

        out = _PAT_WORD_TOKEN.findall("hello, thế giới — số 42!")
        assert "hello" in out
        assert "thế" in out
        assert "42" in out

    def test_citation_pattern_matches_bracketed_numbers(self):
        from core.text_processing import _PAT_CITATION

        text = "Theo Điều 5 [1], khoản 3 quy định [12], xem [foo] và [9]."
        cites = _PAT_CITATION.findall(text)
        # Should not match [foo]
        assert "[1]" in cites
        assert "[12]" in cites
        assert "[9]" in cites
        assert "[foo]" not in cites

    def test_think_block_pattern_is_dotall(self):
        from core.text_processing import _PAT_THINK_BLOCK

        text = "before <think>line1\nline2\nline3</think> after"
        # Pattern eats <think>...</think> plus trailing \s* — both spaces
        # collapse, leaving a single separator.
        assert _PAT_THINK_BLOCK.sub("", text) == "before after"

    def test_bullet_line_pattern_recognises_dash_and_numeric(self):
        from core.text_processing import _PAT_BULLET_LINE

        assert _PAT_BULLET_LINE.match("- xin chào")
        assert _PAT_BULLET_LINE.match("• xin chào")
        assert _PAT_BULLET_LINE.match("1. xin chào")
        assert _PAT_BULLET_LINE.match("2) xin chào")
        assert not _PAT_BULLET_LINE.match("xin chào")
