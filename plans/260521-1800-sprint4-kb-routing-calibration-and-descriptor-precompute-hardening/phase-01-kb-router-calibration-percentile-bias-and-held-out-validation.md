# Sprint 4 Phase 01 — KB-Router Calibration: Held-Out Validation + Percentile Bias Fix

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (calibration self-reinforcement)
**Closes:** E-M-3
**TDD:** Yes

## Context Links

- Defect: `core/kb_router_calibration.py:69-102` — fits AND evaluates on same set; 80/20 percentile is arbitrary; no held-out validation; degenerate-dataset path silently ships defaults
- Calibration is invoked from KB go-live transition (admin-gated) — not user-facing, but bias affects every routed query

## Overview

Calibration computes routing thresholds from the same `sample_queries` it uses to evaluate routing accuracy. If samples have a particular margin distribution (e.g. all easy queries with high margins), `delta_high = p80(correct_margins)` will be very large → SILENT zone shrinks → more BADGE / RERANK_TIEBREAK at runtime than calibration suggests. Inverse on hard datasets.

Fix: train/eval split, refuse to persist if held-out accuracy < pre-calibration accuracy, ship structured report (mean/std/percentiles) so admins see the bias before applying.

## Key Insights

- **Don't change percentiles arbitrarily.** 80/20 isn't wrong — it's untested. Ship the data so admins judge.
- Held-out split: 80% fit, 20% validate; refuse to persist if held-out routing accuracy worse than current
- Floor: skip calibration entirely if combined dataset < 80 (need ≥16 held-out samples for binomial stderr ≈ 0.12 at p=0.7; previous 40-sample floor put gate inside one-sample noise — see [[F-FMA-04]] in Red Team Review)
- Gate uses Wilson 95% lower bound on holdout accuracy, not raw point estimate, so accept/reject is power-aware not seed-flap
- Always emit a structured calibration report (JSON) — admin can audit before flipping
- Bonus: detect imbalanced labels (one KB dominates) and warn

## Requirements

### Functional
- `compute_thresholds(results)` returns thresholds + `validation_report` dict (mean/std/per-KB accuracy/p25/p50/p75 of correct + incorrect margins)
- New `compute_thresholds_with_holdout(results, *, train_ratio=0.8, seed=0)`:
  - Sort results deterministically by `(expected_kb, query)` BEFORE shuffle so dataset order doesn't depend on `kb_manager.list_kbs()` iteration ordering
  - Split shuffled `results` 80/20 via `random.Random(seed).shuffle(copy)`
  - Compute thresholds from train
  - Re-evaluate on held-out: gate via Wilson 95% lower bound — accept only when `wilson_lower(holdout_correct, holdout_total) ≥ baseline_accuracy * 0.95`
  - Returns `{thresholds, train_accuracy, holdout_accuracy, holdout_lower_bound, baseline_accuracy, accept: bool, reject_reason: str | None}`
- `persist_thresholds` must respect `accept=False` → return False, do NOT write
- Total samples < 80 → skip calibration entirely, return defaults + report `reason="insufficient_data"` (raised from 40 to lift binomial stderr below the 5% gate; cf. [[F-FMA-04]])
- Per-KB sample count < 5 → exclude that KB's samples from training (cold-start bias)

### Non-functional
- Deterministic: fixed `seed` reproduces
- O(N log N) sort; N <100 typically; cheap
- No new dependencies (numpy already in)

## Architecture

```
BEFORE
─────
collect_labeled_dataset → run_router_on_dataset → compute_thresholds → persist_thresholds
                                                  (uses ALL results)

AFTER
─────
collect_labeled_dataset
  → balance_dataset (drop KBs with <5 samples)
  → run_router_on_dataset
  → split_train_holdout (80/20, deterministic)
  → compute_thresholds(train)
  → evaluate_on_holdout(thresholds, holdout)
  → if accept: persist_thresholds, write report
  → else: return defaults + report explaining why rejected

ValidationReport
  ─ thresholds: {delta_high, delta_low, abs_floor}
  ─ train_size, holdout_size
  ─ train_accuracy, holdout_accuracy, baseline_accuracy (always-pick-default)
  ─ per_kb_accuracy
  ─ correct_margin_quantiles {p25, p50, p75}
  ─ incorrect_top1_quantiles
  ─ accept: bool
  ─ reject_reason: str | null
```

## Related Code Files

**Modify:**
- `core/kb_router_calibration.py` — add split + holdout + report
- `routes/knowledge_base.py` — go-live transition writes report alongside thresholds
- (optional) `static/index.html` admin panel — surface calibration report

**Tests (NEW):**
- `tests/test_kb_router_calibration_held_out_split_deterministic.py`
- `tests/test_kb_router_calibration_rejects_when_holdout_worse.py`
- `tests/test_kb_router_calibration_skips_below_dataset_floor.py`
- `tests/test_kb_router_calibration_excludes_kb_with_few_samples.py`
- `tests/test_kb_router_calibration_report_includes_per_kb_accuracy.py`
- `tests/test_kb_router_calibration_persist_respects_accept_flag.py`

## Implementation Steps (TDD)

### Step 1 — Failing test: deterministic split
1. `test_split_train_holdout_deterministic`:
   - 100-result fixture; call `split_train_holdout(results, seed=42)` twice
   - Assert identical train, holdout
   - Assert sizes 80/20 (within ±1)
2. Run → MUST fail (function doesn't exist)

### Step 2 — Implement `split_train_holdout`
1. `random.Random(seed).shuffle(copy)`; slice
2. Run → MUST pass

### Step 3 — Failing test: rejects when holdout worse
1. `test_rejects_calibration_when_holdout_accuracy_drops`:
   - Construct synthetic results where train suggests aggressive thresholds, but holdout would route incorrectly
   - Call `calibrate_with_holdout(results)` → assert `accept=False`, `reject_reason` set
2. Run → MUST fail

### Step 4 — Implement `evaluate_on_holdout`
1. For each held-out result, recompute decision using new thresholds + the same `top1_sim` and `margin` already captured (no need to re-embed)
2. Compare predicted vs expected
3. Return accuracy and `wilson_lower_bound(correct, total, z=1.96)`
4. Reject if `wilson_lower_bound(holdout) < baseline_accuracy * 0.95` (power-aware gate; raw point-estimate gate at N=8-16 is statistical noise — see [[F-FMA-04]])
5. Run → MUST pass

### Step 5 — Failing test: dataset floor
1. `test_skip_calibration_when_total_below_80`:
   - 60-result fixture; call calibrator → returns defaults; report says `reason="insufficient_data"`; thresholds NOT persisted
2. Run → MUST fail

### Step 6 — Implement floor + per-KB filter
1. Add `_DATASET_FLOOR = 80` (raised from 40 per [[F-FMA-04]] — keeps holdout stderr below the 5% gate)
2. `_balance_dataset(results)`: count per `expected_kb`; drop entries from KBs with <5 samples (return remaining + dropped count for report)
3. Skip if remaining < _DATASET_FLOOR
4. Run → MUST pass

### Step 7 — Per-KB report
1. `test_report_includes_per_kb_accuracy_and_quantiles`:
   - Multi-KB fixture
   - Assert report has `per_kb_accuracy[kb] = (correct, total, accuracy)`
   - Assert `correct_margin_quantiles` has p25/p50/p75
2. Use existing `_per_kb_accuracy`; add quantile calc
3. Run → MUST pass

### Step 8 — Persist respects accept flag
1. `test_persist_thresholds_skipped_when_accept_false`:
   - Mock `config_manager.update_kb_router_thresholds`
   - Call `persist_thresholds(config_manager, thresholds, accept=False)` → not called
2. Add `accept` param; default True; skip write if False
3. Run → MUST pass

### Step 9 — Wire into go-live
1. In `routes/knowledge_base.py` (or wherever go_live transition triggers calibration), capture `report`
2. Write report to `data/calibration_reports/{timestamp}.json` via `from core._atomic_io import _write_text_atomic` (shipped in Phase 00; NOT the Sprint 1 P2 helper, which is module-private to `core/app_config.py` — see [[F-AD-1]])
3. Log structured event: `CALIBRATION_DECIDED accept=true holdout_accuracy=0.91 holdout_lower_bound=0.84 train_accuracy=0.88`

<!-- Updated: Validation Session 1 - Phase 00 atomic-io prep ships shared helper before Phase 01 -->
<!-- Updated: Validation Session 1 - Q1 chose Phase 0 prep over reorder/duplicate -->


### Step 10 — Test: report persisted
1. `test_calibration_report_written_to_disk_with_atomic_write`:
   - Trigger go-live transition; assert file exists; valid JSON; required keys
2. Run → MUST pass

## Todo List

- [ ] split_train_holdout deterministic (sort-then-shuffle)
- [ ] evaluate_on_holdout with Wilson lower bound
- [ ] Dataset floor 80
- [ ] Per-KB filter <5
- [ ] Report includes quantiles + per-KB accuracy + holdout_lower_bound
- [ ] persist respects accept flag
- [ ] Calibration report persisted atomically (imports `core/_atomic_io._write_text_atomic` shipped in Phase 00, NOT Sprint 1 P2 private helper)
- [ ] Structured log event on calibration decision
- [ ] All 6 tests pass
- [ ] No regression on `tests/test_kb_router_calibration_*` existing

## Success Criteria

- 6 new tests pass
- Old calibration tests adjusted to call new API where they overlap (deprecation path)
- Hand-run on default fleet: report shows ≥3 KBs with ≥10 samples; held-out accuracy printed; thresholds applied OR rejected with reason

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Existing fleets have <40 samples → calibration permanently disabled | Medium | Medium | Document admin escape: `--force-calibrate` flag (logged) |
| Determinism broken by Python set ordering elsewhere | Low | Low | Use `random.Random(seed)`, list(), explicit sort by query string |
| 5-sample-per-KB floor too aggressive | Low | Low | Make configurable via app_config |

## Security Considerations

- Calibration is admin-gated already; no new attack surface
- Report contains `query` text from sample_queries (defined by admin) — not user data; safe

## Next Steps

- Phase 02 descriptor pre-compute
