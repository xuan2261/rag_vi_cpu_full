# Đề Xuất Nâng Cấp Hệ Thống RAG

Tài liệu phân tích và đề xuất cải tiến cho hệ thống RAG tiếng Việt.

---

## Tổng Quan Phân Tích

| Metric | Giá trị | Đánh giá |
|--------|---------|----------|
| Tổng dòng code `index_and_run.py` | 1,350 | Tốt (đã giảm từ 4,300) |
| Số file Python | ~45+ files (33 trong `core/` + 14 trong `routes/`) | Tốt |
| Số `except Exception` | 231 occurrences | Cần cải thiện |
| Số async functions | 4 | Ít - cần tăng |
| Test coverage | ~500 tests, 20+ test files | Tốt |

---

## 1. Code Quality - Ưu Tiên Cao

### 1.1 Exception Handling Quá Rộng

**Vấn đề:** 231 lần sử dụng `except Exception` - bắt lỗi quá chung chung.

**File ảnh hưởng:**
- `index_and_run.py`: 16 occurrences
- `routes/system.py`: 22 occurrences
- (Lưu ý: `server_integration.py` và `enhanced_features.py` đã được chuyển sang `_archive/`, không còn active)

**Đề xuất:**
```python
# Hiện tại (không tốt)
try:
    result = load_model()
except Exception as e:
    logger.error(f"Error: {e}")

# Đề xuất (tốt hơn)
try:
    result = load_model()
except FileNotFoundError as e:
    logger.error(f"Model file not found: {e}")
    raise
except MemoryError as e:
    logger.error(f"Insufficient memory to load model: {e}")
    raise
except Exception as e:
    logger.error(f"Unexpected error loading model: {e}")
    raise
```

**Lợi ích:**
- Debug dễ hơn
- Xử lý lỗi phù hợp từng loại
- Không nuốt lỗi quan trọng

---

### 1.2 Thiếu Type Hints Đầy Đủ

**Vấn đề:** Nhiều function thiếu type hints cho parameters và return values.

**Đề xuất:**
```python
# Hiện tại
def hybrid_search(query, kb, top_k=10):
    ...

# Đề xuất
def hybrid_search(
    query: str,
    kb: str,
    top_k: int = 10,
    *,
    alpha: float = 0.7,
    session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    ...
```

**Tool hỗ trợ:**
- `mypy` - Static type checker
- `pyright` - Type checker nhanh hơn

---

### 1.3 Duplicate Code

**Vấn đề:** Có các file backup/copy không cần thiết.

**Trạng thái:** DA HOAN THANH (Phase 1 - Safe Cleanup)
- Cac file backup da duoc di chuyen sang `_archive/`
- `.gitignore` da duoc cap nhat de exclude `_archive/`

**Files da di chuyen:**
- `index_and_run_Save.py` → `_archive/`
- `index_and_run - Copy.py` → `_archive/`
- Cac file `system_prompt_vi_*.txt` versions cu
- Cac file CSV test data cu

---

## 2. Testing - Ưu Tiên Cao

### 2.1 Test Coverage Thấp

**Hiện tại:** ~500 tests, 20+ test files bao gồm:
- `test_compliance.py`, `test_config_values.py`, `test_rag_context.py`
- `test_search.py`, `test_context_dedup.py`, `test_role_rank.py`
- `test_ask_validation.py`, `test_streaming_final_render.py`
- `test_rag_accuracy_phase3.py`, `test_quality_fixes_r3.py`
- `test_code_review_fixes_phase{1,2,3}.py`

**Còn thiếu tests cho:**

| Module | Priority | Lý do |
|--------|----------|-------|
| `routes/ask.py` | Cao | Core functionality |
| `routes/knowledge_base.py` | Cao | Data management |
| `core/search.py` | Cao | Search algorithms |
| `core/text_processing.py` | Trung bình | Text utilities |
| `core/chunking.py` | Trung bình | Document processing |
| `analytics.py` | Thấp | Non-critical |

**Đề xuất thêm:**
```python
# tests/test_ask_endpoints.py
class TestAskEndpoints:
    def test_ask_success(self):
        """Test successful RAG query"""
        
    def test_ask_invalid_kb(self):
        """Test with non-existent KB"""
        
    def test_ask_streaming(self):
        """Test streaming response"""
        
    def test_ask_multi_hop(self):
        """Test multi-hop reasoning"""

# tests/test_search.py
class TestHybridSearch:
    def test_hybrid_search_basic(self):
        """Test basic hybrid search"""
        
    def test_hybrid_search_empty_results(self):
        """Test when no results found"""
        
    def test_rerank_passages(self):
        """Test reranking functionality"""
```

### 2.2 Integration Tests

**Đề xuất thêm:**
```python
# tests/test_integration.py
class TestEndToEndRAG:
    """Full pipeline integration tests"""
    
    def test_full_rag_pipeline(self):
        """Test: Query -> Search -> Rerank -> Generate"""
        
    def test_kb_build_and_query(self):
        """Test: Build KB -> Index -> Query"""
```

---

## 3. Performance - Ưu Tiên Trung Bình

### 3.1 Async/Await Usage

**Vấn đề:** Chỉ có 4 async functions, hầu hết endpoints là synchronous.

**Candidates cho async conversion:**
- `routes/ask.py` — main endpoint
- `core/model_loader.py` — model loading
- `core/async_search.py` — đã có async search (RAG Fusion)

**Đề xuất:**
```python
# Hiện tại - blocking
@router.post("/ask")
def api_ask(req: AskReq):
    results = hybrid_search(...)  # Blocking
    return generate_response(results)

# Đề xuất - non-blocking
@router.post("/ask")
async def api_ask(req: AskReq):
    results = await asyncio.to_thread(hybrid_search, ...)
    return await asyncio.to_thread(generate_response, results)
```

**Lợi ích:**
- Xử lý nhiều requests đồng thời
- Không block event loop
- Tăng throughput

### 3.2 Connection Pooling

**Đề xuất thêm cho future database integration:**
```python
# Nếu thêm database
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

engine = create_async_engine(
    "sqlite+aiosqlite:///analytics.db",
    pool_size=5,
    max_overflow=10
)
```

### 3.3 Caching Improvements

**Hiện tại:** LRU cache cho một số functions.

**Đề xuất thêm:**
```python
# Redis cache cho production
from functools import lru_cache
import hashlib

class QueryCache:
    """Cache for frequent queries"""
    
    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        self._cache = {}
        self._max_size = max_size
        self._ttl = ttl
    
    def get(self, query: str, kb: str) -> Optional[Dict]:
        key = self._make_key(query, kb)
        if key in self._cache:
            entry = self._cache[key]
            if time.time() - entry["timestamp"] < self._ttl:
                return entry["result"]
        return None
    
    def set(self, query: str, kb: str, result: Dict):
        key = self._make_key(query, kb)
        self._cache[key] = {
            "result": result,
            "timestamp": time.time()
        }
        self._evict_if_needed()
```

---

## 4. Security - Ưu Tiên Cao

### 4.1 Input Validation

**Đề xuất thêm validation:**
```python
from pydantic import BaseModel, Field, validator

class AskReq(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000)
    kb: str = Field(..., regex=r"^[a-zA-Z0-9_-]+$")
    top_k: int = Field(5, ge=1, le=50)
    
    @validator("question")
    def sanitize_question(cls, v):
        # Remove potential injection patterns
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty")
        return v
```

### 4.2 Rate Limiting

**Đề xuất:**
```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@router.post("/ask")
@limiter.limit("10/minute")
async def api_ask(request: Request, req: AskReq):
    ...
```

### 4.3 Authentication cho Dashboards

**Đề xuất:**
```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials

security = HTTPBasic()

def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    if not secrets.compare_digest(credentials.username, ADMIN_USER):
        raise HTTPException(status_code=401)
    if not secrets.compare_digest(credentials.password, ADMIN_PASS):
        raise HTTPException(status_code=401)
    return credentials.username

@router.get("/admin/dashboard")
def admin_dashboard(user: str = Depends(verify_admin)):
    ...
```

---

## 5. API Design - Ưu Tiên Trung Bình

### 5.1 Versioning

**Đề xuất:**
```python
# Thêm API versioning
from fastapi import APIRouter

v1_router = APIRouter(prefix="/api/v1")
v2_router = APIRouter(prefix="/api/v2")

# routes/v1/ask.py
@v1_router.post("/ask")
def ask_v1(req: AskReqV1):
    ...

# routes/v2/ask.py  
@v2_router.post("/ask")
def ask_v2(req: AskReqV2):
    ...
```

### 5.2 Pagination

**Đề xuất cho list endpoints:**
```python
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int

@router.get("/kb/list")
def list_kbs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> PaginatedResponse:
    ...
```

### 5.3 Consistent Error Responses

**Đề xuất:**
```python
class ErrorResponse(BaseModel):
    error: str
    error_code: str
    details: Optional[Dict] = None
    timestamp: datetime

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error=str(exc),
            error_code="INTERNAL_ERROR",
            timestamp=datetime.utcnow()
        ).dict()
    )
```

---

## 6. Documentation - Ưu Tiên Thấp

### 6.1 API Documentation

**Đề xuất:**
- Thêm docstrings cho tất cả endpoints
- Sử dụng FastAPI response models
- Thêm examples trong Pydantic models

```python
class AskReq(BaseModel):
    """Request model for RAG query"""
    
    question: str = Field(
        ...,
        description="The question to ask",
        example="Quy định về nghỉ phép năm?"
    )
    kb: str = Field(
        "default",
        description="Knowledge base name",
        example="noi_quy"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "question": "Quy định về nghỉ phép năm?",
                "kb": "noi_quy",
                "top_k": 5
            }
        }
```

### 6.2 Code Documentation

**Thiếu docstrings trong:**
- `core/search.py` - nhiều functions
- `core/context.py` - filter functions
- `routes/*.py` - endpoints

---

## 7. Infrastructure - Ưu Tiên Thấp

### 7.1 Docker Support

**Đề xuất thêm:**
```dockerfile
# Dockerfile
FROM python:3.10-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 8686

CMD ["python", "index_and_run.py"]
```

```yaml
# docker-compose.yml
version: '3.8'
services:
  rag:
    build: .
    ports:
      - "8686:8686"
    volumes:
      - ./data:/app/data
      - ./models:/app/models
    environment:
      - CTX_LEN=16384
```

### 7.2 Health Check Endpoint

**Đề xuất:**
```python
from routes.state import get_app_state

@router.get("/health")
def health_check():
    """Comprehensive health check"""
    state = get_app_state()
    checks = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "checks": {
            "llm_loaded": state.llm_loader() is not None,
            "emb_loaded": state.emb_loader() is not None,
            "kb_available": len(state.kb_manager.list_kbs()) > 0,
            "disk_space_ok": check_disk_space(),
            "memory_ok": check_memory()
        }
    }

    if not all(checks["checks"].values()):
        checks["status"] = "degraded"

    return checks
```

### 7.3 Metrics Endpoint (Prometheus)

**Đề xuất:**
```python
from prometheus_client import Counter, Histogram, generate_latest

QUERY_COUNT = Counter('rag_queries_total', 'Total RAG queries')
QUERY_LATENCY = Histogram('rag_query_latency_seconds', 'Query latency')

@router.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

---

## 8. Cleanup Tasks - Ưu Tiên Thấp

### 8.1 Files Cần Xóa

**Trạng thái:** DA HOAN THANH (Phase 1 - Safe Cleanup)

| File | Trang thai |
|------|------------|
| `index_and_run_Save.py` | Da chuyen sang `_archive/` |
| `index_and_run - Copy.py` | Da chuyen sang `_archive/` |
| `*.pyc`, `__pycache__` | Da co trong `.gitignore` |

> **Note:** Thu muc `_archive/` chua cac file backup/obsolete, duoc exclude khoi Git.

### 8.2 Consolidate Configs

**Hiện tại:** Nhiều nơi config
- `.env`
- `app_config.json`
- `rag_log_config.json`
- Environment variables

**Đề xuất:** Sử dụng `RAGConfig` singleton cho tất cả.

---

### Roadmap Đề Xuất

### Phase 1 - Critical (1-2 tuần)
- [x] Safe cleanup: di chuyển file backup/obsolete sang `_archive/`
- [ ] Cải thiện exception handling (specific exceptions)
- [ ] Thêm tests cho `routes/ask.py`
- [ ] Thêm tests cho `core/search.py`
- [ ] Input validation cho API endpoints

### Phase 2 - Important (2-4 tuần)
- [ ] Thêm rate limiting
- [ ] Thêm authentication cho admin
- [ ] API versioning
- [ ] Pagination cho list endpoints

### Phase 3 - Nice to Have (1-2 tháng)
- [ ] Docker support
- [ ] Prometheus metrics
- [ ] Full async conversion
- [ ] Query caching layer

### Phase 4 - Future
- [ ] Database integration (SQLite/PostgreSQL)
- [ ] WebSocket for real-time updates
- [ ] Multi-user support
- [ ] A/B testing framework

---

## Tóm Tắt Ưu Tiên

| Hạng mục | Độ ưu tiên | Effort | Impact |
|----------|-----------|--------|--------|
| Exception handling | Cao | Thấp | Cao |
| Thêm tests | Cao | Trung bình | Cao |
| Input validation | Cao | Thấp | Cao |
| Rate limiting | Cao | Thấp | Trung bình |
| Async conversion | Trung bình | Cao | Trung bình |
| API versioning | Trung bình | Trung bình | Trung bình |
| Docker support | Thấp | Thấp | Thấp |
| Prometheus metrics | Thấp | Thấp | Thấp |

---

## Tài Liệu Liên Quan

- [system-architecture.md](./system-architecture.md) - Kiến trúc hệ thống
- [MODULES.md](./MODULES.md) - Chi tiết các module
- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Hướng dẫn phát triển
