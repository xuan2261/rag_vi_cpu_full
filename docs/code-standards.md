# Code Standards - RAG Vietnamese CPU

**Phiên bản:** 2.5.1 | **Cập nhật:** 2025-02-13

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
from core.semantic_router import get_semantic_router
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
- `RAGConfig` - Configuration
- `RAGContext` - Dependency injection
- `AppState` - Route state bridge
- `RAGCache` - Caching layer
- `PromptManager` - Prompt templates (v2.5)
- `ConversationManager` - Session memory (v2.5)
- `SemanticRouter` - Intent routing (v2.5)
- `IntentClassifier` - Intent classification (v2.5)
- `ResponseValidator` - Response quality validation (v2.5)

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

### 6. Pipeline Strategy Pattern (v2.5)

Dùng cho intent-based routing với specialized pipelines.

```python
from pipelines.base_pipeline import BasePipeline
from pipelines.legal_pipeline import LegalPipeline
from pipelines.technical_pipeline import TechnicalPipeline

# Each pipeline defines its own parameters
class LegalPipeline(BasePipeline):
    alpha = 0.70      # More keyword weight for citations
    top_k = 8         # More results for legal context
    template = "qa_legal"

# Router selects pipeline based on intent
router = get_semantic_router()
pipeline = router.route(query)  # Returns appropriate pipeline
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

### 7. Graceful Degradation Pattern (v2.5)

Dùng cho optional dependencies như LangChain.

```python
# In adapters/langchain_adapter.py
try:
    from langchain_core.retrievers import BaseRetriever
    from langchain_core.documents import Document
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseRetriever = object  # Fallback to base object

class HVHQRetriever(BaseRetriever if LANGCHAIN_AVAILABLE else object):
    """Retriever that works with or without LangChain installed."""

    def __init__(self, base_url: str, kb: str = "default"):
        if not LANGCHAIN_AVAILABLE:
            raise ImportError("LangChain not installed. Run: pip install langchain-core")
        super().__init__()
        self.base_url = base_url
        self.kb = kb
```

**Usage pattern:**
```python
# Check availability before use
from adapters.langchain_adapter import LANGCHAIN_AVAILABLE

if LANGCHAIN_AVAILABLE:
    from adapters.langchain_adapter import HVHQRetriever
    retriever = HVHQRetriever(base_url="http://localhost:8000")
else:
    # Use native API instead
    pass
```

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
from typing import Any, Callable, Dict, List, Optional, Union

def hybrid_search(
    query: str,
    kb_name: str = "default",
    top_k: int = 5,
    alpha: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Perform hybrid search.

    Args:
        query: Search query
        kb_name: Knowledge base name
        top_k: Number of results
        alpha: Weight for semantic vs keyword (0-1)

    Returns:
        List of search results with scores
    """
    ...
```

### Pydantic Models

```python
from pydantic import BaseModel, Field, field_validator

class AskReq(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000)
    kb: str = Field(default="default", min_length=1, max_length=100)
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

### Standard Pattern

```python
from core.responses import APIError, ErrorCode

@router.post("/ask")
async def ask(req: AskReq):
    try:
        # Business logic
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

### Error Codes

| Code | Constant | HTTP Status |
|------|----------|-------------|
| `E001` | `VALIDATION_ERROR` | 400 |
| `E002` | `NOT_FOUND` | 404 |
| `E003` | `INTERNAL_ERROR` | 500 |
| `E004` | `SERVICE_UNAVAILABLE` | 503 |

---

## Logging

### Logger Setup

```python
import logging

logger = logging.getLogger(__name__)

# Levels
logger.debug("Detailed debug info")
logger.info("General info")
logger.warning("Warning message")
logger.error("Error occurred")
logger.exception("Error with traceback")
```

### Log Format

```python
# User-facing (Vietnamese)
logger.info("Đang xử lý câu hỏi: %s", question[:50])

# Technical (English)
logger.debug("Hybrid search completed in %.2fs, found %d results", elapsed, count)
```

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
        assert config.PORT == 8000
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

---

## Configuration Access

### Recommended Pattern

```python
from core.config_values import get_config

def some_function():
    config = get_config()

    # Use config values
    alpha = config.HYBRID_ALPHA
    pool_size = config.HYBRID_POOL

    # Never hardcode values that exist in config
    # Bad: top_k = 5
    # Good: top_k = config.TOP_K_DEFAULT
```

### Environment Variables

```python
# In config_values.py - uses helpers from config_helpers.py
self.HYBRID_ALPHA = safe_float_range("HYBRID_ALPHA", 0.85, 0.0, 1.0)

# Helper functions (core/config_helpers.py)
def safe_int(env_var: str, default: int, logger=None) -> int:
    try:
        value = os.environ.get(env_var, str(default))
        value = value.split("#")[0].strip()  # Strip inline comments
        return int(value)
    except (ValueError, TypeError):
        return default

def safe_float_range(env_var: str, default: float, min_val: float, max_val: float, logger=None) -> float:
    value = safe_float(env_var, default, logger)
    if value < min_val or value > max_val:
        return default
    return value
```

---

## Route Access Pattern

### From Routes to Shared State

```python
from routes.state import get_app_state

@router.post("/ask")
async def ask(req: AskReq):
    state = get_app_state()

    # Access shared resources
    llm = state.llm_loader()
    kb_manager = state.kb_manager

    # Call functions
    results = state.hybrid_search(req.question, req.kb)
```

---

## Documentation

### Docstrings (Google Style)

```python
def hybrid_search(
    query: str,
    kb_name: str = "default",
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Perform hybrid search combining FAISS and BM25.

    Args:
        query: The search query string.
        kb_name: Name of the knowledge base to search.
        top_k: Number of top results to return.

    Returns:
        List of dictionaries containing:
            - text: The matched text content
            - score: Combined relevance score
            - metadata: Document metadata

    Raises:
        ValueError: If kb_name is invalid.
        FileNotFoundError: If knowledge base not found.

    Example:
        >>> results = hybrid_search("Điều kiện nghỉ phép", "noi_quy")
        >>> print(results[0]["text"])
    """
```

---

## Security

### Input Validation

```python
# Always validate user input
@field_validator("kb")
@classmethod
def validate_kb(cls, v: str) -> str:
    v = v.lower().strip()
    # Prevent path traversal
    if ".." in v or "/" in v or "\\" in v:
        raise ValueError("Invalid KB name")
    return v
```

### XSS Protection

```python
# Frontend - use DOMPurify
const clean = DOMPurify.sanitize(userContent);
element.innerHTML = clean;
```

### Secrets

```python
# Never commit secrets
# Use .env (gitignored) for sensitive values
# Configure environment variables per docs/INSTALLATION.md
```

---

## Xem Thêm

- [codebase-summary.md](./codebase-summary.md) - Tổng quan codebase
- [system-architecture.md](./system-architecture.md) - Kiến trúc hệ thống
- [project-overview-pdr.md](./project-overview-pdr.md) - Product Development Requirements
