# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Run Commands

```bash
# Run server (default port 8686)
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
- `index_and_run.py` - Main FastAPI application (~3000+ lines). Initializes models, configures routes, handles the RAG pipeline (hybrid search, reranking, LLM generation).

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
- `core/config_values.py` - `RAGConfig` singleton for all configuration
- `core/rag_context.py` - `RAGContext` for core dependencies

### Route Organization
All FastAPI routers are in `routes/`:
- `ask.py` - Main Q&A endpoints (`/ask`, `/ask/stream`)
- `api_v1.py` - Versioned API (`/api/v1/*`) with health checks, metrics
- `knowledge_base.py` - KB management (`/kbs`)
- `models.py` - Model management
- `analytics.py` - Usage analytics (`/api/analytics/*`)
- `debug.py` - Debug tracing (`/debug/*`)
- `state.py` - Shared state (not a router)

### RAG Pipeline Flow
1. Query → `hybrid_search()` (FAISS semantic + BM25 keyword)
2. Results → `rerank_passages()` (BGE cross-encoder)
3. Context → `format_context_with_token_limit()`
4. LLM → Streaming or sync response generation

### Frontend
- `static/index.html` - Main UI
- `static/analytics.html` - Analytics dashboard
- `static/enhanced_debug_dashboard.html` - Debug session viewer
- `static/libs/` - Offline JS libraries (Chart.js, Marked.js, DOMPurify)

## Key Patterns

### Adding New Routes
1. Create router in `routes/new_router.py`
2. Import and use `get_app_state()` for shared dependencies
3. Include router in `index_and_run.py`:
```python
from routes.new_router import router as new_router
app.include_router(new_router)
```

### Debug Tracing
Use `rag_debugger.breakpoint()` to add trace points:
```python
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
- 156 tests in `tests/` directory
- Tests use pytest fixtures
- No external services required - all tests are self-contained
