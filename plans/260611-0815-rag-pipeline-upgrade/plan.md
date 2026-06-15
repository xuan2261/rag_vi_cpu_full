---
title: "RAG Pipeline Upgrade: Intent-Aware Retrieval, Dead-Code Cleanup & Corpus-Robust Heuristics"
status: complete_with_caveats
created: 2026-06-11
branch: master
mode: deep
tdd: true
blockedBy: []
blocks: []
---

# RAG Pipeline Upgrade

## Overview

Nâng cấp hệ RAG theo 4 mục tiêu user: tăng độ chính xác, giảm độ trễ CPU, dọn dead-code, thêm năng lực. Xương sống: **trích per-intent search-profile vào `_do_retrieval`** (Phương án C), giữ nguyên các tầng phòng vệ (retry/validation/sanitize), rồi xóa lớp pipeline chết + làm bền heuristic trước khi corpus mở rộng.

**Ràng buộc cứng:** giữ hành vi hiện tại, mọi thay đổi retrieval phải qua golden-set regression gate trước/sau.

**Nguồn:** [Audit Report](../reports/pipeline-review-and-upgrade-proposal-260611-0746-rag-pipeline-audit-report.md) (§8 = quyết định đã chốt).

## Source Context (đã xác minh + đã sửa sau red-team)

- Production answer path: `routes/ask.py` → `_do_retrieval` (`routes/ask_pipeline.py`) → `get_pipeline_config` (`core/query.py`, chỉ simple/complex).
- `intent_classifier.classify()` trả `ClassificationResult.search_config` (alpha/top_k/use_rerank) — đọc trực tiếp được, KHÔNG cần `semantic_router`. **LƯU Ý (red-team F4):** `_do_retrieval` HIỆN KHÔNG gọi `classify()` — classify chỉ chạy ở `ask.py:750` (metadata) + `ask_prompt_builder.py:52` (`select_template_by_intent`). Phase 3 phải classify 1 lần đầu request và truyền `ClassificationResult` xuyên suốt, không "tái dùng kết quả sẵn có".
- Confidence threshold thực tế = **0.2** (`config/intents.yaml:122`); 0.3 chỉ là code default. 1 keyword khớp = score 0.25 → dễ over-route.
- `semantic_router.py` + `pipelines/*.py` (6 file) = dead trong production. Leak-on-exception invariant KHÔNG do router giữ mà do **global handler** `core/error_handlers.py:33-36,70` + SSE except `routes/ask_streaming_handler.py:408-426`.
- Golden-set ĐÃ CÓ: `tests/_golden/rag_accuracy/catalog.json` (22 case, KB daotao+chucdanh) + `scripts/run_rag_accuracy_eval.py` (cần model+index thật, mode `retrieval` bỏ qua `_do_retrieval`, mode `answer` gọi `/ask`) + `tests/test_rag_accuracy_golden_schema.py`. Schema CHƯA có field `intent`.
- `crag_evaluation.py` = **dead code** (0 caller production); KB-routing dùng module KHÁC `kb_router_crag.py`. `crag_lite_filter():161` đã grade+filter+rewrite.
- Heuristic cứng corpus HVHQ: `core/search.py` (`_select_relevant_subsection:165`, `_should_skip_for_query:220`, `_strip_pham_chat_section:47`) chọn ở mức **subsection trong thân điều**; metadata index chỉ tới **article-level** (`core/chunking.py:329-348`).

## Cross-Plan Dependencies

| Quan hệ | Plan | Status | Ghi chú |
|---|---|---|---|
| Liên quan | 260531-1826-rag-accuracy-evaluation-contextual-retrieval | complete | Nền golden-set/eval — không block |
| Liên quan | 260419-1412-qwen3-pipeline-optimization | pending | Context-budget/latency chạm Phase 5 — đọc trước khi làm P4 |

## Phases

| # | Phase | Priority | Effort | Status | BlockedBy |
|---|---|---|---|---|---|
| 1 | [Docs Reconciliation + LangChain Demote](phase-01-docs-reconciliation.md) | P1 | 1h | ✅ done | — |
| 2 | [Golden-Set Expansion + Latency Baseline](phase-02-golden-set-and-latency-baseline.md) | P1 | 1.5d | ✅ done | — |
| 3 | [Intent-Aware Retrieval Config](phase-03-intent-aware-retrieval.md) | P1 | 0.5d | ✅ done | 2 |
| 4 | [Delete Dead Pipeline Layer](phase-04-delete-dead-pipeline-layer.md) | P2 | 2h | ✅ done | 3 |
| 5 | [Reduce Retry CPU Cost (+ CRAG wiring spike)](phase-05-reduce-retry-cpu-cost.md) | P2 | 0.5d | ✅ done with caveat | 2 |
| 6 | [Config-Driven Subsection Selection](phase-06-metadata-driven-subsection.md) | P2 | 0.5d | ✅ done | 2 |

> Phase 7 (CRAG grading + semantic groundedness) đã **CẮT** sau red-team: `crag_lite_filter` (`core/crag_evaluation.py:161,234`) + `validate_response_with_feedback` (`core/validation/retry_orchestrator.py:46`) đã làm gần đủ. Phần còn giá trị (wire `crag_lite_filter` sau rerank + đo A/B) gộp thành spike trong Phase 5.

## Execution Order

`1 → 2 → (baseline đo xong, qua _do_retrieval) → 3 → 4`, song song `5, 6` sau khi Phase 2 xong. Phase 6 ưu tiên do **corpus sẽ mở rộng** (Q5).

**Phạm vi đợt này:** Phase 1→6 complete. Phase 5 đóng với caveat: không có pre-change retry-enabled/answer-mode baseline, nên report hiện tại là guardrail tương lai, không phải proof before/after tuyệt đối.

## Acceptance Criteria (toàn plan)

- [x] Regression gate chạy QUA `_do_retrieval` (integration test fixture gọi thẳng `_do_retrieval`), KHÔNG dựa mode `retrieval` (F1). → `tests/test_rag_accuracy_regression_gate.py`.
- [x] Gate xanh trước+sau Phase 3 (chạm retrieval). Latency baseline live `/ask`: `reports/retrieval-latency-baseline-260612-084735.md`.
- [~] Không regress citation/article-hit & answerable/unanswerable: gate retrieval-level xanh (floor giữ nguyên). echo-rate/fallback-rate là metric answer-level (LLM) — KHÔNG đo tại ranh giới `_do_retrieval`, thuộc answer-mode nightly (deferred) (F9).
- [x] `sanitize_answer` + low-confidence gating BẤT BIẾN: Phase 3/4 KHÔNG thêm fallback mới; sync-leak test xanh (F14).
- [x] Docs khớp luồng production thật (10 file docs đang hoạt động đã sửa).
- [x] Zero import của `semantic_router`/`pipelines` trong code (gồm `conftest.py`) + docs "removed" (F12). → `tests/test_no_dead_pipeline_imports.py`.

## Notes

- `ck plan create` (claudekit 3.23.0) trả exit 0 nhưng không tạo file — plan này tạo thủ công bằng Write. Phase status toggle sẽ thử `ck plan check`; nếu lỗi, sửa bảng thủ công.

## Red Team Review

### Session — 2026-06-11
**Reviewers:** 4 (Security Adversary, Failure Mode Analyst, Assumption Destroyer, Scope & Complexity Critic) qua `code-reviewer`.
**Findings:** 16 (16 accepted, 0 rejected — tất cả có evidence file:line).
**Severity:** 3 Critical, 6 High, 7 Medium.

| # | Finding | Severity | Disposition | Applied To |
|---|---|---|---|---|
| F1 | Gate mode `retrieval` bỏ qua `_do_retrieval` → an toàn giả | Critical | Accept | Phase 2, plan Acceptance |
| F2 | Phase 7 trùng `crag_lite_filter`+validator; tiền đề "CRAG cho KB-routing" sai (dead code) | Critical | Accept | Cắt Phase 7 → spike Phase 5 |
| F3 | Phase 6 hướng (a) bất khả thi — metadata article-level, heuristic subsection | Critical | Accept | Phase 6 → hướng (b) config |
| F4 | Phase 3 "intent đã chạy sẵn trong `_do_retrieval`" sai — phải classify + truyền xuyên suốt | High | Accept | Phase 3, plan Source |
| F5 | Threshold thật 0.2 không phải 0.3; 1 keyword=0.25 → over-route | High | Accept | Phase 3 (ngưỡng override ≥0.5) |
| F6 | Chỉ 2-3 intent có corpus; technical/comparison config chết | High | Accept | Phase 3 (chỉ wire intent có corpus) |
| F7 | Golden-set thiếu field `intent` → không đo per-intent | High | Accept | Phase 2 |
| F8 | Sau xóa router test, `/ask` sync mất phủ leak-on-exception | High | Accept | Phase 4 (test sync-leak trước) |
| F9 | Phase 5 cắt retry → context-dump; gate must_contain xanh giả | High | Accept | Phase 2 (echo/fallback-rate) + Phase 5 |
| F10 | Leak invariant định vị sai tầng (global handler, không phải `_do_retrieval`) | Medium | Accept | Phase 4 |
| F11 | ImportError lúc collection làm hỏng cả suite | Medium | Accept | Phase 4 (xóa atomic) |
| F12 | Sót `conftest.py:43` + docs refs | Medium | Accept | Phase 1 + Phase 4 |
| F13 | Field `pipeline` vẫn rò ra API response | Medium | Accept | Phase 4 |
| F14 | Fallback mới có thể short-circuit trước `sanitize_answer` | Medium | Accept | Phase 5 |
| F15 | Phase 5 chồng lấn qwen3-plan | Medium | Accept | Phase 5 (ranh giới: chỉ retry_orchestrator) |
| F16 | Phase 2 KPI 40-60 ép bịa nguồn | Medium | Accept | Phase 2 (theo corpus) |

**User decisions (2026-06-11):** Cắt Phase 7 → spike trong Phase 5; Phase 5 = chỉ LLM-retry (adaptive cho qwen3-plan); Phase 6 hướng (b) config-driven 0.5d; áp dụng tất cả accepted.

**Lỗi sự thật propagate từ audit report đã sửa:** "CRAG chỉ phục vụ KB-routing" (thật: crag_evaluation dead, KB-routing dùng kb_router_crag); "classifier đã chạy sẵn trong `_do_retrieval`" (thật: chỉ ở ask.py:750 + ask_prompt_builder); leak invariant ở global handler không phải router.

### Whole-Plan Consistency Sweep
- Phase 7 file đã xóa; mọi tham chiếu "Phase 7"/"P8"/"2d"/"1.5d" trong plan.md đã cập nhật.
- Threshold 0.2 nhất quán giữa plan.md Source + Phase 3.
- "qua `_do_retrieval`" nhất quán giữa plan Acceptance + Phase 2 + Phase 3.
- Phase 6 đổi tên "Config-Driven" (không còn "metadata-driven" mâu thuẫn); tên file giữ nguyên để khỏi vỡ link.
- Ranh giới Phase 5↔qwen3 ghi ở Phase 5 + cross-plan table.
- Không còn mâu thuẫn chưa giải quyết.

## Validation Log

### Session — 2026-06-11
**Questions:** 4 asked (red-team đã chạy trước nên Verification Pass skip theo guard).

| Quyết định | Chốt | Áp vào |
|---|---|---|
| Hạ tầng gate (F1/F2) | **Fixture index nhỏ cho CI** — integration test gọi `_do_retrieval` với corpus rút gọn + embedding nhẹ/mock; ~+0.5d xây fixture | Phase 2 |
| qwen3-plan (F15) | **Giữ riêng** — qwen3 vẫn sống, làm sau; Phase 5 chỉ đụng `retry_orchestrator` | Phase 5, cross-plan table |
| Nhánh git | **Feature branch** `feat/rag-pipeline-upgrade` từ master | Toàn plan |
| Phạm vi đợt này | **Phase 1→4 trước**; Phase 5/6 hoãn tới khi có baseline | Execution Order |

**Effort Phase 2 cập nhật:** 1d → ~1.5d (gồm xây fixture index nhỏ cho CI gate).
**Tác động:** Phase 5/6 vẫn trong plan nhưng KHÔNG triển khai đợt này. Gate Phase 2 nay có đường chạy CI rõ ràng (fixture), giải quyết mâu thuẫn nội tại F2.

### Whole-Plan Consistency Sweep (validation)
- Execution Order ghi rõ phạm vi Phase 1→4; Phase 5/6 đánh dấu hoãn.
- Phase 2 pin hướng fixture (khớp quyết định gate); effort cập nhật.
- Cross-plan table qwen3 = "giữ riêng" nhất quán với Phase 5 ranh giới.
- Không mâu thuẫn mới.

### Continuation — 2026-06-12

**Latency baseline live `/ask`:** `reports/retrieval-latency-baseline-260612-084735.md`

| branch | n | retrieval p50/p95 | generation p50/p95 | total p50/p95 |
|---|---:|---:|---:|---:|
| standard | 22 | 4.1847s / 7.2162s | 25.5757s / 82.3209s | 33.0992s / 88.4319s |

**Config note:** current `.env` has `RETRIEVAL_RETRY_ENABLED=false` and `SELECTIVE_QUERY_EXPANSION_ENABLED=false`; therefore this baseline has no retry/expansion branch samples. Phase 5 should either start from standard-branch latency or run an explicit retry-enabled baseline before changing retry logic.

**Fixes required to measure:** `retrieval_with_fusion` now accepts `alpha`/`bm25_boost` from `_do_retrieval`; sync `/ask` normal RAG responses now expose `metrics` (`retrieval_time`, `generation_time`, `total_time`) like low-confidence/streaming paths.

**Phase 5 retry-enabled latency:** `reports/retrieval-latency-baseline-260612-144457.md`

| branch | n | retrieval p50/p95 | generation p50/p95 | total p50/p95 |
|---|---:|---:|---:|---:|
| standard | 14 | 4.2948s / 7.4162s | 31.1851s / 71.9621s | 37.0445s / 78.2085s |
| retry | 8 | 6.8603s / 8.0822s | 0.0s / 40.8281s | 8.2817s / 50.0s |

**Phase 5 answer-mode guard:** `reports/rag-accuracy-eval-260612-145552.md`

- 22 cases, 0 errors; `top3_source_hit=0.8421`, `article_hit=0.7368`, `citation_valid=0.7368`, `not_found_pass=1.0`.
- Retry/validator counters: `retrieval_retry_count=8`, `validator_fallback_rate=0.3182`, `echo_response_rate=0.0`.
- Report endpoint was warm/cache-hit for latency; use this run for quality/validator counters, not latency comparison.

### Continuation — 2026-06-15

**Phase 6 complete:** subsection heuristics externalized behind `SUBSECTION_RULES_ENABLED`.

- Added `config/subsection_rules.yaml` and cached loader `core/subsection_rules.py`.
- `core/search.py` now runs config-driven keep/skip rules first, with legacy heuristics preserved as rollback/fallback.
- Added config defaults: `SUBSECTION_RULES_ENABLED`, `SUBSECTION_RULES_PATH`; pinned direct `PyYAML` dependency.
- Validation: `tests/test_search.py tests/test_config_values.py tests/test_rag_accuracy_regression_gate.py` → `68 passed`; full suite → `1668 passed, 70 skipped, 63 deselected`.

### Finalization — 2026-06-15

- Phase 5 closed as `done_with_caveat`: retry skip, CRAG no-wire decision, latency guardrail, and answer-mode guard are complete; caveat is no pre-change retry-enabled baseline.
- Phase 1→6 implementation scope is complete.
