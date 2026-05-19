---
phase: 8
title: "Auto-calibration"
status: pending
priority: P2
effort: "1d"
dependencies: [1, 3]
---

# Phase 8: Auto-Calibration of Thresholds

## Overview

Thay vì hard-code δ_high=0.15 / δ_low=0.05 / abs_floor=0.3, calibration script chạy embedding router trên toàn bộ sample_queries (labeled set), tính percentile distribution → set threshold tự động. Re-run khi: thêm KB mới hoặc sample_queries thay đổi >20%.

## Requirements

**Functional:**
- Script `scripts/calibrate-kb-router.py`:
  1. Collect tất cả sample_queries từ go_live KBs (label = source kb_name).
  2. Run router on each query, record (margin, top1_sim, correct).
  3. Compute thresholds:
     - δ_high = 80th percentile of margin trên correct routings
     - δ_low = 20th percentile of margin trên correct routings
     - abs_floor = mean(top1_sim) - 2*std(top1_sim) of incorrect routings (hoặc 0.3 nếu không đủ data)
  4. Persist vào `app_config.json` → `kb_router_thresholds`.
  5. Output: report file `plans/reports/kb-router-calibration-{date}.md`.
- Endpoint `POST /api/admin/kb-router/calibrate` (admin only) trigger script.
- Auto-trigger hook: gọi calibration khi `set_sample_queries()` hoặc `set_go_live(true)`.

**Non-functional:**
- Calibration time: ≤ 30s với 10 KBs × 10 samples = 100 queries.
- Idempotent: re-run cùng data → cùng thresholds.

## Architecture

```
scripts/calibrate-kb-router.py
core/kb_router_calibration.py (NEW, ~150 LOC)
  ├── collect_labeled_dataset(kb_manager) → list[(query, kb_name)]
  ├── run_router_on_dataset(router, dataset) → list[RoutingResult]
  ├── compute_thresholds(results) → dict
  ├── persist_thresholds(config_manager, thresholds)
  └── generate_report(results, thresholds, report_path)

routes/system_config.py — extend với /api/admin/kb-router/calibrate endpoint
```

## Related Code Files

- **Create:** `core/kb_router_calibration.py`
- **Create:** `scripts/calibrate-kb-router.py` (thin CLI wrapper)
- **Modify:** `routes/system_config.py` (add calibrate endpoint)
- **Modify:** `core/kb_pkg/crud.py` (auto-trigger hook on set_sample_queries / set_go_live)
- **Create:** `tests/test_kb_router_calibration.py`

## TDD Implementation Steps

### Step 1 — Write failing tests for dataset collection
- `test_collect_dataset_includes_only_go_live_kbs`
- `test_collect_dataset_labels_each_query_with_source_kb`
- `test_collect_dataset_handles_no_go_live_kbs_returns_empty`

### Step 2 — Implement collector
- Run tests — pass.

### Step 3 — Write failing tests for threshold computation
- `test_compute_thresholds_returns_percentiles`
- `test_compute_thresholds_falls_back_to_defaults_when_dataset_too_small` (<20 queries → use 0.15/0.05/0.3)
- `test_compute_thresholds_caps_extreme_values` (delta_high not >0.3, delta_low not <0.02)
- `test_compute_thresholds_with_zero_correct_routings_returns_defaults`

### Step 4 — Implement threshold computation
- numpy percentile.
- Run tests — pass.

### Step 5 — Write failing tests for persistence
- `test_persist_thresholds_writes_app_config_json`
- `test_persist_thresholds_overwrites_previous`
- `test_persist_thresholds_atomic` (write to temp + rename)

### Step 6 — Implement persistence
- Use existing `core/app_config.AppConfigManager`.
- Run tests — pass.

### Step 7 — Write failing tests for end-to-end calibration
- `test_calibration_e2e_with_synthetic_kbs`
- Setup 3 mock KBs với 10 samples each → run calibration → verify thresholds in plausible range.

### Step 8 — Implement script + endpoint + auto-trigger hook
- Script: thin wrapper.
- Endpoint: admin-only, returns report path.
- Hook: in `set_sample_queries`, schedule async calibration (non-blocking).
- Run tests — pass.

### Step 9 — Generate report (markdown)
- `test_generate_report_includes_threshold_values`
- `test_generate_report_includes_per_kb_accuracy`
- `test_generate_report_includes_misclassified_examples` (top 10)

### Step 10 — Manual integration test
- Phase 1 + 2 + 3 đã xong → có 2 KBs với samples → chạy calibration thật → verify report sane.

## Success Criteria

- [ ] All ≥15 tests pass
- [ ] Real calibration on 2 KBs với samples produces non-default thresholds
- [ ] Report markdown legible cho admin
- [ ] Auto-trigger hook không block `set_sample_queries` (async)
- [ ] Re-run calibration is idempotent given same dataset

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Sample_queries quá nhỏ → percentile không representative | Floor: <20 queries dataset → fall back to defaults + warning |
| Sample_queries không phản ánh real-world distribution | Document limitation; admin có thể thêm `additional_calibration_queries` field sau (Phase 2+) |
| Calibration overfit to existing KBs | Re-calibrate khi thêm KB mới (auto-trigger handles this) |
| Async hook race condition | Use threading.Lock around persist step |
