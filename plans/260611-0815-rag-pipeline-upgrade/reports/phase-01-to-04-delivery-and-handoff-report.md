# RAG Pipeline Upgrade — Phase 1→4 Delivery Report

**Date:** 2026-06-11 | **Branch:** feat/rag-pipeline-upgrade | **Commits:** 5 (master..HEAD)

## Scope shipped (validation 2026-06-11: Phase 1→4)

| Phase | Outcome | Key files |
|---|---|---|
| 1 Docs reconciliation | 10 live docs khớp luồng `_do_retrieval` thật; LangChain → Optional Integrations | CLAUDE.md, README.md, docs/* |
| 2 Regression gate + intent field | Gate chạy QUA `_do_retrieval` thật (fixture chunk thật + scorer deterministic, <2.1s); baseline floor đóng băng; field `intent` pin theo classifier | tests/test_rag_accuracy_regression_gate.py, gate_harness.py, fixture_corpus.json, scripts/measure_retrieval_latency.py |
| 3 Intent-aware retrieval | Classify 1 lần/request, truyền `ClassificationResult` xuyên suốt; override alpha/top_k chỉ khi conf≥0.5 + intent có corpus; fallback = cũ | core/query.py (`get_intent_aware_config`), routes/ask_pipeline.py, ask_prompt_builder.py, ask.py |
| 4 Delete dead layer | Xóa semantic_router.py + pipelines/ (7 file) + 3 router test (atomic); bỏ field `pipeline` (2 dataclass + 2 payload); docs "removed" | -10 file; core/intent_classifier.py, config/intents.yaml, routes/state.py |

## Verify

- Full suite: **1657 passed, 69 skipped, 0 failed** (~97s). Chênh so trước (1669) = -14 router/pipeline test đã xóa, +2 test mới (no-dead-import).
- Gate xanh trước+sau Phase 3; không dịch baseline (golden set mọi conf=0.25<0.5 → override không kích hoạt → hành vi y hệt cũ).
- Sync-leak test xanh TRƯỚC khi xóa router (F8): invariant ở global handler (UUID4 cid), không phải router (F10).
- Continuation 2026-06-12: live `/ask` latency baseline completed on 22 golden questions. Report: `reports/retrieval-latency-baseline-260612-084735.md`.
- Continuation tests: targeted regression **37 passed**; full suite **1659 passed, 70 skipped, 63 deselected**.

## Latency Baseline (2026-06-12)

| branch | n | retrieval p50/p95 | generation p50/p95 | total p50/p95 |
|---|---:|---:|---:|---:|
| standard | 22 | 4.1847s / 7.2162s | 25.5757s / 82.3209s | 33.0992s / 88.4319s |

Config note: `RETRIEVAL_RETRY_ENABLED=false` and `SELECTIVE_QUERY_EXPANSION_ENABLED=false` in current `.env`, so this baseline has no retry/expansion samples.

## Red-team findings đã đóng (16/16)

F1 (gate qua `_do_retrieval`), F4 (single classify), F5 (ngưỡng override 0.5 > threshold 0.2), F6 (chỉ wire intent có corpus), F7 (field intent per-intent), F8/F10 (sync-leak ở global handler), F11 (xóa atomic, no collection ImportError), F12 (no-dead-import test), F13 (bỏ `pipeline` khỏi payload), F14 (không thêm fallback mới).

## Lỗi audit/scope phát hiện thêm (ngoài 16 finding)

1. **golden-set bị gitignore:** `catalog.json`/`schema.json` (audit nói "ĐÃ CÓ") thực ra bị rule `*.json` chặn → chưa từng vào CI; `test_rag_accuracy_golden_schema.py` sẽ fail trên clone sạch. Đã thêm negation `!tests/_golden/rag_accuracy/*.json`.
2. **api/v1/version docs drift:** doc liệt kê capability `semantic_router` + app_version 2.5.x; code thật trả 6 cap khác + 2.0. Sửa doc khớp code.
3. **leak site thứ 2:** field `pipeline` rò qua cả `ask_session_endpoints.py:110` (`/ask/classify`), không chỉ `ask.py`. Đã bỏ cả 2.

## Unresolved (vòng sau / cần bạn quyết)

1. **Retry/expansion latency:** chưa có sample vì retry/expansion đang disabled trong `.env`. Nếu Phase 5 tối ưu retry CPU, chạy thêm baseline với retry enabled trước khi sửa logic retry.
2. **echo-rate/fallback-rate (F9):** answer-level (LLM), không đo được tại `_do_retrieval`. Cần answer-mode nightly (real model) — chưa dựng, optional.
3. **Phase 5 (retry CPU) + Phase 6 (subsection config):** giữ pending theo quyết định validation; Phase 5 nay có baseline standard để bắt đầu quyết định.
4. **PR status:** PR #1 đã tạo từ branch `feat/rag-pipeline-upgrade` sang `master`.
