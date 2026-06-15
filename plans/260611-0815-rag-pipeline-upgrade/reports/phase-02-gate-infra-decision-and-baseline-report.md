# Phase 2 — Gate Infrastructure Decision + Baseline

**Date:** 2026-06-11 | **Branch:** feat/rag-pipeline-upgrade

## Gate infrastructure (decision locked)

Chốt: **fixture corpus nhỏ + scorer deterministic (token-overlap) chạy qua `_do_retrieval` THẬT**.

Lý do (đo bằng dữ liệu, không suy đoán):
- Model BGE embedding+reranker trên CPU load >30s → vi phạm giới hạn gate (<30s). Real-model = nightly (deferred, optional).
- `index/*/metadata.json` bị **gitignore** → không có trong CI. Slim copy `tests/_golden/rag_accuracy/fixture_corpus.json` (181 chunk THẬT: daotao 73 + chucdanh 108) là test asset track được.
- Chỉ fake `hybrid_search`/`rerank_passages` (cần model); MỌI tầng khác chạy code THẬT (intent filter, dedup, adaptive, format_context) → gate phủ đúng orchestration Phase 3/4 sửa (red-team F1).

Files:
- `tests/_golden/rag_accuracy/gate_harness.py` — fake state + token-overlap scorer.
- `tests/_golden/rag_accuracy/fixture_corpus.json` — corpus thật (hermetic).
- `tests/test_rag_accuracy_regression_gate.py` — gate, baseline floor, per-intent, intent-drift pin.

## Baseline đóng băng (master, scorer token-overlap)

| metric | floor |
|---|---|
| answerable_cases | 19 |
| top1_source_hit | 19/19 |
| top3_source_hit | 19/19 |
| article_hit | 10/19 |
| must_contain_pass | 11/19 |
| not_found_pass | 22/22 |

Gate = 4 test, ~2.1s. Số tuyệt đối article/must_contain thấp vì scorer là proxy yếu (không phải BGE) — **mục tiêu là sàn chống regress**, không phải accuracy tuyệt đối.

## Phạm vi gate (minh bạch)

- Gate đo **retrieval-orchestration** tại ranh giới `_do_retrieval` (source/article hit, must_contain trên context retrieved) + thread alpha/top_k tới live call site.
- KHÔNG chứng minh accuracy *gain* từ intent-alpha — scorer bỏ qua alpha khi rank (chỉ capture). Gain thật cần BGE real → answer-mode nightly (Phase 5 deferred).
- **echo-rate/fallback-rate** (F9) là metric answer-level (LLM sinh câu trả lời) → KHÔNG đo được tại `_do_retrieval` (hàm dừng trước LLM). Thuộc answer-mode nightly. KHÔNG bịa số.

## Intent field (F7)

- Schema `+intent` (enum legal/technical/comparison/definition/general). Catalog 22 case gán intent = **output classifier THẬT** (deterministic), pin bằng `test_catalog_intent_matches_live_classifier` chống drift.
- Phân bố: legal=8, general=7, definition=4, comparison=2, technical=0.
- Xác nhận sống F5/F6: `late_exam_entry`/`paraphrase_exam_eligibility`→comparison chỉ vì "hơn"; `off_topic_weather`→definition vì "thế nào". comparison/technical phần lớn artifact keyword, không corpus thật.

## Case expansion (deviation, tôn trọng F16)

KHÔNG bịa case cho intent trống corpus (technical) hoặc artifact (comparison). Giữ 22 case grounded sẵn. legal/general có ≥5; definition=4 (borderline, phần lớn artifact "là gì"). Mở rộng case grounded = vòng sau khi có nguồn corpus xác minh.

## Latency

`scripts/measure_retrieval_latency.py` — p50/p95 theo nhánh (standard/retry/expansion) qua `/ask` thật. CHƯA execute: env không load được model+faiss, Phase 5 (latency) deferred. Script exit non-zero + không ghi file giả khi không có server. Ưu tiên Phase 5 quyết sau khi có số thật.

## Unresolved

- Latency baseline số thật: cần chạy script trên máy có server+model (ngoài env hiện tại).
- Answer-mode nightly (echo/fallback + accuracy gain real-model): chưa dựng, optional đợt này.
