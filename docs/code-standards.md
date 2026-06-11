# Code Standards - RAG Vietnamese CPU

**Phiên bản:** 2.6.0 | **Cập nhật:** 2026-05-18

---

## Quy Ước Chung

### Ngôn Ngữ
- **Code**: English (variables, functions, classes, comments)
- **Documentation**: Vietnamese (user-facing docs)
- **Logs**: Vietnamese (user messages), English (technical logs)

### Formatting
- **Indent**: 4 spaces (không dùng tabs)
- **Line length**: Max 100 characters
- **Quotes**: Double quotes cho strings
- **Trailing comma**: Có trong multiline lists/dicts

---

## Import Structure

### Thứ Tự Import

```python
# 1. Standard library
import os
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# 2. Third-party
import numpy as np
import faiss
from fastapi import FastAPI, Query
from pydantic import BaseModel

# 3. Local - core
from core.config_values import get_config
from core.rag_context import get_rag_context
from core.search import hybrid_search
from core.prompt_manager import get_prompt_manager
from core.conversation_memory import get_conversation_manager
from core.intent_classifier import get_intent_classifier
from core.response_validator import get_response_validator

# 4. Local - adapters (v2.5)
from adapters.langchain_adapter import HVHQRetriever, HVHQRetrieverSimple

# 5. Local - routes/utils
from routes.state import get_app_state
```

### Import Aliases

```python
from core.config_helpers import (
    safe_bool,
    safe_float,
    safe_float_range,
    safe_int,
    safe_str,
    load_text_file,
)
```

---

## Design Patterns

### 1. Singleton Pattern

Dùng cho configuration và shared state.

```python
class RAGConfig:
    _instance: Optional["RAGConfig"] = None

    def __new__(cls, root_path: Optional[Path] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, root_path: Optional[Path] = None):
        if self._initialized:
            return
        self._initialized = True
        # initialization code...

    @classmethod
    def reset(cls):
        """Reset singleton for testing"""
        cls._instance = None
```

**Singletons trong codebase:**
- `RAGConfig` - Configuration (core/config_values.py)
- `RAGContext` - Dependency injection (core/rag_context.py)
- `AppState` - Route state bridge (routes/state.py)
- `RAGCache` - Two-tier caching (core/cache.py)
- `PromptManager` - Prompt templates w/ hot-reload (core/prompt_manager.py)
- `ConversationManager` - Session memory (core/conversation_memory.py)
- `IntentClassifier` - Intent classification (core/intent_classifier.py)
- `ResponseValidator` - Validates citations, hallucination, echo; retry/fallback (core/response_validator.py)

### 2. Dependency Injection

Functions nhận dependencies qua parameters thay vì import trực tiếp.

```python
# Good - DI pattern
def multi_hop_context(
    query: str,
    hybrid_search_fn: Callable,  # Injected
    rerank_fn: Callable,         # Injected
    kb_name: str = "default",
) -> List[Dict]:
    results = hybrid_search_fn(query, kb_name)
    return rerank_fn(results)

# Bad - direct import
def multi_hop_context(query: str):
    from core.search import hybrid_search  # Hard dependency
    return hybrid_search(query)
```

### 3. Factory Pattern (Lazy Loading)

Dùng cho models và heavy resources.

```python
class RAGContext:
    def __init__(self):
        self._llm = None
        self._llm_loader = None

    def set_llm_loader(self, loader: Callable):
        self._llm_loader = loader

    @property
    def llm(self):
        if self._llm is None and self._llm_loader:
            self._llm = self._llm_loader()
        return self._llm
```

### 4. Standard Response Pattern

Consistent JSON response format.

```python
from core.responses import success_response, error_response, paginate

@router.get("/items")
def get_items(page: int = 1, page_size: int = 20):
    try:
        items = fetch_items()
        return paginate(items, page, page_size)
    except Exception as e:
        return error_response(ErrorCode.INTERNAL_ERROR, str(e))
```

**Response format:**
```json
{
    "success": true,
    "data": {...},
    "error": null,
    "timestamp": "2025-01-13T00:00:00"
}
```

### 5. Template Pattern (v2.5)

Dùng cho prompt templates với hot-reload.

```python
from core.prompt_manager import get_prompt_manager

# Get singleton
pm = get_prompt_manager()

# Render template with variables
prompt = pm.render("qa_default", question=query, context=context)

# Hot-reload templates
pm.reload()
```

**Template format (YAML):**
```yaml
qa_default:
  system: "Bạn là trợ lý AI..."
  user: |
    Câu hỏi: {question}
    Ngữ cảnh: {context}
```

### 6. Pipeline Strategy Pattern — DEPRECATED, pending removal (Phase 4)

> Dead in production. The live `/ask` path uses `routes/ask_pipeline.py::_do_retrieval` + `core/query.py::get_pipeline_config`, NOT this router/pipeline layer. Documented here for legacy reference only.

```python
# DEPRECATED — not on the live /ask path.
from pipelines.legal_pipeline import LegalPipeline

class LegalPipeline(BasePipeline):
    alpha = 0.70
    top_k = 8
    template = "qa_legal"

router = get_semantic_router()
pipeline = router.route(query)
result = pipeline.execute(query, context)
```

**Pipelines (`pipelines/`):**
| Pipeline | Alpha | Top-K | Use Case |
|----------|-------|-------|----------|
| general | 0.75 | 5 | Default fallback |
| legal | 0.70 | 8 | Legal documents |
| technical | 0.80 | 6 | Technical queries |
| comparison | 0.75 | 10 | Compare items |
| definition | 0.85 | 4 | Define terms |

### 7. Graceful Degradation Pattern

Optional dependencies (e.g. LangChain) handled via try/import with `LANGCHAIN_AVAILABLE` flag. Classes fall back to `object` base when dependency missing; raise `ImportError` with install instructions on use.

---

## Naming Conventions

### Variables & Functions

| Type | Convention | Example |
|------|------------|---------|
| Variables | snake_case | `kb_name`, `top_k` |
| Functions | snake_case | `hybrid_search()`, `get_config()` |
| Constants | UPPER_SNAKE | `MAX_TOKENS`, `HYBRID_ALPHA` |
| Private | _prefix | `_safe_int()`, `_instance` |

### Classes

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `RAGConfig`, `AppState` |
| Exceptions | PascalCase + Error | `APIError`, `ConfigError` |
| Models | PascalCase | `AskReq`, `APIResponse` |

### Files & Modules

| Type | Convention | Example |
|------|------------|---------|
| Modules | snake_case | `config_values.py`, `text_processing.py` |
| Test files | test_prefix | `test_config_values.py` |
| Constants file | UPPER or snake | `constants.py` |

---

## Type Hints

### Required cho public APIs

```python
def hybrid_search(
    query: str,
    kb_name: str = "default",
    top_k: int = 5,
    alpha: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Perform hybrid search. Returns list of results with scores."""
    ...
```

### Pydantic Models

```python
class AskReq(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000)
    kb: str = Field(default="default", min_length=1, max_length=100)
    session_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=50)
    stream: bool = False

    @field_validator("kb")
    @classmethod
    def validate_kb(cls, v: str) -> str:
        v = v.lower().strip()
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Invalid KB name")
        return v
```

---

## Error Handling

```python
from core.responses import APIError, ErrorCode

@router.post("/ask")
async def ask(req: AskReq):
    try:
        result = process_query(req.question)
        return success_response(result)
    except ValueError as e:
        raise APIError(400, ErrorCode.VALIDATION_ERROR, str(e))
    except FileNotFoundError as e:
        raise APIError(404, ErrorCode.NOT_FOUND, str(e))
    except Exception as e:
        logger.exception("Unexpected error")
        raise APIError(500, ErrorCode.INTERNAL_ERROR, "Internal server error")
```

| Code | Constant | HTTP |
|------|----------|------|
| `E001` | `VALIDATION_ERROR` | 400 |
| `E002` | `NOT_FOUND` | 404 |
| `E003` | `INTERNAL_ERROR` | 500 |
| `E004` | `SERVICE_UNAVAILABLE` | 503 |

---

## Logging

```python
import logging
logger = logging.getLogger(__name__)

# User-facing (Vietnamese)
logger.info("Đang xử lý câu hỏi: %s", question[:50])
# Technical (English)
logger.debug("Hybrid search completed in %.2fs, found %d results", elapsed, count)
```

Levels: `debug` → `info` → `warning` → `error` → `exception` (with traceback).

---

## Testing

### Test Structure

```python
import pytest
from core.config_values import RAGConfig

class TestRAGConfig:
    def setup_method(self):
        """Reset singleton before each test"""
        RAGConfig.reset()

    def test_singleton_behavior(self):
        config1 = RAGConfig()
        config2 = RAGConfig()
        assert config1 is config2

    def test_default_values(self):
        config = RAGConfig()
        assert config.PORT == 8000  # code default; 8686 is common .env override
        assert config.HYBRID_ALPHA == 0.85

    @pytest.mark.parametrize("env_value,expected", [
        ("true", True),
        ("false", False),
        ("1", True),
        ("0", False),
    ])
    def test_safe_bool(self, env_value, expected, monkeypatch):
        monkeypatch.setenv("CACHE_ENABLED", env_value)
        RAGConfig.reset()
        config = RAGConfig()
        assert config.CACHE_ENABLED == expected
```

### Test Commands

```bash
# Run all tests
pytest tests/ -v

# Run specific file
pytest tests/test_config_values.py -v

# Run with coverage
pytest tests/ --cov=core --cov-report=html

# Run specific test
pytest tests/test_search.py::TestHybridSearch::test_basic_search -v
```

### Test Coverage

~500 tests passing, 1-2 skipped. Key test files:

| File | Coverage Area |
|------|--------------|
| test_ask_validation.py | AskReq validation |
| test_config_values.py | RAGConfig singleton |
| test_search.py | Hybrid search, score normalization |
| test_context_dedup.py | deduplicate_by_article_topic |
| test_role_rank.py | Role/rank detection + boost |
| test_streaming_final_render.py | SSE streaming stability |
| test_rag_accuracy_phase3.py | End-to-end RAG accuracy |
| test_code_review_fixes_phase1.py | Critical fixes phase 1 |
| test_code_review_fixes_phase2.py | Search refactor phase 2 |
| test_code_review_fixes_phase3.py | Code cleanup phase 3 |
| test_quality_fixes_r3.py | Quality improvements |

---

## Configuration Access

```python
from core.config_values import get_config

def some_function():
    config = get_config()
    alpha = config.HYBRID_ALPHA
    pool_size = config.HYBRID_POOL
    # Never hardcode values that exist in config
```

Config helpers in `core/config_helpers.py`: `safe_int`, `safe_float`, `safe_float_range`, `safe_bool`, `safe_str`, `load_text_file` — all strip inline comments and return defaults on parse failure.

## Route Access Pattern

```python
from routes.state import get_app_state

@router.post("/ask")
async def ask(req: AskReq):
    state = get_app_state()
    results = state.hybrid_search(req.question, req.kb)
    llm = state.llm_loader()
```

---

## Documentation

### Docstrings (Google Style)

```python
def hybrid_search(query: str, kb_name: str = "default", top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Perform hybrid search combining FAISS and BM25.

    Args:
        query: The search query string.
        kb_name: Name of the knowledge base to search.
        top_k: Number of top results to return.

    Returns:
        List of dicts with keys: text, score, metadata.

    Raises:
        ValueError: If kb_name is invalid.
        FileNotFoundError: If knowledge base not found.
    """
```

---

## Security

**Input validation:** Pydantic `field_validator` on all user inputs; path traversal prevention on `kb` field (reject `..`, `/`, `\`).

**XSS:** Frontend uses `DOMPurify.sanitize()` with offline `purify.min.js` — no CDN.

**Secrets:** Never commit `.env` or credentials. Use environment variables per deployment guide.

---

## Async/Sync I/O Concurrency Rules

### 1. Nguyên Tắc Bất Đồng Bộ
- Mọi hàm xử lý API route dạng `async def` thực hiện các cuộc gọi I/O đồng bộ (SQLite, đọc/ghi tệp tin cấu hình tải nặng, FAISS search, model loading) **BẮT BUỘC** phải bọc cuộc gọi đó bằng `core.async_helpers.to_thread_safe` để chuyển tiếp xử lý sang ThreadPool chuyên dụng.
- **KHÔNG** sử dụng trực tiếp các cuộc gọi chặn (blocking) SQLite/File I/O trên event loop chính của FastAPI để tránh hiện tượng stall (chặn nghẽn) event loop (stall > 50ms p95).
- **KHÔNG** lạm dụng raw `asyncio.to_thread` cho các tác vụ SQLite/File I/O để tránh làm tràn ngập default ThreadPoolExecutor của FastAPI khi tải cao. Thay vào đó, dùng `to_thread_safe` sử dụng executor giới hạn `SQLITE_IO_EXECUTOR(max_workers=16)` nhằm cô lập và kiểm soát hàng đợi ghi SQLite.

Ví dụ đúng:
```python
from core.async_helpers import to_thread_safe

async def _acquire_rate_limit_async(request: Request, state) -> None:
    await to_thread_safe(_acquire_rate_limit_sync, request, state)
```

Quy tắc này được thực thi nghiêm ngặt thông qua bài kiểm thử tĩnh AST tại [test_async_audit_static_check_no_blocking_calls.py](../tests/test_async_audit_static_check_no_blocking_calls.py).

---

## Xem Thêm

- [codebase-summary.md](./codebase-summary.md) - Tổng quan codebase
- [system-architecture.md](./system-architecture.md) - Kiến trúc hệ thống
- [project-overview-pdr.md](./project-overview-pdr.md) - Product Development Requirements
