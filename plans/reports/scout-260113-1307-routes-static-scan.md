# Routes and Static Files Scan Report

**Date:** 2026-01-13
**Scout:** Codebase Scout
**Scope:** routes/*.py, static/*.html

---

## Executive Summary

Scanned 7 route modules and 3 static HTML files. The RAG system uses FastAPI with singleton state pattern for dependency injection. Frontend provides chat UI, analytics dashboard, and debug session viewer.

---

## Routes Module Summary

### 1. routes/ask.py (1019 lines)

**Purpose:** Main RAG query endpoints for Q&A with streaming support.

**Endpoints:**
- POST /ask - Non-streaming RAG query with caching
- POST /ask/stream - SSE streaming RAG query

**Request Model (AskReq):** question, kb, top_k, use_hybrid, use_reranker, multi_hop, llm_model, emb_model, force_vietnamese, include_debug

**Streaming Protocol:** metadata -> content chunks -> complete message (SSE format with JSON payloads)

---

### 2. routes/api_v1.py (527 lines)

**Purpose:** Versioned API under /api/v1/ prefix with health checks, metrics, and KB management.

**Endpoints:**
- GET /api/v1/health - Full health check
- GET /api/v1/health/live - Kubernetes liveness probe
- GET /api/v1/health/ready - Kubernetes readiness probe
- GET /api/v1/status - System status
- GET /api/v1/metrics - Prometheus metrics
- GET /api/v1/metrics/json - JSON metrics
- GET /api/v1/knowledge-bases - List KBs with pagination
- GET /api/v1/knowledge-bases/{kb_name} - KB details
- GET /api/v1/knowledge-bases/{kb_name}/documents - KB documents
- GET /api/v1/dashboard/summary - Dashboard stats
- GET /api/v1/cache/stats - Cache stats
- POST /api/v1/cache/clear - Clear cache (rate-limited 60s)
- GET /api/v1/info - API info

---

### 3. routes/knowledge_base.py (475 lines)

**Purpose:** KB CRUD, document management, and migration.

**Endpoints:**
- GET /kbs - List KBs
- GET /kbs/{kb_name} - Get KB info
- POST /kbs - Create KB
- DELETE /kbs/{kb_name} - Delete KB
- POST /build-index - Build/rebuild index
- GET /kbs/statistics - All KB stats
- GET /kbs/{kb_name}/documents - List documents
- DELETE /kbs/{kb_name}/documents - Delete documents
- POST /kbs/{kb_name}/upload - Upload document
- GET /kbs/{kb_name}/documents/analyze - Analyze content
- GET /kbs/{kb_name}/consistency - Check consistency
- POST /kbs/{kb_name}/migrate - Migrate KB
- POST /kbs/migrate-all - Migrate all KBs

---

### 4. routes/models.py (320 lines)

**Purpose:** LLM and embedding model management with performance tracking.

**Endpoints:**
- GET /models - List models
- POST /models/change - Hot-swap model
- GET /config/models - Get config
- POST /config/models - Update config
- GET /performance/models - All performance stats
- GET /performance/models/{model_id} - Single model stats
- POST /performance/compare - Compare models
- GET /performance/trends/{model_id} - Performance trends
- GET /performance/benchmark - Run benchmark

---

### 5. routes/analytics.py (316 lines)

**Purpose:** Usage analytics with in-memory storage (max 10,000 entries).

**Prefix:** /api/analytics

**Endpoints:** overview, timeseries, response-time, kb-stats, popular-words, recent, clear, export

---

### 6. routes/debug.py (456 lines)

**Purpose:** Debug session tracing and breakpoint management.

**Prefix:** /debug

**Endpoints:** files, sessions, sessions/{id}, sessions/{id}/export, traces/search, breakpoints, breakpoints/{name}, config, performance, errors, health

---

### 7. routes/state.py (384 lines)

**Purpose:** Singleton AppState for dependency injection across routes.

**Pattern:** Singleton with lazy initialization via get_app_state()

**Components:** llm_loader, emb_loader, index_loader, reranker_loader, kb_manager, rag_logger, rag_debugger, model_tracker, hybrid_search, rerank_passages, multi_hop_context, format_context

---

## Static Files Summary

### 1. static/index.html (4319 lines)

**Purpose:** Main chat UI for HVHQ RAG Assistant

**Features:** Dark/Light theme, KB selector, model selectors with hot-swap, chat history (localStorage), streaming SSE, markdown rendering, citation highlighting, example prompts, modal dialogs

---

### 2. static/analytics.html (789 lines)

**Purpose:** Analytics dashboard with Chart.js visualizations

**Features:** Stats cards, time series chart, response time distribution, KB usage doughnut, popular words, recent queries table, CSV export, auto-refresh (30s)

---

### 3. static/enhanced_debug_dashboard.html (3800+ lines)

**Purpose:** Debug session viewer with trace inspection

**Features:** 4 tabs (Overview, Sessions, Performance, Errors), session list with status badges, trace timeline, variable inspection, step timing, error trends, file drag-drop, JSON export

---

## API Endpoint Summary

| Category | Count |
|----------|-------|
| Ask/Query | 2 |
| API v1 | 13 |
| KB Management | 13 |
| Models | 9 |
| Analytics | 8 |
| Debug | 12 |
| **Total** | **57** |

---

## Recommendations

1. Create OpenAPI/Swagger docs from FastAPI auto-generation
2. Document singleton pattern and initialization order
3. Document SSE message types and client handling
4. Document KB version hashing for cache invalidation
5. Document breakpoint naming conventions

---

## Unresolved Questions

None - all files successfully scanned and analyzed.
