# Scout Report: Routes, Adapters, Utils, Pipelines Analysis

**Date:** 2026-01-14 13:42
**Scout ID:** af464a4
**Project:** Vietnamese RAG System (HVHQ)

---

## Routes Analysis (10 files)

### Core API Routers

| File | Prefix | Key Endpoints | Purpose |
|------|--------|---------------|---------|
| ask.py | /ask | POST /ask, /ask/stream, /ask/clear-history, /ask/classify, GET /ask/session/{id}, /ask/intents | Main RAG Q&A - sync/streaming, conversation memory, intent classification |
| api_v1.py | /api/v1 | GET /health, /health/live, /health/ready, /metrics, /knowledge-bases, /dashboard/summary, /cache/stats | Versioned API - health, Prometheus metrics, KB listing, cache |
| knowledge_base.py | /kbs | GET/POST/DELETE /kbs, POST /build-index, /kbs/{kb}/upload, /kbs/{kb}/migrate | KB CRUD, document upload, index building, migration |
| analytics.py | /api/analytics | GET /overview, /timeseries, /response-time, /kb-stats, /popular-words, /recent | Usage analytics - query stats, response times |
| debug.py | /debug | GET /sessions, /sessions/{id}, /traces/search, /breakpoints, /performance, /errors | Debug tracing - sessions, breakpoints, performance |
| models.py | /models | GET /models, POST /models/change, GET /performance/models, /performance/benchmark | Model management - LLM/embedding switching |
| prompts.py | /prompts | GET /, /{template_name}, POST /reload | Prompt template management with hot-reload |
| system.py | /config, /system | Config CRUD, backup/restore, embedding consistency, migration status, logging | System configuration and administration |

### State Management (state.py)
- Singleton AppState class for dependency injection
- Manages: LLM/embedding loaders, KB manager, loggers, debuggers, search functions, conversation memory

---

## Adapters Analysis (1 file)

### langchain_adapter.py - LangChain Integration

| Component | Description |
|-----------|-------------|
| HVHQRetriever | LangChain BaseRetriever compatible - wraps HVHQ hybrid search |
| HVHQRetrieverSimple | Standalone retriever without LangChain dependency |
| HVHQDocument | Dataclass for non-LangChain document representation |
| get_retriever() | Factory - returns LangChain or simple retriever based on availability |

**Features:** Graceful degradation, async support, kb_name validation (security)

---

## Utils Analysis (4 files)

### 1. error_messages.py - Vietnamese Localized Messages
- ERROR_MESSAGES_VI: 25+ error templates (model, KB, index, upload, query, generation)
- SUCCESS/WARNING/INFO_MESSAGES_VI: Success, warning, info templates
- Helpers: get_error_message(), format_kb_list(), format_file_size()

### 2. legal_utils.py - Legal Document Processing
- Regex: RE_ARTICLE, RE_ANNEX, RE_SECTION
- Role detection: ROLE_HINTS, EXACT_ROLE_RANK_PATTERNS
- Intent keywords: INTENT_KWS (dieu_kien, ngoai_ngu, quy_trinh, bang_cap)
- Functions: detect_intents(), detect_role_rank_from_chunk()

### 3. text_utils.py - Vietnamese Text Processing
- normalize_text(), tokenize_vi(), detect_role_from_query()
- expand_query() - intent-based query expansion
- decompose_query_simple(), extract_keywords()
- Caching: cached_expand_query(), cached_tokenize()

### 4. config_manager.py - Environment Configuration
- Safe parsers: safe_int/float/bool/str_from_env()
- Config classes: ModelConfig, ServerConfig, RetrievalConfig, GenerationConfig, SystemConfig
- Directory structure: ROOT, DATA_DIR, INDEX_DIR, MODELS_DIR
- validate_config() - configuration validation

---

## Pipelines Analysis (6 files)

### base_pipeline.py - Core RAG Execution
- execute_rag_pipeline(): hybrid search -> rerank -> format context -> render template -> LLM generate
- Returns: response, citations, metrics

### Specialized Pipelines

| Pipeline | Template | Alpha | Top_K | Use Case |
|----------|----------|-------|-------|----------|
| general_pipeline.py | qa_default | 0.75 | 5 | Default fallback |
| legal_pipeline.py | qa_legal | 0.70 | 8 | Legal docs - keyword-focused |
| technical_pipeline.py | qa_technical | 0.80 | 6 | Technical - semantic-focused |
| comparison_pipeline.py | qa_comparison | 0.75 | 10 | Comparison questions |
| definition_pipeline.py | qa_default | 0.85 | 4 | Definitions - concise |

---

## Key Findings

### API Structure
- RESTful design with clear resource-based routing
- Versioned API (/api/v1) for backward compatibility
- Kubernetes-ready health probes (liveness/readiness)
- Prometheus metrics endpoint for monitoring

### Integration Points
- LangChain Adapter enables external RAG integration
- AppState singleton for dependency injection
- Conversation Memory integrated (Phase 2)
- Intent Classification integrated (Phase 4)

### Reusable Utilities
- Vietnamese text processing with legal domain focus
- Centralized error messages in Vietnamese
- Environment-based configuration with validation

### Pipeline Architecture
- Strategy pattern - specialized pipelines per intent
- Configurable search parameters per pipeline type
- Shared base execution in execute_rag_pipeline()

---

## File Paths

Routes: d:/NCKH_2025/rag_vi_cpu_full/routes/
Adapters: d:/NCKH_2025/rag_vi_cpu_full/adapters/
Utils: d:/NCKH_2025/rag_vi_cpu_full/utils/
Pipelines: d:/NCKH_2025/rag_vi_cpu_full/pipelines/

---

## Unresolved Questions

None - analysis complete.
