# Phase 05 Sprint 1 Close — Catalog, Baseline, Rubric Infrastructure

**Date**: 2026-05-19 23:00
**Severity**: Medium
**Component**: `tests/_fixtures/patched_questions_catalog.py`, `tests/test_answer_patches_acceptance.py`, `tests/test_answer_patches_nxn_regression.py`, `tests/_golden/answer_baseline/`
**Status**: Resolved (Sprint 1 gate closed; Sprint 2 unblocked)
**Commit**: `d17c461` — 14 files, +566

## What Happened

Sprint 1 delivered the full acceptance-test infrastructure for Phase 05: 7-question catalog with `kb` field (`chucdanh`/`daotao`), 7 frozen baseline JSONs captured via real Qwen3-1.7B-Q4 (~6.5 min wall time, patches monkey-patched to noop), rubric test class, and NxN 7×7 regression scaffold. Shape test green (49 cells). Sprint 2 is unblocked.

The surprise: `TestAnswerPatchesRubric` (patches ENABLED) failed 6 of 7. The patches don't actually satisfy the rubric the master plan assumed they would. Specific failures:

- `lecturer_object_filter`: answer still contains "học viên" despite `_drop_irrelevant_object_lines` running
- `starter_lecturer_alt_phrasing`: "TRƯỜNG SQ" absent despite `_fix_starter_lecturer_time_alternative` running

Only `repeated_condition_dedup` passed.

## The Brutal Truth

We built acceptance tests assuming the patches were working. They aren't — or at least not to the standard the rubric demands. Six of seven patches are cosmetic band-aids that don't actually fix the structural problem they were supposed to fix. The rubric exposed this immediately. That's the point of TDD, but it still stings: Sprint 1 was supposed to confirm the baseline is solid before Sprint 2 deletes things. Instead it revealed the baseline is already broken.

The xfail-strict contract is the right call, but it means Sprint 2 isn't just "delete patch + verify" — it's "diagnose why the patch never worked, fix root cause, then delete." That's harder and slower than the plan assumed.

## Technical Details

```
FAILED tests/test_answer_patches_acceptance.py::TestAnswerPatchesRubric::test_answer_meets_structural_rubric[lecturer_object_filter]
  AssertionError: [lecturer_object_filter] forbidden term 'học viên' present in answer

FAILED tests/test_answer_patches_acceptance.py::TestAnswerPatchesRubric::test_answer_meets_structural_rubric[starter_lecturer_alt_phrasing]
  AssertionError: [starter_lecturer_alt_phrasing] missing required term (any of ['TRƯỜNG SQ', 'trường sĩ quan']) for variant 'Bao lâu thì giảng viên mới tập sự xong?'
```

Failing IDs collected in `_SPRINT2_PENDING_IDS` set; `@pytest.mark.xfail(strict=True)` applied. Strict mode means each Sprint 2 PR that fixes a root cause must remove the matching id — if it doesn't, the test flips to XPASS and fails CI.

Code-reviewer catch: baseline JSONs had hardcoded Windows paths (`D:\NCKH_2025\...`). Fixed via `_normalize_citations()` helper + in-place rewrite of all 7 captured files to repo-relative POSIX before commit.

## What We Tried

- Ran rubric with patches enabled expecting green → 6 failures
- Considered loosening rubric thresholds → rejected; rubric is the contract, not the patches
- Applied xfail-strict as Sprint 2 contract rather than papering over with skip

## Root Cause Analysis

The patches were written to fix LLM output post-hoc, not to satisfy a formal rubric. Nobody had written down what "correct" looked like before writing the patches. Sprint 1 is the first time a formal rubric existed. The patches were always weaker than assumed — they just weren't tested against anything rigorous until now.

## Lessons Learned

- Write the rubric before writing the patch. Every patch in `core/answer_patches.py` was written without a formal acceptance criterion. That's why 6 of 7 fail the first rubric they've ever seen.
- `xfail(strict=True)` is a contract, not a workaround. Each id in `_SPRINT2_PENDING_IDS` is a debt token. Sprint 2 PRs pay them off one at a time.
- Normalize file paths before committing golden fixtures. Windows absolute paths in JSON are a portability bomb — caught by code review, fixed before push.

## Next Steps

- Sprint 2 unblocked: serialised per-question root-cause diagnosis + fix + delete, ≥4 of 7 floor
- First PR: diagnose `_rewrite_starter_lecturer_answer` (Cause A/B/C classification), fix, remove from `_SPRINT2_PENDING_IDS`, delete patch
- If root cause turns out to be retrieval ranking (Cause B/C) rather than prompt (Cause A), document divergence from master plan assumption in sprint-2 journal when that PR lands

## Open Questions

1. NxN regression budget: operator workstation runs ~45s/query against `daotao`/`chucdanh`. Full 49-cell NxN per Sprint 2 PR = ~73 min. Worth scoping NxN to "removed-patch row only" (7 cells per PR) or caching per-variant LLM output across same-PR cells?
2. 6 xfail entries assume Sprint 2 fixes prompt template (Cause A). If root cause is retrieval ranking (Cause B/C), the fix scope widens — document divergence in sprint-2 journal when first PR lands.
