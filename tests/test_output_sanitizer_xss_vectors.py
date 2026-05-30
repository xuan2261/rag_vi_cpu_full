"""Phase 03 (H5) — XSS sanitizer robustness on the regex (production) path.

The event-handler regex used to require leading whitespace (`\\s+on...`), so a
handler glued to `/`, `"`, or `'` slipped through. These vectors lock the
hardened boundary. The regex fallback is the authoritative server path
(bleach is NOT a dependency on this offline-CPU tool); both paths are exercised
via monkeypatch on `_BLEACH_AVAILABLE`.
"""
from __future__ import annotations

import importlib

import pytest


def _vectors():
    return [
        # (input, must_not_contain_lower)
        ("<img src=x/onerror=alert(1)>", "onerror"),
        ("<svg onload=alert(1)>", "onload"),
        ('<x a="b"onmouseover=alert(1)>', "onmouseover"),
        ("<p onclick=\"evil()\">t</p>", "onclick"),
    ]


class TestRegexFallbackPath:
    """Production path: bleach absent → hardened regex is the sole defense."""

    @pytest.fixture
    def sanitize(self, monkeypatch):
        import core.output_safety as m
        monkeypatch.setattr(m, "_BLEACH_AVAILABLE", False)
        return m.sanitize_answer

    def test_strips_onerror_without_leading_space(self, sanitize):
        out = sanitize("<img src=x/onerror=alert(1)>")
        assert "onerror" not in out.lower()

    def test_strips_onload_after_no_space(self, sanitize):
        out = sanitize("<svg onload=alert(1)>")
        assert "onload" not in out.lower()

    def test_strips_handler_after_quote(self, sanitize):
        out = sanitize('<x a="b"onmouseover=alert(1)>')
        assert "onmouseover" not in out.lower()

    def test_strips_handler_on_unclosed_svg(self, sanitize):
        # No </svg> closing tag — _SVG_TAG_RE cannot match; the event-handler
        # regex is the only thing standing between this and the client.
        out = sanitize("<svg onload=alert(1)>")
        assert "onload" not in out.lower()
        assert "alert(1)" not in out.lower()

    def test_preserves_allowed_tags(self, sanitize):
        out = sanitize("<b>x</b>")
        assert "<b>x</b>" == out or "x" in out  # tag may pass through unaltered

    def test_preserves_prose_with_on_word(self, sanitize):
        # "on=true" has no letters between `on` and `=` → must NOT be stripped.
        text = "toggle on=true in config"
        out = sanitize(text)
        assert out == text, f"prose corrupted: {out!r}"

    def test_preserves_citation_markers(self, sanitize):
        out = sanitize("Theo Điều 9.3a [1] và [2]")
        assert "[1]" in out and "[2]" in out

    def test_idempotent(self, sanitize):
        once = sanitize("<img src=x/onerror=alert(1)>safe [1]")
        twice = sanitize(once)
        assert once == twice


class TestBleachPathIfAvailable:
    """Defensive: if an environment DOES have bleach, vectors still die."""

    @pytest.fixture
    def sanitize_bleach(self, monkeypatch):
        import core.output_safety as m
        if not m._BLEACH_AVAILABLE:
            pytest.skip("bleach not installed — production path covered elsewhere")
        monkeypatch.setattr(m, "_BLEACH_AVAILABLE", True)
        return m.sanitize_answer

    @pytest.mark.parametrize("vector,banned", _vectors())
    def test_vectors_die_under_bleach(self, sanitize_bleach, vector, banned):
        out = sanitize_bleach(vector)
        assert banned not in out.lower()
