---
phase: 5
title: "Reduce Retry CPU Cost (+ CRAG wiring spike)"
status: done_with_caveat
priority: P2
effort: "0.5d"
dependencies: [2]
---

# Phase 5: Reduce Retry CPU Cost (+ CRAG wiring spike)

## Overview
Giảm độ trễ nhánh xấu trên CPU bằng cách cắt chi phí LLM dư thừa, KHÔNG giảm accuracy/chất lượng. Ưu tiên thực tế quyết bằng latency baseline Phase 2. Gộp spike nhỏ: đánh giá wire `crag_lite_filter` sau rerank (phần còn giá trị của Phase 7 đã cắt).

## Requirements
- Functional: cắt LLM-retry-lần-2 trong `validate_response_with_feedback` CHỈ ở case đã chứng minh dư (vd missing_citations điểm rất cao), KHÔNG cắt ở case echo khi context mạnh (red-team F9 — context mạnh là lúc retry DỄ thành công nhất; cắt sẽ tụt xuống context-dump thô).
- Functional: ranh giới với qwen3-plan — Phase 5 CHỈ đụng `core/validation/retry_orchestrator.py` (LLM-retry-skip). Adaptive-selection/context-budget để cho `260419-1412-qwen3-pipeline-optimization` (F15). Ghi ranh giới file.
- Functional (spike): đánh giá gọi `crag_lite_filter` (`crag_evaluation.py:161`) sau rerank, đo A/B; CHỈ wire nếu cải thiện. Nếu wire: phải set low-confidence flag cho gate ở caller (`_is_very_low_confidence_context`/`exhausted`) khi grade toàn-incorrect, để không đẩy context rỗng vào LLM (red-team F3 từ Phase 7).
- Non-functional: accuracy ≥ baseline; **echo-rate & fallback-rate không tăng** (đo từ Phase 2). Mọi fallback-extract qua `sanitize_answer` boundary ở caller (F14) — nhánh mới TRẢ `ans` về caller, không tự return ra response.

## TDD: Tests First
1. Test call-count: case missing_citations điểm rất cao + context mạnh → đi fallback-extract, KHÔNG gọi `llm.create_chat_completion` lần 2 (mock LLM, assert count=0).
2. Test KHÔNG cắt nhầm: case echo + context mạnh → VẪN retry (giữ hành vi, F9).
3. Test sanitize boundary: context chứa payload XSS + trigger fallback-extract → response cuối đã `sanitize_answer`, LLM-retry count=0 (F14).
4. Regression gate: accuracy ≥ baseline; echo-rate/fallback-rate ≤ baseline; latency p95 nhánh xấu < baseline.

## Architecture
Sửa `core/validation/retry_orchestrator.py`: thêm điều kiện skip LLM-retry CHỈ cho case dư đã chứng minh, trả `ans` về caller (qua sanitize). Spike CRAG: nhánh tùy chọn sau rerank trong `_do_retrieval`, flag-gated, set gate flag khi toàn-incorrect.

## Related Code Files
- Modify: `core/validation/retry_orchestrator.py:157-209` (điều kiện skip LLM-retry)
- Modify (spike, flag-gated): `routes/ask_pipeline.py` (gọi `crag_lite_filter` sau rerank + set low-confidence flag nếu toàn-incorrect)
- Read trước: `plans/260419-1412-qwen3-pipeline-optimization/phase-02,phase-04` (ranh giới — F15); `core/crag_evaluation.py:161,234`; `routes/ask.py:324,530` (gate ở caller)

## Implementation Steps
1. Đọc baseline latency Phase 2 → xác định chỗ đắt nhất. **Done 2026-06-12:** standard branch total p95 88.4319s; retry/expansion disabled nên chưa có retry branch sample.
2. Đọc qwen3-plan phase-02/04 → chốt ranh giới (Phase 5 = chỉ retry_orchestrator). **Done 2026-06-12:** context budget/adaptive selection để riêng cho qwen3-plan.
3. Viết test call-count + không-cắt-nhầm-echo + sanitize. **Done 2026-06-12:** `tests/test_crag_lite_validator_feedback.py`.
4. Thêm điều kiện skip có giới hạn; đo latency + accuracy + echo/fallback-rate. **Done 2026-06-12:** skip LLM retry cho missing-citations + strong context; retry vẫn chạy cho echo. Retry-enabled latency report: `reports/retrieval-latency-baseline-260612-144457.md`. Answer-mode quality report: `reports/rag-accuracy-eval-260612-145552.md`.
5. Spike CRAG: A/B `crag_lite_filter` sau rerank; chỉ giữ nếu cải thiện + set gate flag đúng. **Done 2026-06-12 as no-wire decision:** `crag_lite_filter` adds LLM grading calls; no evidence it improves latency/quality on current production baseline. See `reports/phase-05-crag-spike-no-wire-report.md`.

## Success Criteria
- [~] Latency p95 nhánh retry measured on retry-enabled env: retry retrieval p50/p95 `6.8603s / 8.0822s`, total p50/p95 `8.2817s / 50.0s`; no pre-change retry-enabled baseline exists, so use this as the next guardrail, not as proof of before/after reduction.
- [~] Echo/fallback guard measured answer-mode: `echo_response_rate=0.0`, `validator_fallback_rate=0.3182`, `errors=0`; no pre-change answer-mode baseline exists, so compare future changes against `reports/rag-accuracy-eval-260612-145552.md`.
- [x] Fallback-extract qua `sanitize_answer`, LLM-retry count=0 ở case skip (F14).
- [x] Ranh giới với qwen3-plan ghi rõ (F15).

## Progress Log

### 2026-06-15
- Closed Phase 5 as done with caveat: implementation, CRAG no-wire decision, retry-enabled latency guardrail, answer-mode echo/fallback guard, and tests are complete.
- Caveat: no pre-change retry-enabled/answer-mode baseline exists, so Phase 5 reports are future guardrails rather than a strict before/after reduction proof.

### 2026-06-12
- Implemented bounded skip in `core/validation/retry_orchestrator.py`: missing citations with strong context (`top_rerank_score > 0.9`) goes straight to fallback extraction without spending a second LLM retry.
- Guarded F9: echo responses with strong context still use LLM retry.
- Guarded F14: sync `/ask` sanitize boundary remains after `validate_response_with_feedback`.
- CRAG spike result: no-wire. `crag_lite_filter` would add at least one LLM grading call after rerank and may add a rewrite call; current baseline is already generation-dominated and retry/expansion branches are disabled, so no production wiring without a future flagged A/B.
- Retry-enabled latency baseline collected with env overrides (`RETRIEVAL_RETRY_ENABLED=true`, `SELECTIVE_QUERY_EXPANSION_ENABLED=true`): standard n=14 total p50/p95 `37.0445s / 78.2085s`; retry n=8 total p50/p95 `8.2817s / 50.0s`; no expansion samples.
- Answer-mode eval collected on 22 golden cases: `top3_source_hit=0.8421`, `article_hit=0.7368`, `citation_valid=0.7368`, `not_found_pass=1.0`, `retrieval_retry_count=8`, `validator_fallback_rate=0.3182`, `echo_response_rate=0.0`, `errors=0`. Endpoint was warm/cache-hit for latency, so use only quality/validator counters from this answer report.

## Risk Assessment
- Cắt retry làm tăng echo/context-dump (F9). Mitigation: chỉ skip case dư đã chứng minh; đo echo-rate; giữ retry cho echo+context-mạnh.
- Trùng qwen3-plan (F15). Mitigation: đọc trước, chốt ranh giới file.
- Spike CRAG vòng qua gate not-found (F3). Mitigation: set low-confidence flag khi toàn-incorrect; flag-gated A/B.
- Fallback short-circuit sanitize (F14). Mitigation: trả ans về caller, test XSS.
