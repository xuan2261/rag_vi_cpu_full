"""Sync /ask path must clamp out-of-range citation refs like the streaming path.

The streaming orchestrator clamps `[7]` down to the available source count via
`_clamp_out_of_range_citations`. The synchronous `clean_response_text` historically
called the placeholder normalizer with `num_passages=0`, making the clamp a no-op,
so a sync answer citing `[7]` with only 3 sources leaked the bogus reference.
"""

from __future__ import annotations

import re

from core.text_pkg.clean_response import clean_response_text


def test_citation_seven_with_three_sources_clamped():
    answer = "Theo quy định, ứng viên phải đáp ứng các điều kiện sau [7]."
    cleaned = clean_response_text(answer, num_passages=3)

    refs = [int(n) for n in re.findall(r"\[(\d+)\]", cleaned)]
    assert refs, f"expected at least one citation, got: {cleaned!r}"
    assert all(1 <= r <= 3 for r in refs), (
        f"out-of-range citation not clamped to [1,3]: {cleaned!r}"
    )


def test_default_num_passages_leaves_citation_untouched():
    # Existing callers pass no num_passages; behaviour must be unchanged (no clamp).
    answer = "Theo quy định [7]."
    cleaned = clean_response_text(answer)
    assert "[7]" in cleaned
