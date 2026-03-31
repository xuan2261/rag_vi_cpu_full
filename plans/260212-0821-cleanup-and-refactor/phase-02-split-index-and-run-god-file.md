# Phase 2: Tách index_and_run.py God File

## Overview
- **Priority:** P1
- **Status:** Pending
- **Effort:** 2.5h
- **Risk:** Medium — thay đổi entry point, cần test kỹ

## Context
- `index_and_run.py` hiện tại: **1634 LOC** (gấp 8.2x guideline 200 LOC)
- Chứa: model loading, app creation, RAG pipeline logic, route registration, indexing, CLI parsing
- Mục tiêu: tách thành ~300 LOC entry point + modules mới

## Key Insights

`index_and_run.py` hiện làm quá nhiều việc:
1. **CLI parsing** (--build-index, --kb)
2. **Model initialization** (load LLM, embedding, reranker)
3. **App creation** (FastAPI setup, middleware, static files)
4. **Route registration** (mount all routers)
5. **RAG pipeline functions** (hybrid_search wrapper, rerank wrapper, format_context wrapper)
6. **Index building** (document processing, embedding, FAISS/BM25 creation)
7. **Server startup** (uvicorn)

## Architecture: Tách Thành Gì

```
index_and_run.py (1634 LOC)
    ↓ tách thành
├── index_and_run.py          (~200 LOC) - CLI + startup orchestration
├── core/app_factory.py       (~150 LOC) - FastAPI app creation + route mounting
├── core/model_initializer.py (~180 LOC) - Model loading (LLM, embedding, reranker)
└── core/pipeline_executor.py (~150 LOC) - RAG pipeline wrappers (search, rerank, context)
```

**Lưu ý:** Index building logic (~400 LOC) GIỮ NGUYÊN trong index_and_run.py vì:
- Chỉ chạy khi `--build-index`
- Không ảnh hưởng server runtime
- Tách riêng sẽ tạo thêm circular dependency với kb_manager

## Related Code Files

### Files to CREATE
| File | LOC est. | Responsibility |
|------|----------|----------------|
| `core/app_factory.py` | ~150 | `create_app()` → FastAPI instance, middleware, static, routers |
| `core/model_initializer.py` | ~180 | `initialize_models()` → load LLM, embedding, reranker |
| `core/pipeline_executor.py` | ~150 | `PipelineExecutor` class → hybrid_search, rerank, format_context wrappers |

### Files to MODIFY
| File | Changes |
|------|---------|
| `index_and_run.py` | Slim down: import từ 3 modules mới, chỉ còn CLI + startup orchestration |

### Files KHÔNG THAY ĐỔI
- `routes/state.py` — AppState vẫn nhận dependencies qua init, không cần sửa
- `routes/*.py` — Vẫn dùng `get_app_state()`, không ảnh hưởng
- `core/rag_context.py` — Vẫn là DI container, không sửa
- `core/config_values.py` — Vẫn singleton, không sửa

## Implementation Steps

### Step 1: Đọc và phân tích index_and_run.py (15 phút)

Xác định ranh giới tách:
- **Lines ~1-100:** Imports + CLI arg parsing
- **Lines ~100-300:** Model loading functions
- **Lines ~300-500:** Pipeline wrapper functions (hybrid_search, rerank, etc.)
- **Lines ~500-700:** FastAPI app creation, middleware, route mounting
- **Lines ~700-1200:** Index building logic
- **Lines ~1200-1634:** Server startup, warmup, main

### Step 2: Tạo core/model_initializer.py (~180 LOC)

Tách các functions liên quan model loading:
```python
# core/model_initializer.py
"""Model initialization: LLM, Embedding, Reranker loading."""

def load_llm_model(config) -> object:
    """Load LLM model (GGUF format via llama-cpp-python)."""
    # Move from index_and_run.py

def load_embedding_model(config) -> object:
    """Load SentenceTransformer embedding model."""
    # Move from index_and_run.py

def load_reranker_model(config) -> object:
    """Load BGE cross-encoder reranker."""
    # Move from index_and_run.py

def initialize_all_models(config):
    """Initialize all models with lazy loading."""
    # Orchestrate loading, return dict of loaders
```

### Step 3: Tạo core/pipeline_executor.py (~150 LOC)

Tách RAG pipeline wrapper functions:
```python
# core/pipeline_executor.py
"""RAG pipeline execution: search, rerank, context formatting."""

class PipelineExecutor:
    """Wraps core RAG pipeline functions for use by routes."""

    def __init__(self, rag_context, config):
        self.ctx = rag_context
        self.config = config

    def hybrid_search(self, query, kb_name, top_k=None, alpha=None):
        """Execute hybrid search (FAISS + BM25)."""
        # Move wrapper from index_and_run.py

    def rerank_passages(self, query, passages, top_k=None):
        """Rerank passages using cross-encoder."""
        # Move wrapper from index_and_run.py

    def format_context(self, passages, max_tokens=None):
        """Format passages into context string with token limit."""
        # Move wrapper from index_and_run.py
```

### Step 4: Tạo core/app_factory.py (~150 LOC)

Tách FastAPI app creation:
```python
# core/app_factory.py
"""FastAPI application factory: app creation, middleware, route mounting."""

def create_app(config, app_state) -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(title="HVHQ RAG Assistant", ...)

    # CORS middleware
    # Static files mounting
    # Router registration
    # Exception handlers

    return app

def register_routers(app: FastAPI):
    """Mount all API routers."""
    # Move router imports and app.include_router calls
```

### Step 5: Slim index_and_run.py (~200 LOC)

Chỉ giữ lại:
```python
# index_and_run.py - Entry point (~200 LOC)
"""Entry point: CLI parsing, startup orchestration, index building."""

import argparse
from core.app_factory import create_app
from core.model_initializer import initialize_all_models
from core.pipeline_executor import PipelineExecutor

def parse_args(): ...
def build_index(args): ...  # Giữ nguyên index building logic
def start_server(args): ...

if __name__ == "__main__":
    args = parse_args()
    if args.build_index:
        build_index(args)
    else:
        start_server(args)
```

### Step 6: Update imports trong index_and_run.py

Thay thế inline functions bằng imports từ modules mới. Giữ nguyên mọi behavior.

### Step 7: Chạy tests

```bash
pytest tests/ -v
```
Kỳ vọng: 311+ tests pass.

### Step 8: Test manual — server startup

```bash
python index_and_run.py
# Verify: server starts, /api/v1/health returns OK
```

## Todo List

- [ ] Đọc index_and_run.py, map từng section
- [ ] Tạo core/model_initializer.py — tách model loading
- [ ] Tạo core/pipeline_executor.py — tách pipeline wrappers
- [ ] Tạo core/app_factory.py — tách app creation + route mounting
- [ ] Slim index_and_run.py xuống ~200 LOC
- [ ] Update tất cả imports
- [ ] pytest tests/ -v → all pass
- [ ] Manual test: server startup + /api/v1/health

## Success Criteria

- `index_and_run.py` ≤ 300 LOC
- 3 modules mới, mỗi module ≤ 200 LOC
- `pytest tests/ -v` → 100% pass
- Server start thành công, API hoạt động bình thường
- Không thay đổi behavior hay API contract

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Circular import | High | Tách theo dependency direction: model_init → pipeline → app_factory → index_and_run |
| Broken startup | High | Test server startup manually after tách |
| Missing import | Medium | Grep tất cả references trước khi di chuyển function |
| AppState break | Medium | AppState nhận dependencies qua init, không cần sửa |

## Next Steps

- Phase 3: Tách `routes/ask.py` fat router
