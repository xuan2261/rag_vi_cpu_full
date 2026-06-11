---
phase: 3
title: "Intent-Aware Retrieval Config"
status: pending
priority: P1
effort: "0.5d"
dependencies: [2]
---

# Phase 3: Intent-Aware Retrieval Config (Phương án C)

## Overview
Lấy lợi ích accuracy của per-intent tuning bên trong engine production. Classify MỘT lần đầu request, truyền `ClassificationResult` xuyên suốt (retrieval → template → metadata) để set `alpha`/`top_k`/`template` theo intent, giữ NGUYÊN retry/expansion/adaptive/dedup/validation/sanitize.

## Requirements
- Functional: classify 1 lần, truyền `ClassificationResult` vào cả `_do_retrieval` và `build_prompts` — khử classify lặp (hiện đã 2 lần: `ask.py:750` + `select_template_by_intent`). KHÔNG giả định "intent đã chạy sẵn trong `_do_retrieval`" (red-team F4 — hiện `_do_retrieval` chỉ gọi `get_pipeline_config`).
- Functional: chỉ override alpha/top_k khi confidence ĐỦ CAO. Threshold classify hiện hành = **0.2** (`intents.yaml:122`), KHÔNG phải 0.3 (F5). Đặt ngưỡng override retrieval-config riêng, CAO hơn (≥0.5 ≈ ≥2 keyword) để tránh over-route trên từ phổ biến ("tàu"/"giữa"/"thế nào").
- Functional: chỉ wire profile cho intent CÓ golden coverage (legal/definition/general + role-rank). technical/comparison fallback simple/complex tới khi corpus phủ (F6).
- Non-functional: KHÔNG regress golden gate (qua `_do_retrieval`); một nguồn classify duy nhất cho cả alpha + template (F4 chống lệch config↔template).
- Constraint: khu trú `core/query.py` + `routes/ask_pipeline.py` + `routes/ask_prompt_builder.py`. Tên hàm thật là `select_template_by_intent` (alias `_` trong ask_pipeline.py:19).

## TDD: Tests First
1. Unit test `get_intent_aware_config(classification)`: legal→alpha~0.7/top_k 8, definition→alpha~0.85/top_k 4, general→fallback. (ĐỎ — chưa có.)
2. Test over-route guard: query chứa 1 keyword phổ biến ("tàu", "giữa") + confidence < 0.5 → KHÔNG override (giữ simple/complex). Golden case từ-bẫy.
3. Test single-source: alpha-intent và template-intent đến từ CÙNG một `ClassificationResult` (không classify 2 lần lệch ngưỡng).
4. Test backward-compat: query không-intent → hành vi = `get_pipeline_config` cũ.
5. Regression gate (qua `_do_retrieval`) trước+sau → ≥ baseline, đo per-intent.

## Architecture
Classify 1 lần ở đầu request (sync `api_ask` + stream `_build_stream_response`), truyền `ClassificationResult` vào `_do_retrieval` và `build_prompts`. `get_intent_aware_config`: nếu confidence ≥ ngưỡng-override(≥0.5) VÀ intent ∈ {có-corpus} → merge search_config; else fallback simple/complex. Template từ cùng classification.

## Related Code Files
- Modify: `core/query.py` (thêm `get_intent_aware_config(classification)`, giữ `get_pipeline_config` fallback)
- Modify: `routes/ask_pipeline.py` (`_do_retrieval` nhận classification thay vì tự `get_pipeline_config`)
- Modify: `routes/ask.py` (classify 1 lần, truyền xuống — `api_ask` ~526, `_build_stream_response` ~320)
- Modify: `routes/ask_prompt_builder.py` (`select_template_by_intent` nhận classification thay vì classify lại)
- Read: `core/intent_classifier.py:35-43,81-85,218`, `config/intents.yaml`

## Implementation Steps
1. Đọc `select_template_by_intent` (ask_prompt_builder.py:48) + chỗ classify metadata (ask.py:750) để hợp nhất.
2. Viết `get_intent_aware_config`; định ngưỡng-override ≥0.5 tách khỏi threshold 0.2.
3. Classify 1 lần đầu request; truyền `ClassificationResult` vào `_do_retrieval` + `build_prompts` + metadata.
4. Wire chỉ intent có corpus; còn lại fallback.
5. Unit tests + regression gate per-intent; tinh chỉnh alpha/top_k qua `intents.yaml` (config, không code) nếu intent nào regress.

## Success Criteria
- [ ] Classify 1 lần/request (không tăng số lần classify so hiện tại).
- [ ] Over-route guard xanh (từ-bẫy + confidence thấp → không override).
- [ ] Regression gate per-intent ≥ baseline; query không-intent giữ hành vi cũ.
- [ ] alpha + template đến từ cùng classification (không lệch ngưỡng).

## Risk Assessment
- Over-route do ngưỡng thấp (F5). Mitigation: ngưỡng-override ≥0.5 + golden từ-bẫy.
- Scope phình vì phải refactor truyền classification (F4). Mitigation: classifier keyword-based (rẻ); refactor signature khu trú; rollback = revert.
- Config chết cho intent không corpus (F6). Mitigation: chỉ wire intent có golden case.
