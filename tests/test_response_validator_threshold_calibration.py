"""Phase 02 Cycle 2 - hallucination threshold calibration.

Closes:
  M3-correctness - the existing string-bucket _assess_hallucination_risk
                    only counts hedging phrases ("co the la", "thong thuong").
                    It misses the structural form of hallucination - LLM
                    invents tokens that have no support in the provided
                    context. Add a numeric token-overlap risk score and
                    calibrate so FP/FN rates stay below 10% on the golden
                    pairs.
"""
from __future__ import annotations

import pytest

from tests._fixtures.hallucination_golden_pairs import (
    GOLDEN_BAD_PAIRS,
    GOLDEN_GOOD_PAIRS,
)


_THRESHOLD = 0.5


@pytest.mark.parametrize(
    "pair",
    GOLDEN_GOOD_PAIRS,
    ids=lambda p: p["answer"][:40].replace(" ", "_"),
)
def test_grounded_answer_low_risk(pair):
    from core.response_validator import assess_hallucination_score
    score = assess_hallucination_score(pair["answer"], pair["context"])
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0
    assert score < _THRESHOLD, (
        f"False positive: grounded answer scored {score:.3f} (>= {_THRESHOLD})\n"
        f"answer:  {pair['answer']}\ncontext: {pair['context']}"
    )


@pytest.mark.parametrize(
    "pair",
    GOLDEN_BAD_PAIRS,
    ids=lambda p: p["answer"][:40].replace(" ", "_"),
)
def test_ungrounded_answer_high_risk(pair):
    from core.response_validator import assess_hallucination_score
    score = assess_hallucination_score(pair["answer"], pair["context"])
    assert score >= _THRESHOLD, (
        f"False negative: ungrounded answer scored {score:.3f} (< {_THRESHOLD})\n"
        f"answer:  {pair['answer']}\ncontext: {pair['context']}"
    )


def test_threshold_calibration_aggregate():
    """FP rate < 10% AND FN rate < 10% across the golden set."""
    from core.response_validator import assess_hallucination_score
    fp = sum(
        1 for p in GOLDEN_GOOD_PAIRS
        if assess_hallucination_score(p["answer"], p["context"]) >= _THRESHOLD
    )
    fn = sum(
        1 for p in GOLDEN_BAD_PAIRS
        if assess_hallucination_score(p["answer"], p["context"]) < _THRESHOLD
    )
    fp_rate = fp / len(GOLDEN_GOOD_PAIRS)
    fn_rate = fn / len(GOLDEN_BAD_PAIRS)
    assert fp_rate < 0.10, (
        f"FP rate {fp_rate:.0%} >= 10% - threshold too strict, lower it or "
        "broaden context-token allowlist"
    )
    assert fn_rate < 0.10, (
        f"FN rate {fn_rate:.0%} >= 10% - threshold too lax, raise it"
    )


def test_empty_inputs_score_zero():
    from core.response_validator import assess_hallucination_score
    assert assess_hallucination_score("", "") == 0.0
    assert assess_hallucination_score("", "any context") == 0.0


def test_score_is_clamped_in_unit_range():
    from core.response_validator import assess_hallucination_score
    s = assess_hallucination_score(
        "Tat ca tu nay deu khong co trong context",
        "abc xyz qrs",
    )
    assert 0.0 <= s <= 1.0
