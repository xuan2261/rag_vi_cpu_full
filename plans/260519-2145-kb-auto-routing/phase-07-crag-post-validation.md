---
phase: 7
title: "CRAG post-validation"
status: pending
priority: P2
effort: "0.5d"
dependencies: [3]
---

# Phase 7: CRAG-Style Post-Validation

## Overview

Sau khi pipeline retrieval + rerank, nếu max_rerank_score < 0.25 AND routing_margin < δ_high → router đoán có thể sai → retry với KB-2 (top-2 candidate từ Phase 3). Inspired by CRAG paper (arxiv 2401.15884) corrective retrieval pattern.

## Requirements

**Functional:**
- `validate_retrieval(reranked_chunks, routing_decision) → ValidationResult`:
  - `should_retry`: bool
  - `retry_kb`: str | None — top-2 từ routing_decision
  - `confidence_signal`: float — max rerank score
- `retry_with_alternate_kb(query, retry_kb)` — re-runs hybrid_search + rerank with new KB.
**Note** (Validation Session 1): Phase 3 already filters `go_live=false` KBs from router pool, so top-2 should always be go_live in normal cases. The explicit go_live check is defensive — in degenerate cases (only 1 go_live KB available, top-2 is None or stale flag), retry is skipped. Original retrieval result is returned unchanged.

**Non-functional:**
- Latency budget retry path: P95 +800ms (full second pipeline). Acceptable cho rare path.
- Retry chỉ khi top-2 candidate có top1_sim đủ cao (>= abs_floor 0.3).

## Architecture

```
core/kb_router.py — extend với validate_retrieval() + retry decision

# In /ask flow (Phase 9 wires it):
1. router_decision = kb_router.route(query)
2. results = pipeline.run(query, kb=router_decision.kb_name)
3. validation = kb_router.validate_retrieval(results.reranked, router_decision)
4. if validation.should_retry:
       results = pipeline.run(query, kb=validation.retry_kb)
       analytics.log_crag_retry(...)
5. return results
```

## Related Code Files

- **Modify:** `core/kb_router.py` (add `validate_retrieval()`, ~50 LOC)
- **Modify:** `tests/test_kb_router.py` (extend với 8 tests)
- **Create:** `core/rag_logger` event type `crag_retry` (already extensible)

## TDD Implementation Steps

### Step 1 — Write failing tests for validation logic
- `test_validate_retrieval_no_retry_when_high_rerank_score`
- `test_validate_retrieval_no_retry_when_high_routing_margin`
- `test_validate_retrieval_triggers_retry_when_both_low`
- `test_validate_retrieval_picks_top2_kb_as_retry_target`
- `test_validate_retrieval_no_retry_when_top2_below_abs_floor`
- `test_validate_retrieval_no_retry_when_top2_kb_not_go_live` <!-- Added: Validation Session 1 -->
- `test_validate_retrieval_no_retry_when_already_retried` (idempotent guard via flag in routing_decision)

### Step 2 — Implement validate_retrieval()
- Pure function, ~40 LOC.
- Run tests — pass.

### Step 3 — Write failing tests for retry orchestration
- Mock pipeline.
- `test_retry_calls_pipeline_with_alternate_kb`
- `test_retry_logs_event_with_original_and_new_kb`
- `test_retry_returns_better_results_when_kb2_correct` (synthetic fixture)

### Step 4 — Implement retry orchestration
- Likely lives in `routes/ask.py` (Phase 9) — Phase 7 chỉ provide validate logic, retry execution là caller's responsibility.
- Run tests — pass.

### Step 5 — Edge case tests
- `test_retry_disabled_for_disambiguation_mode` (đã có user input, không retry)
- `test_retry_disabled_for_session_locked_kb` (user/system commitment, respect it)

## Success Criteria

- [ ] All ≥10 tests pass
- [ ] Synthetic test với 2 KBs: query route sai KB-1 → retry KB-2 → trả lời đúng
- [ ] Retry rate <5% trên 50 baseline queries (high retry rate = router calibration cần tune)
- [ ] Analytics event `crag_retry` recorded với original_kb, retry_kb, original_score, retry_score

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Retry rate quá cao → P95 latency double | Monitor analytics; adjust thresholds nếu >10% queries retry |
| Retry vẫn fail (KB-2 cũng không có answer) | Return original result với "không tìm thấy" message — không retry tiếp |
| CRAG false-positive (rerank score thấp vì query khó, không phải KB sai) | Combination với routing_margin reduces false-positive |
| Logging spam | Sample 10% events nếu rate quá cao |
