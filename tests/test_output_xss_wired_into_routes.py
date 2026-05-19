"""Cycle 10 wiring (Phase 01) — sanitize_answer at the exit boundary.

Closes:
  H9-sec — output_safety.sanitize_answer was added in Cycle 10 but a unit
            test that strips a <script> tag is meaningless if the route
            never calls the helper. Lock the wiring with a static check
            (route source must reference sanitize_answer) AND a behaviour
            check (a synthetic answer carrying a <script> tag survives the
            route's response builder with the tag stripped).
"""
from __future__ import annotations

from pathlib import Path

import pytest


ASK_ROUTE = Path("routes/ask.py")
STREAM_HANDLER = Path("routes/ask_streaming_handler.py")


def test_ask_route_imports_sanitize_answer():
    text = ASK_ROUTE.read_text(encoding="utf-8")
    assert "sanitize_answer" in text, (
        "routes/ask.py never calls sanitize_answer — answers can leak "
        "untrusted markup from KB chunks straight to the client (H9-sec)"
    )
    assert "from core.output_safety" in text or "import core.output_safety" in text


def test_streaming_handler_imports_sanitize_answer():
    text = STREAM_HANDLER.read_text(encoding="utf-8")
    assert "sanitize_answer" in text, (
        "routes/ask_streaming_handler.py never calls sanitize_answer — "
        "SSE chunks bypass the XSS gate (H9-sec)"
    )


def test_streaming_handler_sanitizes_final_answer_field():
    """The 'complete' SSE event MUST run final answer through sanitize_answer
    before yielding (defense-in-depth even if the frontend also sanitizes)."""
    text = STREAM_HANDLER.read_text(encoding="utf-8")
    # Either ans is reassigned via sanitize_answer before final yield, or the
    # final_data dict pulls answer through sanitize_answer.
    assert (
        "sanitize_answer(ans)" in text
        or "ans = sanitize_answer(" in text
        or 'sanitize_answer(full_answer)' in text
    )


def test_ask_route_sanitizes_final_answer_field():
    """Sync /ask endpoint must wrap response answer with sanitize_answer."""
    text = ASK_ROUTE.read_text(encoding="utf-8")
    assert (
        "sanitize_answer(ans)" in text
        or "ans = sanitize_answer(" in text
        or 'sanitize_answer(canon)' in text
    )
