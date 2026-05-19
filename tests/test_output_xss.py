"""Phase 01 Cycle 10 -- output XSS sanitization (closes H9-sec).

Strips HTML/script/event-handlers before answers are returned to client.
Defense-in-depth: frontend should also DOMPurify, but the server is the
authoritative boundary.
"""
import pytest


class TestOutputSanitization:
    def test_script_tag_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("Hello <script>alert(1)</script> world")
        lo = result.lower()
        assert "<script" not in lo
        assert "alert(" not in lo or "&lt;" in result  # escape or remove

    def test_iframe_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("Hello <iframe src='evil'></iframe> world")
        assert "<iframe" not in result.lower()

    def test_event_handler_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer('<p onclick="evil()">text</p>')
        assert "onclick" not in result.lower()

    def test_onerror_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer('<img src=x onerror="alert(1)">')
        assert "onerror" not in result.lower()

    def test_javascript_protocol_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer('<a href="javascript:alert(1)">click</a>')
        assert "javascript:" not in result.lower()

    def test_style_block_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("<style>body{display:none}</style>hello")
        assert "<style" not in result.lower()

    def test_svg_with_script_stripped(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer('<svg><script>alert(1)</script></svg>')
        assert "<script" not in result.lower()

    def test_safe_text_preserved(self):
        from core.output_safety import sanitize_answer
        result = sanitize_answer("Điều 9.3a quy định điều kiện thi học phần.")
        assert "Điều 9.3a" in result

    def test_empty_string_passes(self):
        from core.output_safety import sanitize_answer
        assert sanitize_answer("") == ""

    def test_none_returns_empty_string(self):
        from core.output_safety import sanitize_answer
        # None is not a string but the helper must not crash
        result = sanitize_answer(None)
        assert result in ("", None)

    def test_does_not_strip_citation_markers(self):
        """Citation markers like [1] [2] (used by RAG response builder) preserved."""
        from core.output_safety import sanitize_answer
        result = sanitize_answer("Theo Điều 9.3a [1], điều kiện là... [2]")
        assert "[1]" in result and "[2]" in result

    def test_idempotent(self):
        """Sanitizing twice produces the same output."""
        from core.output_safety import sanitize_answer
        once = sanitize_answer("<script>x</script>safe text [1]")
        twice = sanitize_answer(once)
        assert once == twice
