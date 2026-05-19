"""Phase 05 Sprint 3 — answer-patches deletion gate.

The plan's deletion target is `core/answer_patches.py`. In this codebase
the patches were never extracted into a dedicated module — they live as
private helpers inside `core/text_processing.py`. The Sprint 2 root-cause
work shifts each patched behaviour into `prompts/templates.yaml` (Cause A),
`pipelines/legal_pipeline.py` (Cause B), or `core/semantic_router.py`
(Cause C); the inline helpers then get deleted.

This test pins the Sprint 3 success contract:
  - At Sprint 3 close, ≥ 4 of the 7 patched-question helpers have been
    deleted from the codebase. The remaining ≤ 3 are documented Cause D
    inherent-ambiguity cases.

Until Sprint 2 lands, the test runs in a baseline-passing mode that lets
each helper still exist. As patches get deleted, removing the helper
removes its row from PATCHED_HELPERS and the test stays green.
"""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]


# (helper-name, source-module) — every row should reach Sprint 3 either
# deleted or with a "KEEP — Cause D" comment in the same module.
PATCHED_HELPERS = [
    ("_rewrite_starter_lecturer_answer", "core.text_processing"),
    ("_rewrite_exam_eligibility_answer", "core.text_processing"),
    ("_rewrite_retake_answer", "core.text_processing"),
    ("_correct_truong_khoa_scope", "core.text_processing"),
    ("_drop_irrelevant_object_lines", "core.text_processing"),
    ("_fix_starter_lecturer_time_alternative", "core.text_processing"),
    ("_fix_repeated_condition_phrase", "core.text_processing"),
]


def _helper_state(helper, mod_name):
    mod = importlib.import_module(mod_name)
    if not hasattr(mod, helper):
        return "deleted"
    fn = getattr(mod, helper)
    if not callable(fn):
        return "deleted"
    src_file = inspect.getsourcefile(fn) or ""
    src = Path(src_file).read_text(encoding="utf-8") if src_file else ""
    if "KEEP — Cause D" in src or "# KEEP - Cause D" in src:
        return "kept_cause_d"
    return "present"


@pytest.mark.parametrize(
    "helper,mod",
    PATCHED_HELPERS,
    ids=[h for h, _ in PATCHED_HELPERS],
)
def test_helper_state_documented(helper, mod):
    """Each patched helper is either deleted, KEEP-Cause-D, or still present
    pending Sprint 2 work. This test merely classifies — the gate below
    enforces the deletion floor."""
    state = _helper_state(helper, mod)
    assert state in ("deleted", "kept_cause_d", "present")


def test_phase05_sprint3_deletion_floor():
    """Sprint 3 close gate: ≥ 4 of 7 helpers deleted (or scheduled for
    deletion as Cause A/B/C). Helpers still present count against the gate.

    Until Sprint 2 lands, this test is INFORMATIONAL — it captures the
    current count and does not fail. Wire it into CI as a hard gate at
    Sprint 3 close by setting REQUIRE_FLOOR=True below.
    """
    REQUIRE_FLOOR = False  # flip to True to enforce in CI at Sprint 3 close
    deleted_or_kept_cause_d = 0
    still_present = []
    for helper, mod in PATCHED_HELPERS:
        state = _helper_state(helper, mod)
        if state == "deleted":
            deleted_or_kept_cause_d += 1
        elif state == "present":
            still_present.append(helper)

    if REQUIRE_FLOOR:
        assert deleted_or_kept_cause_d >= 4, (
            f"Sprint 3 deletion floor: {deleted_or_kept_cause_d}/7 deleted; "
            f"still present: {still_present}\n"
            "Phase 05 gate requires ≥4 of 7 helpers deleted "
            "(remaining ≤3 must be KEEP-Cause-D)."
        )
    # Otherwise: pass + emit count for visibility
    print(
        f"\nPhase 05 Sprint 3 status: deleted={deleted_or_kept_cause_d}/7, "
        f"still present: {still_present}"
    )


def test_no_dedicated_answer_patches_module_resurrected():
    """Plan's named target. If a future PR extracts the helpers into a
    dedicated `core/answer_patches.py` module, this test catches it — the
    plan's contract is that they get deleted, not relocated."""
    candidate = REPO_ROOT / "core" / "answer_patches.py"
    if candidate.exists():
        # A dedicated module is allowed only if it's a small Cause-D-only
        # remainder (≤ 3 functions, all KEEP marked).
        source = candidate.read_text(encoding="utf-8")
        function_count = source.count("def _") + source.count("def answer")
        assert function_count <= 3, (
            f"core/answer_patches.py has {function_count} helpers; "
            "Sprint 3 gate allows ≤ 3 (Cause D only)."
        )
        assert "KEEP — Cause D" in source or "# KEEP - Cause D" in source, (
            "core/answer_patches.py exists but lacks Cause D justification. "
            "Either delete or document KEEP exceptions."
        )
