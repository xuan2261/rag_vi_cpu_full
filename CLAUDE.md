# CLAUDE.md

Guidance for coding agents working in this repository. For Windows LAN 8 GB RAM offline deployment and verification, see [`docs/DEPLOY_WINDOWS_8GB_V7.md`](docs/DEPLOY_WINDOWS_8GB_V7.md).

## Build & Run Commands

```bash
# Run server (default port 8000, override via PORT env var)
python index_and_run.py

# Build/rebuild index (.faiss + .bm25s, no pickle)
python index_and_run.py --build-index --kb default

# Offline V7.1 benchmark (68-case catalog_v7_extended.json)
python scripts/benchmark_v7.py --mode offline-bm25s --no-write

# Does the final LLM context contain the answer? (tune on --tag dev only)
python scripts/eval_context.py --tag dev

# Lightweight Zero-PyTorch install (recommended for 8 GB RAM CPU)
pip install -r requirements-zero-torch.txt

# Run tests
pytest tests/ -q
pytest tests/test_v7_deploy_tools.py tests/test_module_size_limits.py tests/test_module_all_lists.py tests/test_config_values.py -q
```

## Architecture Overview

### Entry Point
- `index_and_run.py` (~737 LOC) — CLI parsing, startup orchestration, `build_index_for_kb()`, `ALLOW_LEGACY_BM25_PICKLE` gate. Delegates to:
  - `core/app_factory.py` (199 LOC) — FastAPI app factory, CORS, security headers (`nosniff`, `DENY`, `no-referrer`), 13 registered routers, `/upload` basename-only handler.
  - `core/model_initializer.py` (656 LOC) — LLM (`llama-server` or `llama_cpp`), ONNX/ST embedding & reranker loading, `call_llm_locked()` for secondary LLM calls.
  - `core/pipeline_executor.py` — Hybrid search, rerank, context formatting wrappers.

### Key Singletons
- `routes/state.py` — `AppState` singleton (`current_llm_path`, `current_emb_path`, `current_reranker_path`, recursive `get_kb_version()`).
- `core/config_values.py` — `RAGConfig` singleton (single source of truth; 8 GB defaults: `CTX_LEN=4096`, `LLM_N_BATCH=512`, `LLM_USE_MLOCK=False`, `HYBRID_ALPHA=0.65`, `BM25_BOOST=1.0`, `RERANKER_MAX_CANDIDATES=10`, `MAX_CONTEXT_TOKENS=2048`, `CONTEXTUAL_INDEXING_ENABLED=True`).
- `core/app_config.py` — Runtime config persistence (`app_config.json`).
- `core/rag_context.py` — `RAGContext` DI container.

### Core Modules (`core/` — 94 `.py` files recursive)
Key V7.1 modules:
- `core/onnx_embedding.py` (279 LOC) — `OnnxInt8Embedding`, `has_onnx_model`, `resolve_onnx_model_file` (dynamic padding, `ORT_SEQUENTIAL`, `allow_spinning="0"`, `ORT_NUM_THREADS`, `ORT_DISABLE_MEM_ARENA`).
- `core/onnx_reranker.py` (109 LOC) — `OnnxInt8Reranker` (length-sorted micro-batching, `batch_size=4`).
- `core/bm25_index.py` (157 LOC) — `BM25SIndex` (`bm25s`, mmap, `allow_pickle=False`), `tokenize_vi_dual` (`đ→d`).
- `core/llama_server_client.py` (233 LOC) — `LlamaServerClient` (`cache_prompt: True`, split `httpx.Timeout`/`Limits`), `build_llama_server_command`, `validate_llama_server_url()`.
- `core/structural_search.py` — title scores, "Điều N"/khoản lookup, definition lookup.
- `core/doc_loader.py` — the only document reader (index and benchmarks); keeps OMML equations.
- `core/onnx_model_files.py` — picks the ONNX build, pooling, query/document prompts.
- `core/parent_child_expander.py` (292 LOC) — query-aware `expand_to_parent_articles`.
- `core/adaptive_fast_path.py` (163 LOC) — `evaluate_fast_path`, `apply_fast_path_scores`.
- `core/config_helpers.py` (93 LOC) — `safe_*` parsers and `resolve_model_profile_target()`.
- `core/auth.py` (102 LOC) — `require_admin`, SHA-256 constant-time token compare.
- `core/upload_safety.py` (235 LOC) — ZIP-bomb structural checks (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, real decompressed byte count, reject `compress_size==0`).

Existing core modules: `search.py`, `rrf_fusion.py`, `async_search.py`, `chunking.py` (DOCX tables/OMML/preamble, `DEFAULT_CHUNK_SIZE=900`, title-scoped role/rank), `query.py`, `context.py` (`core/context_pkg/*`), `intent_classifier.py`, `prompt_manager.py`, `conversation_memory.py`, `response_validator.py` (`core/validation/*`), `cache.py`, `embedding_rerank_cache.py`, `kb_manager.py` (`core/kb_pkg/*`), `kb_router_crag.py`, `rag_logger.py`, `rag_debugger.py` (`core/debug/*`), `health.py`, `responses.py`, `rate_limit.py`, `shared_store.py`, `rag_eval.py`, `subsection_rules.py`.

### Routes (`routes/` — 21 `.py` files, 13 routers in `core/app_factory.py`)
`ask.py`, `ask_session_endpoints.py`, `debug.py`, `models.py` (redacted `GET /models` incl. ONNX & `reranker_models`; SSRF-checked `POST /models/change`), `knowledge_base.py` (regex `kb_name`, unshadowed `/kbs/statistics`), `system.py`, `system_config.py`, `embedding_migration_routes.py`, `logging_metrics_routes.py`, `api_v1.py` (`/health/ready` returns 503 when unhealthy), `analytics.py`, `analytics_routing.py`, `prompts.py`. Support modules (not routers): `ask_pipeline.py`, `ask_prompt_builder.py`, `ask_streaming_handler.py` (`_StreamingSanitizer` + `RAGCache`), `retrieval_retry.py`, `state.py`.

### Live RAG Pipeline Flow
1. Single query encode shared across `RAGCache` → `resolve_kb` → canonical QA → `hybrid_search`.
2. `get_pipeline_config()` + `get_intent_aware_config()` (`routes/ask_pipeline.py::_do_retrieval`).
3. Parallel FAISS + `BM25S` mmap search (`core/async_search.py`) → weighted RRF / role boost (skipped on comparison/multi-hop).
4. Adaptive Fast-Path (`core/adaptive_fast_path.py`) skips ONNX INT8 reranker on high-confidence exact/vector hits.
5. Parent-Child Expansion (`core/parent_child_expander.py`) + context dedup/compression/formatting (`kept_items_out` 1-1 citations).
6. LLM generation via `llama-server` sidecar or `call_llm_locked()` (`llama_cpp`).
7. `response_validator` + `nh3` (`sanitize_answer`) / `_StreamingSanitizer` on SSE stream + `RAGCache` storage.

### Frontend & Offline Assets
- `static/index.html`, `static/analytics.html`, `static/enhanced_debug_dashboard.html`, `static/libs/` (Chart.js, Marked.js, DOMPurify `3.5.1`). Note: do not modify `static/*.html` for Bearer Auth unless explicitly requested (currently deferred).

## Testing & Conventions
- 287 `test_*.py` files under `tests/`, plus 68-case golden catalog `tests/_golden/rag_accuracy/catalog_v7_extended.json`.
- Running tests that import `index_and_run` may touch `app_config.json`; check `git status --short` and restore `app_config.json` before committing.
- Never alter historical `docs/journals/`, `docs/phases/`, or `docs/reports/` during routine docs updates.
