# Tổng Quan Codebase - RAG Vietnamese CPU

**Phiên bản:** 2.5.x | **Cập nhật:** 2026-05-18

---

## Thống Kê Tổng Quan

| Metric | Giá trị |
|--------|---------|
| Tổng LOC | ~20,000+ |
| Modules Python | 47+ |
| Unit Tests | ~500+ (31 test files) |
| API Endpoints | 88 |

---

## Cấu Trúc Thư Mục

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point (~491 LOC) - CLI, startup orchestration
├── core/                 # Core engine (33 modules)
├── routes/               # API routes (14 modules, 88 endpoints)
├── adapters/             # LangChain integration (2 modules, ~395 LOC)
├── pipelines/            # RAG pipelines (7 modules, ~325 LOC)
├── prompts/              # Prompt templates YAML (9 templates)
├── config/               # Intent configuration YAML
├── static/               # Frontend (~10,300 LOC)
├── tests/                # Unit tests (31 files, ~500+ tests)
├── _archive/             # Archived dead code (9 files)
└── docs/                 # Documentation
```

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
| `cache.py` | 374 | Multi-tier caching (Exact, Semantic, Embedding, Rerank) |

### RAG v2.5 Modules

| Module | LOC | Mô tả |
|--------|-----|-------|
| `prompt_manager.py` | 233 | Hot-reloadable prompt templates |
| `conversation_memory.py` | 351 | Multi-turn chat, sliding window |
| `semantic_router.py` | 239 | DEPRECATED, pending removal (Phase 4) — dead in production |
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

## Pipelines (`pipelines/`) - v2.5

| Module | LOC | Mô tả |
|--------|-----|-------|
| `__init__.py` | ~30 | Package init, pipeline exports |
| `base_pipeline.py` | 129 | BasePipeline abstract class |
| `general_pipeline.py` | ~30 | General QA (alpha=0.75, top_k=5) |
| `legal_pipeline.py` | ~35 | Legal docs (alpha=0.70, top_k=8) |
| `technical_pipeline.py` | ~30 | Technical (alpha=0.80, top_k=6) |
| `comparison_pipeline.py` | ~30 | Comparison (alpha=0.75, top_k=10) |
| `definition_pipeline.py` | ~20 | Definition (alpha=0.85, top_k=4) |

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
| `test_semantic_router.py` | 20 | Semantic router (v2.5) |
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
| `purify.min.js` | 3.x | XSS protection |

---

## Key Singletons

| Singleton | Module | Mô tả |
|-----------|--------|-------|
| `RAGConfig` | `core/config_values.py` | Tất cả config từ .env |
| `RAGContext` | `core/rag_context.py` | DI container cho dependencies |
| `AppState` | `routes/state.py` | Bridge giữa main và routes |
| `RAGCache` | `core/cache.py` | Multi-tier caching |
| `ModelTracker` | `model_performance_tracker.py` | Model performance |
| `PromptManager` | `core/prompt_manager.py` | Prompt templates (v2.5) |
| `ConversationManager` | `core/conversation_memory.py` | Session memory (v2.5) |
| `SemanticRouter` | `core/semantic_router.py` | DEPRECATED, pending removal (Phase 4) |
| `IntentClassifier` | `core/intent_classifier.py` | Intent classification (v2.5) |
| `ResponseValidator` | `core/response_validator.py` | Response quality validation (v2.5) |

---

## Configuration Keys (v2.5.0)

### Server

| Key | Default | Mô tả |
|-----|---------|-------|
| `PORT` | 8000 | Server port (thường override qua .env thành 8686) |
| `HOST` | 0.0.0.0 | Server host |

### LLM

| Key | Default | Mô tả |
|-----|---------|-------|
| `CTX_LEN` | 16384 | Context window |
| `MAX_TOKENS` | 1500 | Max output tokens |
| `N_THREADS` | CPU count | CPU threads |
| `LLM_N_BATCH` | 4096 | Batch size |

### Hybrid Search

| Key | Default | Mô tả |
|-----|---------|-------|
| `HYBRID_ALPHA` | 0.75 | Semantic vs keyword (0-1) |
| `BM25_BOOST` | 0.5 | Keyword boost |
| `HYBRID_POOL` | 50 | Candidate pool size |

### Advanced RAG

| Key | Default | Mô tả |
|-----|---------|-------|
| `USE_RAG_FUSION` | false | Enable RRF fusion |
| `USE_CRAG_EVALUATION` | false | Enable CRAG-lite |
| `USE_GRAPH_RAG` | false | Enable Graph RAG |
| `RRF_K` | 60 | RRF constant |
| `CONTEXTUAL_INDEXING_ENABLED` | false | Add document/article metadata to index text |
| `CONTEXTUAL_RERANKING_ENABLED` | false | Let reranker score contextual index text |
| `RETRIEVAL_RETRY_ENABLED` | false | Retry retrieval once on low confidence |
| `SELECTIVE_QUERY_EXPANSION_ENABLED` | false | Use bounded rule variants only in retry retrieval |

### Caching

| Key | Default | Mô tả |
|-----|---------|-------|
| `CACHE_ENABLED` | true | Enable caching |
| `CACHE_SEMANTIC_THRESHOLD` | 0.88 | Similarity threshold |
| `CACHE_TTL_SECONDS` | 86400 | TTL 24h |
| `CACHE_EMBEDDING_SIZE` | 20000 | Embedding cache size |
| `CACHE_RERANK_SIZE` | 50000 | Rerank cache size |

### Reranker

| Key | Default | Mô tả |
|-----|---------|-------|
| `RERANKER_BATCH_SIZE` | 16 | Batch size |
| `RERANKER_MAX_CANDIDATES` | 10 | Max candidates |
| `RERANKER_MIN_SCORE` | 0.15 | Min score threshold |
| `RERANKER_USE_FP16` | true | FP16 precision |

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
- **Semantic Router** (`core/semantic_router.py`) - DEPRECATED, pending removal (Phase 4); dead in production
- **5 Pipelines** (`pipelines/`) - DEPRECATED, pending removal (Phase 4); dead in production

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
