# Tổng Quan Codebase - RAG Vietnamese CPU

**Phiên bản:** 2.5.0 | **Cập nhật:** 2025-02-07

---

## Thống Kê Tổng Quan

| Metric | Giá trị |
|--------|---------|
| Tổng LOC | ~31,000 |
| Modules Python | 50+ |
| Unit Tests | ~260 |
| API Endpoints | 66 |

---

## Cấu Trúc Thư Mục

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point (~1692 LOC)
├── app_config.py         # UI settings + model paths persistence
├── kb_manager.py         # Knowledge base manager
├── analytics.py          # Analytics tracking
├── conversation_memory.py # Session memory
├── core/                 # Core engine (28 modules, ~6500 LOC)
├── routes/               # API routes (11 modules, ~4500 LOC)
├── adapters/             # LangChain integration (2 modules, ~395 LOC)
├── pipelines/            # RAG pipelines (7 modules, ~325 LOC)
├── prompts/              # Prompt templates YAML
├── config/               # Intent configuration YAML
├── static/               # Frontend (~10,300 LOC)
├── tests/                # Unit tests (15 files, ~260 tests)
└── docs/                 # Documentation
```

---

## Core Modules (`core/`)

### Configuration & DI

| Module | LOC | Mô tả |
|--------|-----|-------|
| `config_values.py` | 166 | RAGConfig singleton - nguồn sự thật duy nhất cho toàn bộ config |
| `config_helpers.py` | 60 | DRY safe_* functions (safe_int, safe_float, safe_bool, ...) |
| `rag_context.py` | 350 | RAGContext DI container |
| `constants.py` | 50 | Constants (regex, keywords) |

### Search & Retrieval

| Module | LOC | Mô tả |
|--------|-----|-------|
| `search.py` | 600 | Hybrid search, multi-hop, reranking |
| `async_search.py` | 150 | Parallel FAISS+BM25 search (v2.3) |
| `rrf_fusion.py` | 200 | RRF Fusion multi-query (v2.3) |
| `crag_evaluation.py` | 180 | CRAG-lite evaluation (v2.3) |
| `legal_graph.py` | 250 | Graph RAG cho legal docs (v2.3) |
| `cache.py` | 300 | Multi-tier caching (Exact, Semantic, Embedding, Rerank) |

### RAG v2.5 Modules

| Module | LOC | Mô tả |
|--------|-----|-------|
| `prompt_manager.py` | 250 | Hot-reloadable prompt templates |
| `conversation_memory.py` | 300 | Multi-turn chat, sliding window |
| `semantic_router.py` | 200 | Intent-based query routing |
| `intent_classifier.py` | 150 | Intent classification logic |
| `response_validator.py` | ~100 | Response quality validation |

### Text Processing

| Module | LOC | Mô tả |
|--------|-----|-------|
| `text_processing.py` | 400 | Unicode normalize, tokenize, clean |
| `chunking.py` | 250 | Legal document chunking |
| `query.py` | 200 | Query expansion, role detection |
| `context.py` | 150 | Context filtering by intent |
| `qa.py` | 100 | Canonical Q&A matching |
| `detection.py` | 80 | Intent detection |

### Infrastructure

| Module | LOC | Mô tả |
|--------|-----|-------|
| `responses.py` | 200 | Standard API responses, pagination |
| `health.py` | 250 | Health checks, Prometheus metrics |
| `async_utils.py` | 180 | Async utilities, retry, batch |
| `model_loader.py` | 120 | Model path normalization |
| `kb_utils.py` | 150 | KB metadata, quality metrics |

---

## Routes (`routes/`)

| Module | Endpoints | LOC | Mô tả |
|--------|-----------|-----|-------|
| `ask.py` | `/ask`, `/ask/stream` | 860 | Main RAG Q&A |
| `api_v1.py` | `/api/v1/*` | 500 | Versioned API, health, metrics |
| `analytics.py` | `/api/analytics/*` | 300 | Usage analytics |
| `knowledge_base.py` | `/kbs/*` | 400 | KB management |
| `models.py` | `/models/*` | 200 | Model management |
| `debug.py` | `/debug/*` | 350 | Debug sessions, tracing |
| `system.py` | `/system/*` | 150 | System info |
| `state.py` | - | 120 | AppState singleton (không phải router) |
| `prompts.py` | `/prompts/*` | 150 | Prompt template management (v2.5) |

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
| **Total** | **~260** | |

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
| `SemanticRouter` | `core/semantic_router.py` | Intent routing (v2.5) |
| `IntentClassifier` | `core/intent_classifier.py` | Intent classification (v2.5) |

---

## Configuration Keys (v2.5.0)

### Server

| Key | Default | Mô tả |
|-----|---------|-------|
| `PORT` | 8000 | Server port |
| `HOST` | 0.0.0.0 | Server host |

### LLM

| Key | Default | Mô tả |
|-----|---------|-------|
| `CTX_LEN` | 8192 | Context window |
| `MAX_TOKENS` | 600 | Max output tokens |
| `N_THREADS` | CPU count | CPU threads |
| `LLM_N_BATCH` | 512 | Batch size |

### Hybrid Search

| Key | Default | Mô tả |
|-----|---------|-------|
| `HYBRID_ALPHA` | 0.75 | Semantic vs keyword (0-1) |
| `BM25_BOOST` | 1.0 | Keyword boost |
| `HYBRID_POOL` | 40 | Candidate pool size |

### Advanced RAG

| Key | Default | Mô tả |
|-----|---------|-------|
| `USE_RAG_FUSION` | false | Enable RRF fusion |
| `USE_CRAG_EVALUATION` | false | Enable CRAG-lite |
| `USE_GRAPH_RAG` | false | Enable Graph RAG |
| `RRF_K` | 60 | RRF constant |

### Caching

| Key | Default | Mô tả |
|-----|---------|-------|
| `CACHE_ENABLED` | true | Enable caching |
| `CACHE_SEMANTIC_THRESHOLD` | 0.88 | Similarity threshold |
| `CACHE_TTL_SECONDS` | 86400 | TTL 24h |
| `CACHE_EMBEDDING_SIZE` | 5000 | Embedding cache size |
| `CACHE_RERANK_SIZE` | 10000 | Rerank cache size |

### Reranker

| Key | Default | Mô tả |
|-----|---------|-------|
| `RERANKER_BATCH_SIZE` | 8 | Batch size |
| `RERANKER_MAX_CANDIDATES` | 4 | Max candidates |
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
| Static | 5 | `/` |
| **Total** | **66** | |

---

## Recent Changes (v2.5.0)

### RAG v2.5 Features (Jan 2025)
- **Prompt Templates** (`core/prompt_manager.py`) - Hot-reloadable YAML templates
- **Conversation Memory** (`core/conversation_memory.py`) - Multi-turn chat, sliding window
- **LangChain Adapter** (`adapters/langchain_adapter.py`) - External RAG integration
- **Semantic Router** (`core/semantic_router.py`) - Intent-based query routing
- **5 Pipelines** (`pipelines/`) - general, legal, technical, comparison, definition

### v2.3.0 Config Tuning (Dec 2024)

### Phase 1: Config Tuning
- `HYBRID_ALPHA`: 0.9 -> 0.75
- `BM25_BOOST`: 0.7 -> 1.0
- `HYBRID_POOL`: 60 -> 40
- `CACHE_SEMANTIC_THRESHOLD`: 0.92 -> 0.88
- `MAX_CONTEXT_TOKENS`: 12000 -> 6144

### Phase 2: Enhanced Caching
- `CACHE_EMBEDDING_SIZE`: 5000
- `CACHE_RERANK_SIZE`: 10000
- `CACHE_RETRIEVAL_TTL`: 1800

### Phase 3: Reranker Optimization
- `RERANKER_USE_FP16`: true
- `RERANKER_BATCH_SIZE`: 8
- `RERANKER_MAX_CANDIDATES`: 6 -> 4

### Phase 4: LLM Optimization
- `LLM_N_BATCH`: 512
- `LLM_USE_MMAP`: true
- `CTX_LEN`: 16384 -> 8192

### Phase 5: Parallel Search
- `USE_PARALLEL_SEARCH`: true
- `PARALLEL_SEARCH_WORKERS`: 2

---

## Xem Thêm

- [system-architecture.md](./system-architecture.md) - Kiến trúc chi tiết
- [code-standards.md](./code-standards.md) - Coding conventions
- [project-overview-pdr.md](./project-overview-pdr.md) - Product Development Requirements
