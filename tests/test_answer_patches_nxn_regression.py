"""Phase 05 Sprint 1 - NxN regression matrix for answer patches.

Closes H2-refac. Sprint 2 deletes one patch per PR. For each removed
patch we re-run the rubric on EVERY question in the catalog with the
other patches still active. This catches the case where removing the
prompt-fix for question A reaches a place where it had been silently
fixing question B too, and B regresses without anyone noticing.

Marked `integration` (real LLM required). The non-integration shape test
guarantees the matrix is well-formed even when LLM is unavailable.
"""
from __future__ import annotations

import importlib

import pytest

from tests._fixtures.patched_questions_catalog import (
    PATCH_FUNCTIONS_MODULE,
    PATCHED_QUESTIONS,
)
from tests.test_answer_patches_acceptance import assert_rubric, real_llm_client  # noqa: F401


_NOOP = lambda x, *a, **kw: x  # noqa: E731


def _matrix_ids():
    return [(removed["id"], probed["id"])
            for removed in PATCHED_QUESTIONS
            for probed in PATCHED_QUESTIONS]


@pytest.mark.integration
class TestAnswerPatchesNxNRegression:
    """For each (removed_patch, probed_question) cell of the NxN matrix:
    disable the removed patch only, run probed_question's rubric, must pass."""

    @pytest.mark.parametrize(
        "removed_patch_id,probed_question_id",
        _matrix_ids(),
        ids=lambda v: v if isinstance(v, str) else "",
    )
    def test_other_questions_still_pass_when_one_patch_removed(
        self,
        removed_patch_id: str,
        probed_question_id: str,
        monkeypatch,
        real_llm_client,
    ):
        removed_q = next(q for q in PATCHED_QUESTIONS if q["id"] == removed_patch_id)
        probed_q = next(q for q in PATCHED_QUESTIONS if q["id"] == probed_question_id)

        mod = importlib.import_module(PATCH_FUNCTIONS_MODULE)
        if hasattr(mod, removed_q["patch_function"]):
            monkeypatch.setattr(mod, removed_q["patch_function"], _NOOP)

        for variant in probed_q["question_variants"]:
            response = real_llm_client.post(
                "/ask", json={"question": variant, "kb": probed_q["kb"]}
            )
            assert response.status_code == 200, (
                f"variant {variant!r} returned {response.status_code}: {response.text}"
            )
            assert_rubric(probed_q, variant, response.json().get("answer", ""))


class TestNxNMatrixShape:
    """Shape test - runs WITHOUT a real LLM. Verifies the matrix is square
    and that every catalog entry shows up on both axes."""

    def test_matrix_is_square(self):
        n = len(PATCHED_QUESTIONS)
        assert len(_matrix_ids()) == n * n

    def test_every_question_appears_as_removed_and_probed(self):
        ids = {q["id"] for q in PATCHED_QUESTIONS}
        removed_axis = {pair[0] for pair in _matrix_ids()}
        probed_axis = {pair[1] for pair in _matrix_ids()}
        assert removed_axis == ids
        assert probed_axis == ids
