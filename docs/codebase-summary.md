# Tổng Quan Codebase - RAG Vietnamese CPU

**Phiên bản:** 2.3.0 | **Cập nhật:** 2025-01-13

---

## Thống Kê Tổng Quan

| Metric | Giá trị |
|--------|---------|
| Tổng LOC | ~27,600 |
| Modules Python | 40+ |
| Unit Tests | 201 |
| API Endpoints | 57 |

---

## Cấu Trúc Thư Mục

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point (1688 LOC)
├── app_config.py         # Runtime config manager
├── kb_manager.py         # Knowledge base manager
├── analytics.py          # Analytics tracking
├── conversation_memory.py # Session memory
├── core/                 # Core engine (22 modules, ~5400 LOC)
├── routes/               # API routes (9 modules, ~4200 LOC)
├── static/               # Frontend (~10,300 LOC)
├── tests/                # Unit tests (11 files, 201 tests)
└── docs/                 # Documentation
```

---

## Core Modules (`core/`)

### Configuration & DI

| Module | LOC | Mô tả |
|--------|-----|-------|
| `config_values.py` | 175 | RAGConfig singleton - tất cả config từ env |
| `rag_context.py` | 350 | RAGContext DI container |
| `config.py` | 80 | Helper functions cho config |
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
| **Total** | **201** | |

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

---

## Configuration Keys (v2.3.0)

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
| Ask/Query | 2 | `/ask` |
| API v1 | 15 | `/api/v1/` |
| Analytics | 6 | `/api/analytics/` |
| Knowledge Base | 8 | `/kbs/` |
| Models | 5 | `/models/` |
| Debug | 10 | `/debug/` |
| System | 6 | `/system/` |
| Static | 5 | `/` |
| **Total** | **57** | |

---

## Recent Changes (v2.3.0)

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
- [API_REFERENCE.md](./API_REFERENCE.md) - API documentation
