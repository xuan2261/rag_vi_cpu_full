# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Run Commands

```bash
# Run server (default port 8000, override via PORT env var)
python index_and_run.py

# Build/rebuild index for a knowledge base
python index_and_run.py --build-index --kb default

# Run all tests
pytest tests/ -v

# Run single test file
pytest tests/test_ask_validation.py -v

# Run specific test
pytest tests/test_ask_validation.py::TestAskValidation::test_valid_question -v
```

## Architecture Overview

### Entry Point
- `index_and_run.py` - CLI parsing, startup orchestration (~516 LOC). Delegates to extracted modules:
  - `core/app_factory.py` - FastAPI app creation, static files, router mounting
  - `core/model_initializer.py` - LLM, Embedding, Reranker loading with thread-safe caching
  - `core/pipeline_executor.py` - Hybrid search, rerank, context formatting wrappers

### State Management Pattern
The codebase uses a singleton pattern for sharing state between modules:

```python
# In routers, access shared state via:
from routes.state import get_app_state

state = get_app_state()
llm = state.llm_loader()
kb_manager = state.kb_manager
```

**Key singletons:**
- `routes/state.py` - `AppState` singleton for dependency injection to routers
- `core/config_values.py` - `RAGConfig` singleton for env-based configuration (source of truth)
- `core/app_config.py` - `AppConfigManager` for runtime config persistence (app_config.json)
- `core/rag_context.py` - `RAGContext` for core dependencies

### Core Modules (in `core/`)
33 modules total. Key ones:
- `core/config_values.py` - `RAGConfig` env-based singleton (source of truth)
- `core/rag_context.py` - `RAGContext` dependency injection for core deps
- `core/app_config.py` - Runtime config persistence (`app_config.json`)
- `core/search.py` / `core/rrf_fusion.py` - Hybrid search + RRF fusion
- `core/query.py` / `core/context.py` - Query processing & context assembly
- `core/semantic_router.py` - DEPRECATED, pending removal (Phase 4). Dead in production; the live `/ask` path does not call it. See `core/intent_classifier.py` + `routes/ask_pipeline.py`.
- `core/intent_classifier.py` - Intent classification engine (used for prompt-template selection + response metadata on the live path)
- `core/prompt_manager.py` - YAML prompt template manager (hot-reloadable)
- `core/conversation_memory.py` - Multi-turn sliding window memory
- `core/response_validator.py` - Citation & hallucination validation
- `core/cache.py` / `core/embedding_rerank_cache.py` - Caching layers
- `core/crag_evaluation.py` - CRAG-style retrieval evaluation. Currently unused in production (0 callers). KB-routing uses a separate module, `core/kb_router_crag.py`.
- `core/legal_graph.py` - Legal document relation graph (experimental)
- `core/kb_manager.py` - Knowledge Base CRUD & metadata
- `core/rag_logger.py` - Advanced logging with hot-reload
- `core/rag_debugger.py` - Step-by-step pipeline debugging
- `core/model_performance_tracker.py` - Model perf metrics
- `core/health.py` / `core/responses.py` - Health checks & response helpers

### Route Organization
All FastAPI routers are in `routes/` (11 routers registered in `core/app_factory.py`):
- `ask.py` - Main Q&A endpoints (`/ask`, `/ask/stream`, `/ask/classify`, `/ask/intents`, `/ask/clear-history`)
- `ask_streaming_handler.py` - SSE streaming response generator (extracted from ask.py)
- `api_v1.py` - Versioned API (`/api/v1/*`) with health checks, metrics
- `knowledge_base.py` - KB management (`/kbs`)
- `models.py` - Model management
- `prompts.py` - Prompt template management (`/prompts`, `/prompts/reload`)
- `analytics.py` - Usage analytics (`/api/analytics/*`)
- `debug.py` - Debug tracing (`/debug/*`)
- `system.py` - System status & dependency init
- `system_config.py` - Config management (`/config/*`)
- `embedding_migration_routes.py` - Embedding consistency & migration (`/embedding/*`, `/migration/*`)
- `logging_metrics_routes.py` - Logging config & metrics (`/logging/*`)
- `state.py` - Shared state (not a router)

### Adapters & Pipelines
- `adapters/` - LangChain integration (`HVHQRetriever`) — optional external integration, not on the default `/ask` path
- `pipelines/` - DEPRECATED, pending removal (Phase 4). Intent-specific pipeline classes that are dead in production.
- `prompts/templates.yaml` - 9 hot-reloadable prompt templates
- `config/intents.yaml` - Intent definitions for `intent_classifier` (keyword/embedding matching → prompt-template selection + metadata)

### RAG Pipeline Flow
The production `/ask` answer path runs through `routes/ask.py` → `_do_retrieval` (`routes/ask_pipeline.py`). It does NOT use `semantic_router`/`pipelines/` (those are deprecated, pending removal in Phase 4).
1. Query → `get_pipeline_config()` (`core/query.py`) selects simple/complex retrieval config (top_k, max_tokens). Per-intent routing is performed inside `_do_retrieval` (after Phase 3), not via `semantic_router`.
2. `hybrid_search()` (FAISS semantic + BM25 keyword) → `rrf_fusion()`
3. `rerank_passages()` (BGE cross-encoder)
4. Retrieval retry + selective query expansion (`routes/retrieval_retry.py`) when scores are low
5. Context filtering, article/topic dedup, adaptive passage selection → `format_context()` (passage compression, dedup, score-gap filter)
6. Conversation memory → injected via `conversation_memory.get_history()`
7. LLM → Streaming or sync response generation
8. Response → `response_validator.validate()` (citations, hallucination detection) + `sanitize_answer` boundary

### Frontend
- `static/index.html` - Main UI
- `static/analytics.html` - Analytics dashboard
- `static/enhanced_debug_dashboard.html` - Debug session viewer
- `static/libs/` - Offline JS libraries (Chart.js, Marked.js, DOMPurify)

## Key Patterns

### Adding New Routes
1. Create router in `routes/new_router.py`
2. Import and use `get_app_state()` for shared dependencies
3. Include router in `core/app_factory.py` `register_routers()`:
```python
from routes.new_router import router as new_router
app.include_router(new_router)
```

### Debug Tracing
Use `rag_debugger.breakpoint()` to add trace points:
```python
from core.rag_debugger import rag_debugger

rag_debugger.breakpoint(
    "step_name",
    session_id=session_id,
    variable1=value1,
    execution_time=elapsed_time  # Optional - calculated from timestamps if 0
)
```

### Standard API Responses
Use helpers from `core/responses.py`:
```python
from core.responses import success_response, error_response, paginated_response
```

## Testing
- 33 test files in `tests/` directory (~500+ tests)
- Tests use pytest fixtures
- No external services required - all tests are self-contained
- Phase test files (`test_optimization_phase*.py`, `test_code_review_fixes_phase*.py`, `test_quality_fixes_r*.py`) verify regression for incremental refactor phases
