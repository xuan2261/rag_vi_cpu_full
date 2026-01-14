# Hướng Dẫn Phát Triển

Tài liệu hướng dẫn cho developers làm việc với hệ thống RAG tiếng Việt.

---

## Mục Lục

1. [Thiết Lập Môi Trường](#1-thiết-lập-môi-trường)
2. [Cấu Trúc Code](#2-cấu-trúc-code)
3. [Thêm Module Mới](#3-thêm-module-mới)
4. [Thêm API Endpoint](#4-thêm-api-endpoint)
5. [Viết Tests](#5-viết-tests)
6. [Debug và Logging](#6-debug-và-logging)
7. [Best Practices](#7-best-practices)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Thiết Lập Môi Trường

### 1.1 Yêu Cầu Hệ Thống

- Python 3.10+
- RAM: 16GB+ (khuyến nghị 32GB)
- CPU: 4+ cores
- Disk: 20GB+ cho models

### 1.2 Cài Đặt

```bash
# Clone repository
git clone <repo-url>
cd rag_vi_cpu_full

# Tạo virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\Activate.ps1

# Activate (Linux/Mac)
source .venv/bin/activate

# Cài đặt dependencies
pip install -r requirements.txt
```

### 1.3 Cấu Hình Environment

Tạo file `.env` từ template:

```bash
cp .env.example .env
```

Chỉnh sửa `.env`:

```env
# Directories
DATA_DIR=./data
INDEX_DIR=./index
LLM_MODELS_DIR=./models/llm
EMBEDDING_MODELS_DIR=./models/embedding

# LLM Configuration
CTX_LEN=16384
MAX_TOKENS=2048
TEMPERATURE=0.3
TOP_P=0.9

# Processing
CHUNK_SIZE=512
CHUNK_OVERLAP=50
TOP_K=5
HYBRID_POOL=100

# Server
HOST=0.0.0.0
PORT=8686
```

### 1.4 Chạy Development Server

```bash
# Chạy server
python index_and_run.py

# Chạy với auto-reload (development)
uvicorn index_and_run:app --reload --host 0.0.0.0 --port 8686

# Build index cho knowledge base
python index_and_run.py --build-index --kb noi_quy
```

### 1.5 Docker Deployment (Mới)

```bash
# Build Docker image
docker build -t rag-vi-cpu .

# Chạy container
docker run -d -p 8000:8000 \
    -v ./data:/app/data \
    -v ./models:/app/models \
    rag-vi-cpu

# Hoặc dùng docker-compose
docker-compose up -d

# Với monitoring (Prometheus + Grafana)
docker-compose --profile monitoring up -d
```

---

## 2. Cấu Trúc Code

### 2.1 Tổng Quan

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point - KHÔNG thêm logic mới ở đây
├── Dockerfile            # Docker build file (MỚI)
├── docker-compose.yml    # Docker compose config (MỚI)
├── core/                 # Business logic - Thêm logic mới ở đây
├── routes/               # API endpoints - Thêm endpoints ở đây
├── tests/                # Unit tests
└── docs/                 # Documentation
```

### 2.2 Nguyên Tắc Phân Chia

| Layer              | Chức năng                        | Ví dụ                     |
| ------------------ | -------------------------------- | ------------------------- |
| `index_and_run.py` | Orchestration, khởi tạo          | Load models, start server |
| `core/`            | Business logic, algorithms       | Search, text processing   |
| `routes/`          | HTTP endpoints, request handling | /ask, /kb/list            |
| `tests/`           | Unit và integration tests        | test_search.py            |

### 2.3 Import Convention

```python
# Core modules
from core import get_config, get_rag_context
from core.search import hybrid_search, multi_hop_context
from core.text_processing import normalize_text
from core.responses import success_response, paginate, APIError
from core.health import get_metrics, HealthChecker

# Routes
from routes.state import get_app_state
from routes import ask_router, kb_router, api_v1_router
```

---

## 3. Thêm Module Mới

### 3.1 Thêm Function vào Core

**Bước 1:** Tạo hoặc sửa file trong `core/`

```python
# core/my_feature.py

from typing import List, Dict, Optional, Callable

def my_new_function(
    param1: str,
    param2: int,
    # Dependency injection cho external dependencies
    external_fn: Optional[Callable] = None,
    logger = None,
) -> List[Dict]:
    """
    Mô tả function.

    Args:
        param1: Mô tả param1
        param2: Mô tả param2
        external_fn: Injected dependency
        logger: Optional logger

    Returns:
        List of results
    """
    if logger:
        logger.info(f"Processing: {param1}")

    # Logic here
    result = []

    return result
```

**Bước 2:** Export trong `core/__init__.py`

```python
# core/__init__.py

from .my_feature import my_new_function

__all__ = [
    # ... existing exports
    "my_new_function",
]
```

**Bước 3:** Thêm wrapper trong `index_and_run.py` (nếu cần)

```python
# index_and_run.py

from core.my_feature import my_new_function as _my_new_function

def my_new_function(param1: str, param2: int):
    """Wrapper injecting local dependencies."""
    return _my_new_function(
        param1=param1,
        param2=param2,
        external_fn=some_local_function,
        logger=rag_logger,
    )
```

### 3.2 Thêm vào RAGContext

Nếu function cần được share qua dependency injection:

```python
# core/rag_context.py

class RAGContext:
    # Thêm property
    @property
    def my_new_function(self) -> Optional[Callable]:
        return self._my_new_function

    @my_new_function.setter
    def my_new_function(self, fn: Callable):
        self._my_new_function = fn

# Thêm vào init_rag_context
def init_rag_context(
    # ... existing params
    my_new_function_fn: Optional[Callable] = None,
) -> RAGContext:
    ctx = get_rag_context()
    # ... existing setups
    if my_new_function_fn:
        ctx.my_new_function = my_new_function_fn
    return ctx
```

---

## 4. Thêm API Endpoint

### 4.1 Thêm vào Route Hiện Có

```python
# routes/ask.py

from pydantic import BaseModel
from fastapi import APIRouter

router = APIRouter()

class MyRequest(BaseModel):
    field1: str
    field2: int

    model_config = {"protected_namespaces": ()}

class MyResponse(BaseModel):
    result: str
    metadata: dict

@router.post("/my-endpoint", response_model=MyResponse)
async def my_endpoint(req: MyRequest):
    """
    Mô tả endpoint.
    """
    state = get_app_state()

    # Sử dụng dependencies từ state
    result = state.some_function(req.field1)

    return MyResponse(
        result=result,
        metadata={"processed": True}
    )
```

### 4.2 Tạo Route Mới

**Bước 1:** Tạo file route mới

```python
# routes/my_route.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from .state import get_app_state

router = APIRouter(prefix="/my-feature", tags=["My Feature"])

class FeatureRequest(BaseModel):
    param: str

@router.get("/status")
async def get_status():
    return {"status": "ok"}

@router.post("/process")
async def process(req: FeatureRequest):
    state = get_app_state()
    # Process logic
    return {"result": "processed"}
```

**Bước 2:** Export trong `routes/__init__.py`

```python
# routes/__init__.py

from .my_route import router as my_feature_router

__all__ = [
    # ... existing
    "my_feature_router",
]
```

**Bước 3:** Include trong `index_and_run.py`

```python
# index_and_run.py

from routes import my_feature_router

app.include_router(my_feature_router)
```

### 4.3 Sử dụng Standard Response Format (Mới)

Sử dụng standard responses cho consistency:

```python
# routes/my_route.py

from fastapi import APIRouter
from core.responses import (
    success_response,
    paginate,
    error_response,
    ErrorCode,
    APIError
)

router = APIRouter(prefix="/api/v1/my-feature", tags=["My Feature"])

@router.get("/items")
async def list_items(page: int = 1, page_size: int = 20):
    """List items with pagination"""
    items = fetch_all_items()
    return paginate(items, page=page, page_size=page_size)

@router.get("/items/{id}")
async def get_item(id: str):
    """Get single item"""
    item = find_item(id)
    if not item:
        raise APIError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message=f"Item '{id}' not found"
        )
    return success_response(item)

@router.post("/items")
async def create_item(data: ItemCreate):
    """Create new item"""
    try:
        item = create_new_item(data)
        return success_response(item)
    except ValidationError as e:
        return error_response(
            ErrorCode.VALIDATION_ERROR,
            str(e),
            field=e.field
        )
```

### 4.4 Thêm Dependencies cho Route

Nếu route cần dependencies mới:

**Bước 1:** Thêm vào `AppState`

```python
# routes/state.py

class AppState:
    # Thêm attribute
    my_dependency: Optional[Any] = None

def init_app_state(
    # ... existing
    my_dependency = None,
):
    state = get_app_state()
    # ... existing
    state.my_dependency = my_dependency
```

**Bước 2:** Pass dependency trong `index_and_run.py`

```python
# index_and_run.py

init_app_state(
    # ... existing
    my_dependency=my_dependency_instance,
)
```

---

## 5. Viết Tests

### 5.1 Cấu Trúc Test

```
tests/
├── __init__.py
├── conftest.py              # Shared fixtures
├── test_config_values.py    # Tests cho config
├── test_rag_context.py      # Tests cho context
├── test_search.py           # Tests cho search (MỚI)
├── test_ask_validation.py   # Tests cho input validation (MỚI)
├── test_compliance.py       # Tests cho response compliance
└── test_api.py              # Integration tests
```

### 5.2 Viết Unit Test

```python
# tests/test_my_feature.py

import pytest
from unittest.mock import Mock, patch

class TestMyFeature:
    """Tests for my_feature module."""

    def setup_method(self):
        """Setup trước mỗi test."""
        # Reset singletons
        from core.config_values import RAGConfig
        RAGConfig.reset()

    def test_basic_functionality(self):
        """Test chức năng cơ bản."""
        from core.my_feature import my_new_function

        result = my_new_function("input", 10)

        assert result is not None
        assert isinstance(result, list)

    def test_with_mocked_dependency(self):
        """Test với mock dependency."""
        from core.my_feature import my_new_function

        mock_fn = Mock(return_value="mocked")

        result = my_new_function(
            "input",
            10,
            external_fn=mock_fn
        )

        mock_fn.assert_called_once()

    def test_error_handling(self):
        """Test xử lý lỗi."""
        from core.my_feature import my_new_function

        with pytest.raises(ValueError):
            my_new_function("", -1)  # Invalid input
```

### 5.3 Viết Integration Test

```python
# tests/test_api.py

import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def client():
    """Create test client."""
    from index_and_run import app
    return TestClient(app)

class TestAskEndpoint:
    """Integration tests for /ask endpoint."""

    def test_ask_success(self, client):
        """Test successful query."""
        response = client.post("/ask", json={
            "question": "Test question",
            "kb": "test_kb"
        })

        assert response.status_code == 200
        assert "answer" in response.json()

    def test_ask_invalid_kb(self, client):
        """Test với KB không tồn tại."""
        response = client.post("/ask", json={
            "question": "Test",
            "kb": "nonexistent_kb"
        })

        assert response.status_code == 404
```

### 5.4 Chạy Tests

```bash
# Chạy tất cả tests
pytest

# Chạy với coverage
pytest --cov=core --cov=routes

# Chạy specific test file
pytest tests/test_my_feature.py

# Chạy với verbose output
pytest -v

# Chạy tests matching pattern
pytest -k "test_search"
```

---

## 6. Debug và Logging

### 6.1 Sử dụng RAG Logger

```python
from core import get_rag_context

ctx = get_rag_context()
logger = ctx.rag_logger

# Các levels
logger.debug("Chi tiết debug")
logger.info("Thông tin chung")
logger.warning("Cảnh báo")
logger.error("Lỗi")
```

### 6.2 Sử dụng RAG Debugger

```python
ctx = get_rag_context()
debugger = ctx.rag_debugger

# Log từng step của RAG pipeline
debugger.log_step("search", {
    "query": query,
    "results_count": len(results),
    "top_score": results[0]["score"] if results else 0
})

debugger.log_step("rerank", {
    "input_count": len(results),
    "output_count": len(reranked)
})

debugger.log_step("generate", {
    "context_tokens": token_count,
    "response_tokens": response_tokens
})
```

### 6.3 Debug Session Files

Sessions được lưu trong `debug/sessions/`:

```json
{
  "session_id": "abc123",
  "timestamp": "2024-01-15T10:30:00",
  "steps": [
    {
      "name": "search",
      "data": { "query": "...", "results_count": 10 },
      "duration_ms": 150
    },
    {
      "name": "rerank",
      "data": { "input_count": 10, "output_count": 5 },
      "duration_ms": 200
    }
  ]
}
```

### 6.4 Performance Profiling

```python
import time
from contextlib import contextmanager

@contextmanager
def timer(name: str, logger=None):
    start = time.perf_counter()
    yield
    elapsed = time.perf_counter() - start
    msg = f"{name}: {elapsed:.3f}s"
    if logger:
        logger.info(msg)
    else:
        print(msg)

# Sử dụng
with timer("hybrid_search", logger):
    results = hybrid_search(query, kb)
```

---

## 7. Best Practices

### 7.1 Code Style

```python
# Đúng: Type hints đầy đủ
def process_query(
    query: str,
    top_k: int = 5,
    logger: Optional[logging.Logger] = None,
) -> List[Dict[str, Any]]:
    pass

# Sai: Thiếu type hints
def process_query(query, top_k=5, logger=None):
    pass
```

### 7.2 Dependency Injection

```python
# Đúng: Inject dependencies
def search(
    query: str,
    search_fn: Callable,  # Injected
    rerank_fn: Callable,  # Injected
):
    results = search_fn(query)
    return rerank_fn(results)

# Sai: Hard-coded dependencies
def search(query: str):
    from some_module import search_impl, rerank_impl
    results = search_impl(query)
    return rerank_impl(results)
```

### 7.3 Error Handling

```python
# Đúng: Specific exceptions với context
def load_index(kb_name: str):
    index_path = INDEX_DIR / kb_name / "faiss.index"
    if not index_path.exists():
        raise FileNotFoundError(
            f"Index not found for KB '{kb_name}': {index_path}"
        )
    return faiss.read_index(str(index_path))

# Sai: Generic exceptions
def load_index(kb_name: str):
    try:
        return faiss.read_index(str(INDEX_DIR / kb_name / "faiss.index"))
    except:
        raise Exception("Failed to load index")
```

### 7.4 Configuration

```python
# Đúng: Sử dụng RAGConfig
from core import get_config

config = get_config()
chunk_size = config.CHUNK_SIZE

# Sai: Hard-coded values
chunk_size = 512
```

### 7.5 Singleton Reset trong Tests

```python
# Luôn reset singletons trong tests
def setup_method(self):
    from core.config_values import RAGConfig
    from core.rag_context import RAGContext

    RAGConfig.reset()
    RAGContext.reset()
```

### 7.6 Frontend XSS Protection (Mới)

```javascript
// Đúng: Sử dụng DOMPurify cho user content
function displayContent(userContent) {
  const sanitized = DOMPurify.sanitize(userContent, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "li"],
    ALLOWED_ATTR: ["class"],
  });
  element.innerHTML = sanitized;
}

// Sai: innerHTML trực tiếp với user content
function displayContent(userContent) {
  element.innerHTML = userContent; // XSS vulnerability!
}
```

### 7.7 Debouncing User Input (Mới)

```javascript
// Đúng: Debounce search input
const debouncedSearch = debounce((query) => {
  performSearch(query);
}, 300);

searchInput.addEventListener("input", (e) => {
  debouncedSearch(e.target.value);
});

// Sai: Search on every keystroke
searchInput.addEventListener("input", (e) => {
  performSearch(e.target.value); // Too many requests!
});
```

### 7.8 LocalStorage Caching (Mới)

```javascript
// Sử dụng CacheManager cho API responses
const data = await CacheManager.fetch("/api/data", {}, 5 * 60 * 1000);

// Sử dụng SettingsManager cho user preferences
SettingsManager.set("theme", "dark");
const theme = SettingsManager.get("theme");
```

---

## 8. Troubleshooting

### 8.1 Common Issues

#### Import Errors

```python
# Lỗi: ModuleNotFoundError: No module named 'core'

# Giải pháp: Thêm project root vào PYTHONPATH
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
```

#### Singleton State Issues

```python
# Lỗi: Config values không đúng sau khi thay đổi .env

# Giải pháp: Reset singleton
from core.config_values import RAGConfig
RAGConfig.reset()
config = RAGConfig()  # Reload từ env
```

#### Memory Issues

```python
# Lỗi: Out of memory khi load models

# Giải pháp 1: Giảm context length
CTX_LEN=8192  # Thay vì 16384

# Giải pháp 2: Sử dụng model nhỏ hơn
# Giải pháp 3: Clear cache sau khi dùng
ctx.clear_all_caches()
```

### 8.2 Debug Checklist

1. **Check logs:** `debug/sessions/` và console output
2. **Verify config:** Print `get_config().__dict__`
3. **Check dependencies:** `ctx = get_rag_context(); print(ctx.hybrid_search)`
4. **Test isolation:** Reset singletons trước test
5. **Memory:** Monitor với `psutil` hoặc task manager

### 8.3 Getting Help

- Xem logs: `tail -f debug/sessions/*.json`
- Check API docs: `http://localhost:8686/docs`
- Run tests: `pytest -v --tb=long`

---

## Tài Liệu Liên Quan

- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc
- [MODULES.md](./MODULES.md) - Chi tiết các module
- [API_DOCS.md](./API_DOCS.md) - API documentation
