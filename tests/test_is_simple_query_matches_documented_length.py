"""is_simple_query length threshold must match its documented behaviour.

The docstring claimed a "< 50 chars" simple-query cutoff while the code used
len(q) > 100. The live threshold (100) is the tuned behaviour and drives
routing, so the docstring was reconciled to match the code. This pins the
length boundary so the two can't drift again.
"""

from __future__ import annotations

from core.query import is_simple_query


def test_query_just_under_threshold_is_simple():
    q = "a" * 100  # exactly 100 chars, single word, no conjunctions
    assert is_simple_query(q) is True


def test_query_over_threshold_not_simple():
    q = "a" * 101
    assert is_simple_query(q) is False


def test_docstring_documents_hundred_char_threshold():
    assert "100" in (is_simple_query.__doc__ or "")
    # The stale "< 50 chars" wording must be gone.
    assert "50 char" not in (is_simple_query.__doc__ or "")
