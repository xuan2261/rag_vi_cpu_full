---
phase: 2
title: "Golden-Set Expansion + Latency Baseline"
status: done
priority: P1
effort: "1.5d"
dependencies: []
---

# Phase 2: Golden-Set Expansion + Latency Baseline

<!-- Updated: Validation Session 1 - gate = fixture index nhỏ cho CI; effort 1d→1.5d -->

## Overview
Nền tảng cho mọi thay đổi retrieval. Biến golden-set sẵn có thành **regression gate chạy QUA `_do_retrieval`** bằng **fixture index nhỏ cho CI** (quyết định validation 2026-06-11), thêm chiều `intent` để đo per-intent, và đo **latency baseline p50/p95** để quyết ưu tiên Phase 5 bằng số.

## Requirements
- Functional: gate phải chạy qua `_do_retrieval` (mode `answer` hoặc integration test gọi thẳng `_do_retrieval`). Mode `retrieval` của runner KHÔNG đủ — nó bỏ qua `_do_retrieval`/retry/expansion/validation (red-team F1).
- Functional: thêm field `intent` vào schema + catalog + sửa runner báo accuracy nhóm theo intent (F7) — tiền đề cho Phase 3.
- Functional: mở rộng case theo **coverage thật của corpus** (daotao+chucdanh), KHÔNG đặt KPI cứng 40-60. ≥5 case mỗi intent CÓ corpus (legal/definition/general/role-rank) + edge (unanswerable, wrong-kb, off-topic đã có tag). KHÔNG bịa case technical/comparison khi corpus trống (F16).
- Functional: latency baseline ghi `retrieval_time`/`generation_time` nhánh standard vs retry vs expansion.
- Non-functional: gate = **fixture index nhỏ chạy qua `_do_retrieval` trong CI** (đã chốt validation). Xây fixture: corpus rút gọn (vài chunk từ daotao+chucdanh) + embedding nhẹ hoặc mock deterministic. Bổ sung nightly full-eval (model thật) là tùy chọn, không bắt buộc đợt này (F2).

## TDD: Tests First
1. **Quyết định hạ tầng gate trước**: đọc `scripts/run_rag_accuracy_eval.py` + `core/rag_eval.py` xác nhận cần model/index. Chọn: (a) nightly full-eval, hoặc (b) integration test với fixture index nhỏ chạy qua `_do_retrieval`. Ghi rõ vào plan.
2. Thêm field `intent` vào `schema.json`; chạy `tests/test_rag_accuracy_golden_schema.py` (đỏ nếu schema sai) → cập nhật case.
3. Mở rộng catalog theo coverage thật; validate schema.
4. Viết regression-gate test chạy QUA `_do_retrieval`, chốt baseline number (gồm metric **echo-rate, fallback-rate** cho Phase 5 — F9, không chỉ must_contain).
5. Script latency p50/p95 theo nhánh; chạy ≥20 query; ghi `reports/`.

## Architecture
Tái dùng `tests/_golden/rag_accuracy/*`, `scripts/run_rag_accuracy_eval.py`, `core/rag_eval.py`. Gate gọi `_do_retrieval` (không phải `hybrid_search` trực tiếp) để phủ đúng code Phase 3/5 sửa. Latency tận dụng `model_performance_tracker` timing.

## Related Code Files
- Modify: `tests/_golden/rag_accuracy/catalog.json` (+ field intent, + case theo corpus)
- Modify: `tests/_golden/rag_accuracy/schema.json` (+ intent)
- Create: `tests/test_rag_accuracy_regression_gate.py` (chạy qua `_do_retrieval`, đo accuracy + echo-rate + fallback-rate)
- Create: `scripts/measure_retrieval_latency.py` (p50/p95 standard vs retry vs expansion)
- Modify: `core/rag_eval.py` / `scripts/run_rag_accuracy_eval.py` (báo per-intent)
- Read trước: `scripts/run_rag_accuracy_eval.py:68-104`, `core/rag_eval.py:76-84`

## Implementation Steps
1. Đọc runner + rag_eval; quyết hạ tầng gate (nightly vs fixture-integration).
2. Thêm field intent vào schema; gán intent cho 22 case hiện có.
3. Bổ sung case mỗi intent có corpus (không bịa technical/comparison).
4. Viết gate test qua `_do_retrieval` + metric echo/fallback; chốt baseline.
5. Script latency; chạy; ghi p50/p95 vào `reports/`; quyết ưu tiên Phase 5.

## Success Criteria
- [x] Gate chạy QUA `_do_retrieval`, chốt baseline retrieval-level (accuracy/article-hit; echo/fallback là answer-level nightly, deferred).
- [x] Schema có field intent; runner báo per-intent.
- [x] Case mở rộng theo corpus thật (không bịa nguồn).
- [x] Báo cáo latency p50/p95 theo nhánh trong `reports/`: `retrieval-latency-baseline-260612-084735.md`.
- [x] Quyết định hạ tầng gate + ưu tiên Phase 5 ghi vào plan.md.

## Latency Baseline (2026-06-12)

Measured against live `/ask` on `127.0.0.1:8008` with real model/index, 22 golden questions, production config from `.env`.

| branch | n | retrieval p50/p95 | generation p50/p95 | total p50/p95 |
|---|---:|---:|---:|---:|
| standard | 22 | 4.1847s / 7.2162s | 25.5757s / 82.3209s | 33.0992s / 88.4319s |

Notes:
- `RETRIEVAL_RETRY_ENABLED=false` and `SELECTIVE_QUERY_EXPANSION_ENABLED=false` in current production config, so no retry/expansion branch samples were produced.
- Baseline run exposed two production-contract issues fixed in this continuation: `retrieval_with_fusion` did not accept per-query `alpha`/`bm25_boost`, and sync `/ask` did not return timing `metrics` on normal RAG responses.

## Risk Assessment
- "CI gate không cần model" mâu thuẫn runner cần model (F2). Mitigation: quyết dứt điểm bước 1 — nightly full-eval hoặc fixture index nhỏ; ghi effort thật (có thể > 1d nếu xây fixture).
- Bịa nguồn để đạt số case → gate sai (F16). Mitigation: bỏ KPI 40-60, theo corpus.
- Gate đo nhầm tầng (F1). Mitigation: bắt buộc qua `_do_retrieval`.
