---
phase: 10
title: "Groundedness validation wiring"
status: complete
priority: P2
effort: 3-5h
dependencies: []
---

# Phase 10 — Groundedness validation wiring

Finding: **H1 (HIGH)**. **DECIDED (validate 2026-05-30): wire it as soft-warning + retry @ threshold 0.5** — not hard-invalidation.

## Overview
`ResponseValidator.validate()` (`core/validation/response_validator_core.py:59-80`) only calls the hedging-phrase counter (`_assess_hallucination_risk` at `:69`, delegating to `assess_hallucination_risk` in `core/validation/hallucination_check.py:61`). The token-overlap groundedness signal `assess_hallucination_score` (`hallucination_check.py:72-92`, returns 0.0=grounded..1.0=ungrounded, has tests + golden pairs) is NEVER wired into `validate()`. Result: a confidently-worded fabrication with no hedging phrases passes validation.

## Decision (validate 2026-05-30) — soft-warning + retry @ 0.5
Confirmed by user:
1. Wire `assess_hallucination_score` into `validate()` (it was effectively off; user wants it ON).
2. Threshold = **0.5** (calibrated value from `hallucination_check.py:48-49`), as a named constant from one source.
3. Above threshold → record a groundedness issue that TRIGGERS A RETRY via `retry_orchestrator.py` and surfaces as a soft warning. Do **NOT** hard-invalidate: groundedness alone does not flip `is_valid` for the response. Not-found answers stay exempt. If retry still yields an ungrounded answer, fall back per existing orchestrator behavior (do not block the answer outright).

## Requirements (assuming user approves)
- `validate()` computes `assess_hallucination_score(response, context)` and, above the chosen threshold, records a groundedness issue.
- The chosen threshold is a named constant (not a magic number) sourced from one place.
- Retry/fallback behavior on the new issue matches the user's decision (retry vs warn vs invalidate).
- Existing passing answers in the test corpus are re-checked — any new failures are reviewed, not blindly accepted.

## Architecture
Data flow: `validate(response, context, question)` → existing checks → ADD token-overlap groundedness: `score = assess_hallucination_score(response, context)`; if `score > THRESHOLD` and not a valid not-found response → append issue + factor into `is_valid`. The not-found short-circuit (`:72`) must still exempt legitimate "không tìm thấy" answers.

## Related Code Files
**Modify:**
- `core/validation/response_validator_core.py:59-80` — wire `assess_hallucination_score` into `validate()`; add threshold constant.
- `core/validation/retry_orchestrator.py` — handle the new groundedness issue per user's decision.
**Read for context:**
- `core/validation/hallucination_check.py:72-92` (`assess_hallucination_score`), `:47-49` (threshold calibration note).
- `tests/_fixtures/hallucination_golden_pairs` (golden corpus referenced by the calibration comment).
**Create:**
- `tests/test_groundedness_wired_into_validate.py`

## Implementation Steps
1. **Decision recorded (validate 2026-05-30): soft-warning + retry @ 0.5** (see Decision section above) — proceed.
2. **(TDD first)** Write `tests/test_groundedness_wired_into_validate.py`:
   - `test_ungrounded_answer_flagged` — answer with content tokens absent from context → `validate()` reports a groundedness issue / `is_valid` False.
   - `test_grounded_answer_passes` — answer whose content tokens are in context → no groundedness issue.
   - `test_not_found_answer_exempt` — valid "không tìm thấy" answer → not flagged.
   - `test_threshold_is_single_source` — assert the threshold constant drives behavior (boundary case at THRESHOLD ± epsilon).
   Run → fail.
3. Wire the score into `validate()`; implement the chosen retry behavior.
4. Run the new test + the FULL validation suite + golden-pair tests; review any newly-failing pre-existing answers WITH the user before accepting.

## Todo List
- [x] Decision recorded (validate 2026-05-30): groundedness ON, threshold 0.5, soft-warning + retry
- [ ] Write failing groundedness-wiring tests
- [ ] Wire assess_hallucination_score into validate() with threshold constant
- [ ] Implement retry/warn/invalidate per decision
- [ ] Run full validation + golden-pair suite; review regressions with user

## Success Criteria
- Ungrounded fabrications are flagged; grounded + not-found answers pass; threshold is single-sourced; no unreviewed regression in the existing corpus.

## Risk Assessment
- **Likelihood High / Impact High:** turning on groundedness can reject currently-passing real answers (false positives), degrading UX. Mitigation: use the calibrated 0.5 threshold, exempt not-found answers, and run the full corpus before/after to quantify the delta — surface it to the user, do not silently ship.
- **Verified-decision guard:** if the user states groundedness was intentionally off, this phase is cancelled — do NOT re-enable on the strength of the audit alone.
