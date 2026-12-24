# Tổng Quan Codebase - RAG Vietnamese CPU

**Phiên bản:** V7.1 | **Cập nhật:** 2026-12-24

---

## Thống Kê Tổng Quan

| Metric | Giá trị |
|--------|---------|
| `core/` Python files (đệ quy) | 94 |
| `routes/` Python files (đệ quy) | 21 (13 routers đăng ký trong `core/app_factory.py`) |
| Test files (`tests/**/test_*.py`) | 287 (+ golden catalog 68 câu) |
| Production manifest nhẹ | `requirements-zero-torch.txt` (17 gói, 0 PyTorch) |

---

## Cấu Trúc Thư Mục

```text
rag_vi_cpu_full/
├── index_and_run.py            # Entry point (~737 LOC) - CLI, startup, build_index_for_kb
├── requirements-zero-torch.txt # Zero-PyTorch manifest cho CPU 8 GB RAM & Docker
├── core/                       # Core engine (94 file .py gồm subpackages)
├── routes/                     # API routes (21 file .py, 13 routers đăng ký)
├── adapters/                   # LangChain integration (tùy chọn)
├── prompts/                    # templates.yaml (9 templates)
├── config/                     # intents.yaml, subsection_rules.yaml
├── scripts/                    # benchmark_v7.py, start_v7_zero_torch.ps1, verify_v7_deploy.ps1, ...
├── static/                     # Frontend + libs offline (Chart.js, Marked.js, DOMPurify 3.5.1)
├── tests/                      # 287 test files + tests/_golden/rag_accuracy/catalog_v7_extended.json
├── _archive/                   # Archived dead code
└── docs/                       # Documentation
```

### V7.1 Core Modules & Scripts Mới

| File | LOC | Vai trò |
|------|-----|---------|
| `core/onnx_embedding.py` | 279 | `OnnxInt8Embedding`, `has_onnx_model`, `resolve_onnx_model_file`, dynamic padding, `ORT_SEQUENTIAL` |
| `core/onnx_reranker.py` | 109 | `OnnxInt8Reranker`, length-sorted micro-batching (`batch_size=4`) |
| `core/bm25_index.py` | 157 | `BM25SIndex` (`bm25s`, `mmap=True`, `allow_pickle=False`), `tokenize_vi_dual` (`đ→d`) |
| `core/llama_server_client.py` | 233 | `LlamaServerClient` (`cache_prompt: True`, split `httpx.Timeout`/`Limits`), `build_llama_server_command`, `validate_llama_server_url()` |
| `core/parent_child_expander.py` | 292 | Query-aware `expand_to_parent_articles` |
| `core/adaptive_fast_path.py` | 163 | `evaluate_fast_path`, `apply_fast_path_scores` |
| `core/auth.py` | 102 | `require_admin`, SHA-256 constant-time token compare |
| `core/upload_safety.py` | 235 | ZIP-bomb guard (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, real decompressed bytes) |
| `core/rate_limit.py` | — | SQLite sliding-window rate limiting (`503` khi locked) |
| `core/shared_store.py` | — | SQLite shared state (WAL) cho cấu hình multi-worker |
| `scripts/benchmark_v7.py` | — | Benchmark 68 câu (`offline-bm25s` & `full`) |
| `scripts/start_v7_zero_torch.ps1` | — | Launcher Windows `llama-server.exe` + FastAPI |
| `scripts/verify_v7_deploy.ps1` | — | Checklist tự động: kiểm sạch PyTorch, rebuild `.bm25s`, benchmark & live check |

---

## Core Modules (`core/`)

### Configuration & DI

| Module | LOC | Mô tả |
|--------|-----|-------|
| `config_values.py` | 304 | RAGConfig singleton - nguồn sự thật duy nhất cho toàn bộ config; model profiles (arcee-vylinh, vi-qwen2, qwen3) |
| `config_helpers.py` | 65 | DRY safe_* functions (safe_int, safe_float, safe_bool, safe_str, load_text_file) |
| `rag_context.py` | 427 | RAGContext DI container |

### Search & Retrieval

| Module | LOC | Mô tả |
|--------|-----|-------|
| `search.py` | 617 | Hybrid search, multi-hop, reranking |
| `async_search.py` | 154 | Parallel FAISS+BM25 search (v2.3) |
| `rrf_fusion.py` | 221 | RRF Fusion multi-query (v2.3) |
| `crag_evaluation.py` | 291 | CRAG-lite evaluation (v2.3) |
| `legal_graph.py` | 473 | Graph RAG cho legal docs (v2.3) |
| `rag_eval.py` | ~250 | Golden RAG accuracy scoring/reporting helpers |
| `subsection_rules.py` | ~130 | Config-driven query→subsection keep/skip rules |
| `cache.py` | 374 | Multi-tier caching (Exact, Semantic, Embedding, Rerank) |

### RAG v2.5 Modules

| Module | LOC | Mô tả |
|--------|-----|-------|
| `prompt_manager.py` | 233 | Hot-reloadable prompt templates |
| `conversation_memory.py` | 351 | Multi-turn chat, sliding window |
| `semantic_router.py` | — | REMOVED (dead layer, deleted) |
| `intent_classifier.py` | 274 | Intent classification logic |
| `response_validator.py` | 56 | Facade — re-exports from `core/validation/*` (Phase 04 split) |
| `validation/citation_check.py` | ~110 | Citation pattern + reference validation |
| `validation/hallucination_check.py` | ~150 | Hallucination detection |
| `validation/response_validator_core.py` | ~140 | Core ResponseValidator class + singleton |
| `validation/retry_orchestrator.py` | ~240 | `validate_and_retry_response` + validator feedback retry/fallback orchestrator |

### Text Processing

| Module | LOC | Mô tả |
|--------|-----|-------|
| `text_processing.py` | 75 | Facade — re-exports from `core/text_pkg/*` (Phase 04 split) |
| `text_pkg/basics.py` | 76 | normalize_text, tokenize_vi, regex patterns |
| `text_pkg/internals.py` | ~660 | Private streaming helpers (exempt) |
| `text_pkg/streaming_orchestrator.py` | ~70 | normalize_streaming_answer_text |
| `text_pkg/clean_response.py` | ~135 | clean_response_text |
| `chunking.py` | 323 | Legal document chunking |
| `query.py` | 337 | Query expansion, role detection, selective retry variants |
| `context.py` | 42 | Facade — re-exports from `core/context_pkg/*` (Phase 04 split) |
| `context_pkg/intent_filter.py` | ~120 | filter_context_by_query_intent |
| `context_pkg/dedup.py` | ~150 | deduplicate_by_article_topic (mock-friendly indirection) |
| `context_pkg/citation_validator.py` | ~80 | Citation validation helpers |
| `context_pkg/compression.py` | ~110 | Passage compression |
| `context_pkg/formatter.py` | ~120 | format_context_with_token_limit |
| `qa.py` | 40 | Canonical Q&A matching |

### Application Bootstrap

| Module | LOC | Mô tả |
|--------|-----|-------|
| `app_factory.py` | 85 | FastAPI app creation, static files, router mounting |
| `model_initializer.py` | 354 | LLM, Embedding, Reranker loading with caching |
| `pipeline_executor.py` | 507 | Hybrid search, rerank, context formatting wrappers |

### Infrastructure

| Module | LOC | Mô tả |
|--------|-----|-------|
| `responses.py` | 230 | Standard API responses, pagination |
| `health.py` | 328 | Health checks, Prometheus metrics |
| `rag_logger.py` | 315 | Advanced logging system with hot-reload |
| `rag_debugger.py` | 39 | Facade — re-exports from `core/debug/*` (Phase 04 split, eager singleton preserved) |
| `debug/dataclasses_models.py` | ~80 | Trace + DebugSession dataclasses |
| `debug/safe_eval.py` | ~70 | Sandboxed expression evaluator |
| `debug/session_manager.py` | ~408 | RAGDebugger class (exempt) |
| `kb_manager.py` | 62 | Facade — composes mixins from `core/kb_pkg/*` (Phase 04 split) |
| `kb_pkg/models.py` | ~80 | KB pydantic models (incl. descriptor fields for KB auto-routing) |
| `kb_pkg/manager_core.py` | ~120 | KBManagerBase |
| `kb_pkg/crud.py` | ~150 | KBCrudMixin |
| `kb_pkg/descriptor_crud.py` | ~115 | KBDescriptorCrudMixin (KB auto-routing descriptor CRUD) |
| `kb_pkg/legacy_migration.py` | ~140 | KBLegacyMigrationMixin |
| `kb_pkg/statistics.py` | ~110 | KBStatisticsMixin |
| `kb_descriptor.py` | ~95 | DescriptorBuilder utility (descriptor text + validation + model hash) |
| `model_performance_tracker.py` | 472 | Model performance metrics tracking |
| `async_utils.py` | (deprecated) | Replaced by `async_search.py` |
| `model_loader.py` | 39 | Model path normalization |
| `kb_utils.py` | 193 | KB metadata, quality metrics |

---

## Routes (`routes/`)

| Module | Endpoints | LOC | Mô tả |
|--------|-----------|-----|-------|
| `ask.py` | `/ask`, `/ask/stream` | 588 | Endpoint definitions only (Phase 04 split) |
| `ask_pipeline.py` | - | ~230 | Retrieval/context orchestration facade for `/ask` |
| `ask_prompt_builder.py` | - | ~120 | Prompt/template/session prompt-building helpers |
| `retrieval_retry.py` | - | ~165 | Confidence retry, selective expansion retrieval helpers, public metadata sanitizers |
| `ask_session_endpoints.py` | `/ask/session/*`, `/ask/clear-history`, `/ask/classify`, `/ask/intents*` | 138 | Session + intent endpoints (Phase 04 split) |
| `ask_streaming_handler.py` | - | 392 | SSE streaming response generator (exempt) |
| `api_v1.py` | `/api/v1/*` | 530 | Versioned API, health, metrics |
| `analytics.py` | `/api/analytics/*` | 315 | Usage analytics |
| `knowledge_base.py` | `/kbs/*` | 493 | KB management |
| `models.py` | `/models/*` | 330 | Model management |
| `debug.py` | `/debug/*` | 468 | Debug sessions, tracing |
| `system.py` | `/system/*` | 110 | System info |
| `system_config.py` | `/config/*` | 238 | Config management |
| `embedding_migration_routes.py` | `/embedding/*`, `/migration/*` | 353 | Embedding consistency & migration |
| `logging_metrics_routes.py` | `/logging/*` | 100 | Logging config & metrics |
| `prompts.py` | `/prompts/*` | 93 | Prompt template management (v2.5) |
| `state.py` | - | 424 | AppState singleton (không phải router) |

---

## Adapters (`adapters/`) - v2.5

| Module | LOC | Mô tả |
|--------|-----|-------|
| `langchain_adapter.py` | 300 | HVHQRetriever, HVHQRetrieverSimple |
| `__init__.py` | 95 | Adapter exports |

---

## Pipelines (`pipelines/`) - REMOVED

The old `semantic_router` + `pipelines/` layer was dead in production and has
been removed. Live `/ask` retrieval runs through `routes/ask_pipeline.py`; intent
classification now tunes prompt/search config through `core/query.py` and
`core/intent_classifier.py`.

---

## Tests (`tests/`)

| Test File | Tests | Mô tả |
|-----------|-------|-------|
| `test_config_values.py` | 15 | RAGConfig singleton |
| `test_rag_context.py` | 29 | DI container |
| `test_ask_validation.py` | 24 | Input validation |
| `test_search.py` | 22 | Search algorithms |
| `test_compliance.py` | 18 | Response cleaning |
| `test_retrieval.py` | 20 | Retrieval & filtering |
| `test_role_rank.py` | 15 | Role/rank boosting |
| `test_rrf_fusion.py` | 18 | RRF fusion (v2.3) |
| `test_crag_evaluation.py` | 16 | CRAG-lite (v2.3) |
| `test_legal_graph.py` | 14 | Graph RAG (v2.3) |
| `test_prompt_manager.py` | 12 | Prompt templates (v2.5) |
| `test_conversation_memory.py` | 18 | Conversation memory (v2.5) |
| `test_langchain_adapter.py` | 15 | LangChain adapter (v2.5) |
| `test_intent_classifier.py` | 20+ | Intent classifier (v2.5) |
| `test_response_validator.py` | 20+ | Response validator (v2.5) |
| `test_cache.py` | - | Cache layer |
| `test_score_gap_filter.py` | - | Score gap filter |
| `test_context_dedup.py` | - | Context deduplication |
| `test_streaming_final_render.py` | - | Streaming render stability (Apr 2026) |
| `test_quality_fixes_r2.py` | - | Answer quality fixes r2 |
| `test_quality_fixes_r3.py` | - | Answer quality fixes r3 |
| `test_debug_quality_fixes.py` | - | Debug quality fixes |
| `test_rag_accuracy_phase3.py` | - | RAG accuracy (Apr 2026) |
| `test_rag_accuracy_golden_schema.py` | - | Golden eval catalog/schema |
| `test_rag_accuracy_eval_runner.py` | - | Offline eval runner and metrics |
| `test_contextual_indexing.py` | - | Contextual indexing metadata |
| `test_retrieval_confidence_retry.py` | - | Retrieval retry behavior |
| `test_selective_query_expansion.py` | - | Selective query expansion |
| `test_crag_lite_validator_feedback.py` | - | Validator feedback retry/fallback |
| `test_lightrag_pilot_gate.py` | - | LightRAG experiment gate |
| `test_code_review_fixes_phase1.py` | - | Code review fixes phase 1 |
| `test_code_review_fixes_phase2.py` | - | Code review fixes phase 2 |
| `test_code_review_fixes_phase3.py` | - | Code review fixes phase 3 |
| `test_optimization_phase*.py` | - | Optimization phases 1-5 |
| **Total** | **~500+** | **31 test files** |

---

## Frontend (`static/`)

| File | LOC | Mô tả |
|------|-----|-------|
| `index.html` | 5500 | Main UI (chat, settings, KB selector) |
| `analytics.html` | 2800 | Analytics dashboard |
| `enhanced_debug_dashboard.html` | 2000 | Debug session viewer |

### Offline Libraries (`static/libs/`)

| Library | Version | Mô tả |
|---------|---------|-------|
| `chart.min.js` | 4.x | Charts cho analytics |
| `marked.min.js` | 9.x | Markdown parsing |
| `purify.min.js` | `3.5.1` | XSS protection (`DOMPurify`) |

---

## Key Singletons

| Singleton | Module | Mô tả |
|-----------|--------|-------|
| `RAGConfig` | `core/config_values.py` | Tất cả config từ `.env` (8 GB RAM defaults) |
| `RAGContext` | `core/rag_context.py` | DI container cho dependencies |
| `AppState` | `routes/state.py` | Bridge giữa main và routes (`current_reranker_path`, recursive `get_kb_version`) |
| `RAGCache` | `core/cache.py` | Multi-tier caching (cô lập `cache_scope`, dim-mismatch guard, hỗ trợ `/ask/stream`) |
| `ModelTracker` | `model_performance_tracker.py` | Model performance |
| `PromptManager` | `core/prompt_manager.py` | Prompt templates (9 YAML) |
| `ConversationManager` | `core/conversation_memory.py` | Session memory |
| `IntentClassifier` | `core/intent_classifier.py` | Intent classification |
| `ResponseValidator` | `core/response_validator.py` | Response quality validation |

---

## Configuration Keys

Toàn bộ khóa cấu hình và mặc định V7.1 được duy trì tập trung tại [config-parameters-reference.md](./config-parameters-reference.md) (nguồn thực thi: [`core/config_values.py`](../core/config_values.py)).

---

## API Endpoints Summary

### By Category

| Category | Count | Prefix |
|----------|-------|--------|
| Ask/Query | 8 | `/ask` |
| Prompts | 3 | `/prompts` |
| API v1 | 15 | `/api/v1/` |
| Analytics | 6 | `/api/analytics/` |
| Knowledge Base | 8 | `/kbs/` |
| Models | 5 | `/models/` |
| Debug | 10 | `/debug/` |
| System | 6 | `/system/` |
| Config | 8 | `/config/` |
| Embedding/Migration | 10 | `/embedding/`, `/migration/` |
| Logging | 4 | `/logging/` |
| Static | 5 | `/` |
| **Total** | **88** | |

---

## Recent Changes

### May 2026 - RAG Accuracy Evaluation & Contextual Retrieval

- **Golden eval runner**: `tests/_golden/rag_accuracy/*`, `core/rag_eval.py`, and `scripts/run_rag_accuracy_eval.py` measure retrieval/answer quality with article/citation/not-found metrics.
- **Contextual retrieval flags**: contextual index text can be built behind `CONTEXTUAL_INDEXING_ENABLED`; default reranker remains raw-first unless `CONTEXTUAL_RERANKING_ENABLED=1`.
- **Safe retry path**: low-confidence retrieval retry and selective query expansion are default-off and expose only bounded public metadata.
- **Validator feedback loop**: high hallucination, low groundedness, missing citations, and out-of-context articles trigger retry/fallback. Streaming buffers chunks until validation completes.
- **LightRAG pilot gate**: `experiments/lightrag_pilot/` decides whether a separate graph pilot is justified; no production dependency is added.
- **Rollback**: disable `CONTEXTUAL_INDEXING_ENABLED`, `CONTEXTUAL_RERANKING_ENABLED`, `RETRIEVAL_RETRY_ENABLED`, and `SELECTIVE_QUERY_EXPANSION_ENABLED`.

### Apr-May 2026 - Answer Quality & Render Hardening

- **Token budget unified**: 3 chars/token end-to-end (`core/context.py`, `core/pipeline_executor.py`)
- **Streaming final render stability**: backend tracks raw/cleaned/final separately; frontend rejects worse final replacements; out-of-range citation clamping; question-echo heading strip
- **Qwen3 answer quality**: removed placeholder citations `[n]`/`[n1]`; backend normalization for malformed citations; tightened retrieval for CNTT/ngoại ngữ/thi lại/dự thi queries
- **Answer render polish**: institution group `=== HEADER ===` separation; condition-line list rendering; DOM-safe term highlighting; citation card preservation; `thi lại`/`trưởng khoa` query expansion
- **New observability flags**: `raw_to_clean_changed`, `clean_to_final_changed`, `time_to_first_token` (ttft_bucket: fast/normal/slow/critical)
- **Model profiles** in `config_values.py`: arcee-vylinh, vi-qwen2, qwen3 (per-model temperature, max_tokens, repeat_penalty, strip_thinking, context_budget)
- **Frontend pipeline order fixed**: Markdown parse → citation decoration (was reversed)
- **Test suite expanded**: 31 test files, ~500+ passing

### v2.5.1 - Model Integration (Feb 2025)
- **Gemma-4-E2B GGUF** (2.9GB) added to `models/model/`
- `scripts/benchmark_models.py` updated with Gemma 4 benchmark entry
- `llama-cpp-python` upgraded 0.3.16 → 0.3.20 for improved GGUF support
- Model swapping via `.env GGUF_PATH` - no code changes needed

### Refactoring (Feb 12, 2025)
- **Split `index_and_run.py`** (1612 -> 491 LOC) into 3 core modules:
  - `core/model_initializer.py` (291 LOC) - Model loading with caching
  - `core/pipeline_executor.py` (416 LOC) - Search/rerank/context wrappers
  - `core/app_factory.py` (85 LOC) - FastAPI app creation, router mounting
- **Split `routes/ask.py`** (1247 -> 625 LOC):
  - `routes/ask_streaming_handler.py` (322 LOC) - SSE streaming generator
- **Archived 9 dead root files** to `_archive/`: analytics.py, batch_processor.py, conversation_memory.py, deduplication.py, enhanced_features.py, metadata_enhancer.py, server_integration.py, streaming_handler.py, streaming_llama.py
- **Deleted junk files**: nul, " - Copy.env", tools/, prompts/templates.yaml.backup
- Root directory: 15 -> 6 .py files

### RAG v2.5 Features (Feb 2025)
- **Prompt Templates** (`core/prompt_manager.py`) - Hot-reloadable YAML templates
- **Conversation Memory** (`core/conversation_memory.py`) - Multi-turn chat, sliding window
- **LangChain Adapter** (`adapters/langchain_adapter.py`) - External RAG integration
- **Per-Intent Retrieval Tuning** (`core/query.py::get_intent_aware_config`) - applied inside `_do_retrieval` (the old `semantic_router` + `pipelines/` layer was removed)

### v2.3.0 Config Tuning (Dec 2024)

### Phase 1: Config Tuning
- `HYBRID_ALPHA`: 0.9 -> 0.85
- `BM25_BOOST`: 0.7 -> 0.5
- `HYBRID_POOL`: 60 -> 50
- `CACHE_SEMANTIC_THRESHOLD`: 0.92 -> 0.88
- `MAX_CONTEXT_TOKENS`: 12000 -> 6144

### Phase 2: Enhanced Caching
- `CACHE_EMBEDDING_SIZE`: 20000
- `CACHE_RERANK_SIZE`: 50000
- `CACHE_RETRIEVAL_TTL`: 1800

### Phase 3: Reranker Optimization
- `RERANKER_USE_FP16`: true
- `RERANKER_BATCH_SIZE`: 16
- `RERANKER_MAX_CANDIDATES`: 6 -> 4 -> 10

### Phase 4: LLM Optimization
- `LLM_N_BATCH`: 4096
- `LLM_USE_MMAP`: true
- `CTX_LEN`: 16384 -> 8192

### Phase 5: Parallel Search
- `USE_PARALLEL_SEARCH`: true
- `PARALLEL_SEARCH_WORKERS`: 4

---

## Xem Thêm

- [system-architecture.md](./system-architecture.md) - Kiến trúc chi tiết
- [code-standards.md](./code-standards.md) - Coding conventions
- [project-overview-pdr.md](./project-overview-pdr.md) - Product Development Requirements
