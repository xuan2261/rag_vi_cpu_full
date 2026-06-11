---
phase: 5
title: "Reduce Retry CPU Cost (+ CRAG wiring spike)"
status: pending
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
1. Đọc baseline latency Phase 2 → xác định chỗ đắt nhất.
2. Đọc qwen3-plan phase-02/04 → chốt ranh giới (Phase 5 = chỉ retry_orchestrator).
3. Viết test call-count + không-cắt-nhầm-echo + sanitize.
4. Thêm điều kiện skip có giới hạn; đo latency + accuracy + echo/fallback-rate.
5. Spike CRAG: A/B `crag_lite_filter` sau rerank; chỉ giữ nếu cải thiện + set gate flag đúng.

## Success Criteria
- [ ] Latency p95 nhánh retry giảm so baseline; accuracy ≥ baseline.
- [ ] Echo-rate & fallback-rate KHÔNG tăng (F9).
- [ ] Fallback-extract qua `sanitize_answer`, LLM-retry count=0 ở case skip (F14).
- [ ] Ranh giới với qwen3-plan ghi rõ (F15).

## Risk Assessment
- Cắt retry làm tăng echo/context-dump (F9). Mitigation: chỉ skip case dư đã chứng minh; đo echo-rate; giữ retry cho echo+context-mạnh.
- Trùng qwen3-plan (F15). Mitigation: đọc trước, chốt ranh giới file.
- Spike CRAG vòng qua gate not-found (F3). Mitigation: set low-confidence flag khi toàn-incorrect; flag-gated A/B.
- Fallback short-circuit sanitize (F14). Mitigation: trả ans về caller, test XSS.
