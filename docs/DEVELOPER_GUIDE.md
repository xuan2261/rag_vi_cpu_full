# Hướng Dẫn Phát Triển

Tài liệu hướng dẫn cho developers làm việc với hệ thống RAG tiếng Việt.

---

## Mục Lục

1. [Thiết Lập Môi Trường](#1-thiết-lập-môi-trường)
2. [Cấu Trúc Code](#2-cấu-trúc-code)
3. [Thêm Module Mới](#3-thêm-module-mới)
4. [Thêm API Endpoint](#4-thêm-api-endpoint)
5. [Viết Tests](#5-viết-tests)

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
# LLM Configuration
CTX_LEN=16384
MAX_TOKENS=2048
TEMPERATURE=0.3
TOP_P=0.9

# Processing
CHUNK_SIZE=512
TOP_K_DEFAULT=5
HYBRID_POOL=100

# Server
HOST=0.0.0.0
PORT=8000
# PORT=8686  # override phổ biến trong môi trường nội bộ
```

> Các biến `DATA_DIR`, `INDEX_DIR`, `CHUNK_OVERLAP` không phải env vars của `RAGConfig` — đường dẫn nội bộ hard-code theo project root. Xem [config-parameters-reference.md](./config-parameters-reference.md) để biết danh sách đầy đủ.

### 1.4 Chạy Development Server

```bash
# Chạy server
python index_and_run.py

# Chạy với auto-reload (development)
uvicorn index_and_run:app --reload --host 0.0.0.0 --port 8686

# Build index cho knowledge base
python index_and_run.py --build-index --kb noi_quy
```

### 1.5 Docker Deployment

```bash
# Build Docker image
docker build -t rag-vi-cpu .

# Chạy container (PORT mặc định 8000, override qua env)
docker run -d -p 8000:8000 \
    -v ./data:/app/data \
    -v ./models:/app/models \
    rag-vi-cpu

# Với monitoring (Prometheus + Grafana)
docker-compose --profile monitoring up -d
```

---

## 2. Cấu Trúc Code

### 2.1 Tổng Quan

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point - KHÔNG thêm logic mới ở đây
├── Dockerfile            # Docker build file
├── docker-compose.yml    # Docker compose config
├── core/                 # Business logic - Thêm logic mới ở đây
├── routes/               # API endpoints - Thêm endpoints ở đây
├── tests/                # Unit tests
└── docs/                 # Documentation
```

### 2.2 Nguyên Tắc Phân Chia

| Layer | Chức năng | Ví dụ |
| ------------------ | -------------------------------- | ------------------------- |
| `index_and_run.py` | Orchestration, khởi tạo | Load models, start server |
| `core/` | Business logic, algorithms | Search, text processing |
| `routes/` | HTTP endpoints, request handling | /ask, /kb/list |
| `tests/` | Unit và integration tests | test_search.py |

### 2.3 Import Convention

```python
# Core modules — dùng đường dẫn trực tiếp
from core.config_values import RAGConfig
from core.rag_context import get_rag_context
from core.search import hybrid_search, multi_hop_context
from core.text_processing import normalize_text
from core.responses import success_response, paginate, APIError
from core.health import get_metrics, HealthChecker

# Routes
from routes.state import get_app_state
```

> `get_config` không được export từ `core/__init__.py`. Dùng `from core.config_values import RAGConfig` thay thế.

---

## 3. Thêm Module Mới

> **Lưu ý:** Core modules có state đáng kể nên đăng ký qua `routes/state.py` `AppState` thay vì dùng module-level globals. Điều này đảm bảo dependency injection nhất quán và dễ test (reset singleton).

### 3.1 Thêm Function vào Core

**Bước 1:** Tạo hoặc sửa file trong `core/`

```python
# core/my_feature.py

from typing import List, Dict, Optional, Callable

def my_new_function(
    param1: str,
    param2: int,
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

```python
# core/rag_context.py

class RAGContext:
    @property
    def my_new_function(self) -> Optional[Callable]:
        return self._my_new_function

    @my_new_function.setter
    def my_new_function(self, fn: Callable):
        self._my_new_function = fn

def init_rag_context(
    my_new_function_fn: Optional[Callable] = None,
) -> RAGContext:
    ctx = get_rag_context()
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
    state = get_app_state()
    result = state.some_function(req.field1)
    return MyResponse(result=result, metadata={"processed": True})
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
    return {"result": "processed"}
```

**Bước 2:** Export trong `routes/__init__.py`

```python
# routes/__init__.py

from .my_route import router as my_feature_router

__all__ = ["my_feature_router"]
```

**Bước 3:** Include trong `index_and_run.py`

```python
# index_and_run.py

from routes import my_feature_router
app.include_router(my_feature_router)
```

### 4.3 Sử dụng Standard Response Format

```python
from core.responses import (
    success_response,
    paginate,
    APIError,
    ErrorCode
)

@router.get("/items/{id}")
async def get_item(id: str):
    item = find_item(id)
    if not item:
        raise APIError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message=f"Item '{id}' not found"
        )
    return success_response(item)
```

---

## 5. Viết Tests

### 5.1 Cấu Trúc Test

```
tests/
├── __init__.py
├── conftest.py
├── test_config_values.py
├── test_rag_context.py
├── test_search.py
├── test_context_dedup.py
├── test_ask_validation.py
├── test_compliance.py
├── test_role_rank.py
├── test_streaming_final_render.py
├── test_rag_accuracy_phase3.py
├── test_quality_fixes_r3.py
├── test_code_review_fixes_phase1.py
├── test_code_review_fixes_phase2.py
├── test_code_review_fixes_phase3.py
└── test_api.py  # integration tests
```

> ~500 tests tổng cộng. Chạy `pytest tests/ -v` để xem đầy đủ.

### 5.2 Viết Unit Test

```python
# tests/test_my_feature.py

import pytest
from unittest.mock import Mock, patch

class TestMyFeature:
    def setup_method(self):
        from core.config_values import RAGConfig
        RAGConfig.reset()

    def test_basic_functionality(self):
        from core.my_feature import my_new_function
        result = my_new_function("input", 10)
        assert result is not None
        assert isinstance(result, list)

    def test_with_mocked_dependency(self):
        from core.my_feature import my_new_function
        mock_fn = Mock(return_value="mocked")
        result = my_new_function("input", 10, external_fn=mock_fn)
        mock_fn.assert_called_once()

    def test_error_handling(self):
        from core.my_feature import my_new_function
        with pytest.raises(ValueError):
            my_new_function("", -1)
```

### 5.3 Viết Integration Test

```python
# tests/test_api.py

import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def client():
    from index_and_run import app
    return TestClient(app)

class TestAskEndpoint:
    def test_ask_success(self, client):
        response = client.post("/ask", json={
            "question": "Test question",
            "kb": "test_kb"
        })
        assert response.status_code == 200
        assert "answer" in response.json()

    def test_ask_invalid_kb(self, client):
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

## Tài Liệu Liên Quan

- [DEVELOPER_GUIDE-advanced.md](./DEVELOPER_GUIDE-advanced.md) - Debug, logging, best practices, troubleshooting