"""The regex fallback sanitizer (used when bleach is unavailable) must neutralize
entity-encoded dangerous protocols and inline SVG/data-URI vectors. The browser
decodes HTML entities before acting on a URL, so the sanitizer's output must be
safe AFTER decoding, not merely free of the literal substring."""
from __future__ import annotations

import html

import pytest

import core.output_safety as osafe


@pytest.fixture
def force_fallback(monkeypatch):
    # Exercise the regex denylist path explicitly, independent of bleach.
    monkeypatch.setattr(osafe, "_BLEACH_AVAILABLE", False)


def test_entity_encoded_javascript_protocol_neutralized(force_fallback):
    out = osafe.sanitize_answer('<a href="jav&#x61;script:alert(1)">x</a>')
    # A browser would decode the entity; the decoded form must not be executable.
    assert "javascript:" not in html.unescape(out).lower()


def test_decimal_entity_encoded_javascript_neutralized(force_fallback):
    out = osafe.sanitize_answer('<a href="jav&#97;script:alert(1)">x</a>')
    assert "javascript:" not in html.unescape(out).lower()


def test_data_uri_neutralized(force_fallback):
    out = osafe.sanitize_answer('<a href="data:text/html,xxx">x</a>')
    assert "data:" not in html.unescape(out).lower()


def test_inline_svg_onload_neutralized(force_fallback):
    out = osafe.sanitize_answer("<svg onload=alert(1)></svg>")
    assert "onload" not in out.lower()
    assert "<svg" not in out.lower()
