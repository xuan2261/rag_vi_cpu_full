# Kiến Trúc Hệ Thống RAG Tiếng Việt

## Tổng Quan

Hệ thống RAG (Retrieval-Augmented Generation) tiếng Việt được thiết kế để chạy hoàn toàn trên CPU, phục vụ tra cứu và hỏi đáp dựa trên cơ sở tri thức nội bộ.

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (static/)                        │
│                    HTML/CSS/JavaScript UI                        │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Application                          │
│                     (index_and_run.py)                          │
├─────────────────────────────────────────────────────────────────┤
│  routes/           │  Các API endpoints                         │
│  ├── ask.py        │  /ask, /ask/stream - Hỏi đáp RAG          │
│  ├── api_v1.py     │  /api/v1/* - Versioned API endpoints      │
│  ├── knowledge_base│  /kbs/* - Quản lý knowledge base          │
│  ├── models.py     │  /models/* - Quản lý models               │
│  ├── system.py     │  /system/* - Thông tin hệ thống           │
│  └── debug.py      │  /debug/* - Debug và tracing              │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Core Engine (core/)                       │
├─────────────────────────────────────────────────────────────────┤
│  config_values.py  │  RAGConfig - Cấu hình singleton            │
│  rag_context.py    │  RAGContext - Dependency Injection         │
│  search.py         │  Hybrid Search, Multi-hop, Reranking       │
│  text_processing.py│  Xử lý văn bản tiếng Việt                  │
│  chunking.py       │  Chia nhỏ văn bản                          │
│  query.py          │  Xử lý và mở rộng truy vấn                 │
│  responses.py      │  Standard API responses & error handling   │
│  health.py         │  Health checks & Prometheus metrics        │
│  async_utils.py    │  Async/await utilities                     │
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
┌──────────────────────────┐   ┌──────────────────────────┐
│      Models (models/)     │   │     Index (index/)       │
├──────────────────────────┤   ├──────────────────────────┤
│  LLM (GGUF format)       │   │  FAISS vector indices    │
│  Embedding models        │   │  BM25 keyword indices    │
│  Reranker models         │   │  Metadata JSON files     │
└──────────────────────────┘   └──────────────────────────┘
```

---

## Các Thành Phần Chính

### 1. Entry Point: `index_and_run.py`

File chính khởi tạo và điều phối toàn bộ hệ thống:

```python
# Luồng khởi tạo
1. Load environment variables (.env)
2. Initialize RAGConfig singleton
3. Initialize logging (rag_logger, rag_debugger)
4. Load models (LLM, Embedding, Reranker)
5. Initialize AppState with dependencies
6. Mount static files and routers
7. Start FastAPI server
```

**Chức năng:**
- Orchestration: Kết nối các module
- CLI: Hỗ trợ `--build-index` để build indices
- Server: Chạy Uvicorn server

### 2. Core Engine (`core/`)

#### 2.1 `config_values.py` - RAGConfig

Singleton class quản lý cấu hình từ environment:

```python
from core import get_config

config = get_config()
print(config.CTX_LEN)           # 16384
print(config.LLM_MODELS_DIR)    # Path to LLM models
print(config.CHUNK_SIZE)        # 512
```

**Các nhóm cấu hình:**
| Nhóm | Biến | Mô tả |
|------|------|-------|
| Directories | `ROOT_PATH`, `DATA_DIR`, `INDEX_DIR` | Đường dẫn thư mục |
| Models | `LLM_MODELS_DIR`, `EMBEDDING_MODELS_DIR` | Thư mục models |
| LLM | `CTX_LEN`, `MAX_TOKENS`, `TEMPERATURE` | Cấu hình LLM |
| Processing | `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K` | Xử lý văn bản |
| Server | `HOST`, `PORT` | Cấu hình server |
| Hybrid Search | `HYBRID_ALPHA`, `BM25_BOOST`, `HYBRID_POOL` | Cấu hình hybrid search |
| Cache | `CACHE_ENABLED`, `CACHE_SEMANTIC_THRESHOLD`, `CACHE_TTL_SECONDS` | Cấu hình cache |
| Context | `MAX_CONTEXT_TOKENS` | Giới hạn context tokens |

**Hybrid Search Defaults (v2.3.0 - Optimized for Vietnamese Legal Docs):**
| Config | Value | Description |
|--------|-------|-------------|
| `HYBRID_ALPHA` | 0.75 | Balance semantic (75%) vs keyword (25%), validated [0,1] |
| `BM25_BOOST` | 1.0 | Full keyword matching boost |
| `HYBRID_POOL` | 40 | Candidate pool size before reranking |
| `CACHE_SEMANTIC_THRESHOLD` | 0.88 | Similarity threshold for cache hits |
| `MAX_CONTEXT_TOKENS` | 6144 | Max tokens in context window |

#### 2.2 `rag_context.py` - RAGContext

Dependency Injection container cho toàn bộ dependencies:

```python
from core import get_rag_context

ctx = get_rag_context()

# Model loaders
ctx.llm_loader()        # Load LLM model
ctx.emb_loader()        # Load Embedding model

# Search functions
ctx.hybrid_search(...)  # Tìm kiếm hybrid
ctx.rerank_passages(...) # Rerank kết quả

# Loggers
ctx.rag_logger.info("...") 
ctx.rag_debugger.log_step(...)
```

**Các dependency chính:**

| Category | Properties | Mô tả |
|----------|------------|-------|
| Loaders | `llm_loader`, `emb_loader`, `index_loader`, `reranker_loader` | Load models |
| Managers | `kb_manager`, `app_config` | Quản lý KB và config |
| Loggers | `rag_logger`, `rag_debugger`, `model_tracker` | Logging |
| Search | `hybrid_search`, `rerank_passages`, `multi_hop_context` | Tìm kiếm |
| Text | `format_context`, `filter_context`, `normalize_text` | Xử lý text |

#### 2.3 `search.py` - Search Functions

Các hàm tìm kiếm core:

```python
from core.search import (
    hybrid_search,
    multi_hop_context,
    reorder_context,
    format_context_with_token_limit
)
```

**Hybrid Search Flow:**
```
Query → [FAISS Search] → Top-N vectors
      → [BM25 Search]  → Top-N keywords
      → [Score Fusion] → Combined results
      → [Reranking]    → Final ranked results
```

**Multi-hop Context:**
```
Complex Query → [Decompose] → Sub-queries
             → [Search Each] → Partial results
             → [Merge & Dedupe] → Final context
```

#### 2.4 `text_processing.py` - Text Utilities

Xử lý văn bản tiếng Việt:

```python
from core.text_processing import (
    normalize_text,      # Chuẩn hóa Unicode
    tokenize_vi,         # Tokenize tiếng Việt
    clean_response_text  # Làm sạch response
)
```

#### 2.5 `responses.py` - Standard API Responses (Mới)

Chuẩn hóa response format và error handling:

```python
from core.responses import (
    success_response,    # Tạo response thành công
    error_response,      # Tạo response lỗi
    paginate,            # Pagination helper
    APIError,            # Custom exception
    ErrorCode,           # Mã lỗi chuẩn
)

# Ví dụ sử dụng
return success_response({"items": items})
return paginate(items, page=1, page_size=20)
raise APIError(404, ErrorCode.NOT_FOUND, "Resource not found")
```

**Response format chuẩn:**
```json
{
    "success": true,
    "data": {...},
    "error": null,
    "timestamp": "2024-01-01T00:00:00",
    "request_id": "optional-id"
}
```

**Pagination format:**
```json
{
    "success": true,
    "data": [...],
    "pagination": {
        "page": 1,
        "page_size": 20,
        "total_items": 100,
        "total_pages": 5,
        "has_next": true,
        "has_prev": false
    }
}
```

#### 2.6 `health.py` - Health Checks & Metrics (Mới)

Health monitoring và Prometheus metrics:

```python
from core.health import (
    HealthChecker,       # Component health checker
    PrometheusMetrics,   # Metrics collector
    get_metrics,         # Global metrics instance
    get_system_info,     # System information
    track_request_time,  # Timing decorator
)

# Health check
checker = HealthChecker(version="2.0")
result = checker.full_health_check(component_checks)

# Metrics
metrics = get_metrics()
metrics.inc_counter("rag_requests_total")
metrics.observe_histogram("rag_latency_seconds", 0.5)
```

#### 2.7 `async_utils.py` - Async Utilities (Mới)

Utilities cho async/await patterns:

```python
from core.async_utils import (
    run_in_thread,       # Run sync function in thread pool
    async_wrap,          # Decorator to wrap sync functions
    gather_with_limit,   # Concurrent execution with limit
    AsyncBatchProcessor, # Batch processing
    AsyncRetry,          # Retry decorator
    timeout_wrapper,     # Timeout wrapper
)

# Run CPU-bound operation without blocking event loop
result = await run_in_thread(expensive_computation, arg1, arg2)

# Retry flaky operations
@AsyncRetry(max_attempts=3, delay=1.0)
async def flaky_operation():
    ...
```

### 3. Routes Layer (`routes/`)

#### 3.1 `state.py` - AppState

Singleton bridge giữa `index_and_run.py` và routes:

```python
from routes.state import get_app_state

state = get_app_state()
result = state.hybrid_search(query, kb_name, ...)
```

#### 3.2 `ask.py` - Main RAG Endpoints

```python
POST /ask          # Synchronous RAG query
POST /ask/stream   # Streaming RAG query
```

**Request format:**
```json
{
    "question": "Câu hỏi của bạn?",
    "kb": "knowledge_base_name",
    "session_id": "optional-session-id",
    "stream": true
}
```

#### 3.3 `api_v1.py` - Versioned API (Mới)

API versioned với prefix `/api/v1/`:

```python
GET  /api/v1/health           # Full health check
GET  /api/v1/health/live      # Kubernetes liveness probe
GET  /api/v1/health/ready     # Kubernetes readiness probe
GET  /api/v1/status           # System status
GET  /api/v1/metrics          # Prometheus metrics (text format)
GET  /api/v1/metrics/json     # Metrics JSON format
GET  /api/v1/knowledge-bases  # List KBs with pagination
GET  /api/v1/knowledge-bases/{kb_name}  # KB details
GET  /api/v1/knowledge-bases/{kb_name}/documents  # Documents with pagination
GET  /api/v1/info             # API info and capabilities
```

**Health check response:**
```json
{
    "success": true,
    "data": {
        "status": "healthy",
        "timestamp": "2024-01-01T00:00:00",
        "version": "2.0",
        "uptime_seconds": 3600,
        "components": {
            "llm": {"name": "llm", "status": "healthy", "latency_ms": 1.2},
            "embedding": {"name": "embedding", "status": "healthy"},
            "kb_manager": {"name": "kb_manager", "status": "healthy"},
            "storage": {"name": "storage", "status": "healthy"}
        },
        "system": {
            "cpu": {"count": 8, "percent": 25.0},
            "memory": {"total_gb": 16, "available_gb": 8, "used_percent": 50}
        }
    }
}
```

#### 3.4 `analytics.py` - Analytics Endpoints (Mới)

Cung cấp dữ liệu thống kê cho frontend dashboard:

```python
GET  /api/analytics/overview       # Tổng quan thống kê
GET  /api/analytics/timeseries     # Query theo thời gian
GET  /api/analytics/response-time  # Phân bổ thời gian phản hồi
GET  /api/analytics/kb-stats       # Thống kê theo KB
GET  /api/analytics/popular-words  # Từ khóa phổ biến
GET  /api/analytics/recent         # Queries gần đây
```

**Ví dụ response `/api/analytics/overview`:**
```json
{
    "ok": true,
    "stats": {
        "total_queries": 150,
        "avg_response_time": 2.5,
        "queries_today": 25,
        "avg_sources": 4.2
    }
}
```

#### 3.5 Các routes khác

| Route | Endpoints | Chức năng |
|-------|-----------|-----------|
| `knowledge_base.py` | `/kbs`, `/kbs/{name}`, `/build-index` | Quản lý KB |
| `models.py` | `/models/list`, `/models/load` | Quản lý models |
| `system.py` | `/config`, `/system/status` | System info |
| `debug.py` | `/debug/sessions`, `/debug/trace` | Debug tools |
| `analytics.py` | `/api/analytics/*` | Analytics data (NEW) |

---

## Luồng Xử Lý Query

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│  /ask    │────▶│  Search  │────▶│  LLM     │
│  Request │     │  Route   │     │  Engine  │     │  Generate│
└──────────┘     └──────────┘     └──────────┘     └──────────┘
                      │                │                │
                      ▼                ▼                ▼
                 ┌─────────┐     ┌─────────┐     ┌─────────┐
                 │ Validate│     │ Hybrid  │     │ Format  │
                 │ Request │     │ Search  │     │ Response│
                 └─────────┘     └─────────┘     └─────────┘
                                      │
                                      ▼
                                ┌─────────┐
                                │ Rerank  │
                                │ Results │
                                └─────────┘
```

### Chi tiết từng bước:

1. **Request Validation**: Kiểm tra câu hỏi, KB, session (với Pydantic validators)
2. **Query Processing**: Normalize, detect intent, expand query
3. **Hybrid Search**: FAISS + BM25 fusion search
4. **Reranking**: Cross-encoder rerank top results
5. **Context Formatting**: Format passages với token limit
6. **LLM Generation**: Generate answer với context
7. **Response Cleaning**: Clean và validate response

---

## Design Patterns

### 1. Singleton Pattern

Đảm bảo một instance duy nhất cho configuration và context:

```python
class RAGConfig:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
```

### 2. Dependency Injection

Inject dependencies thay vì hard-code:

```python
def multi_hop_context(
    q: str,
    hybrid_search_fn: Callable,  # Injected
    rerank_fn: Callable,         # Injected
    ...
):
    results = hybrid_search_fn(q, ...)
    return rerank_fn(results, ...)
```

### 3. Factory Pattern

Lazy loading cho models:

```python
@property
def llm(self):
    if self._llm is None:
        self._llm = self._llm_loader()
    return self._llm
```

### 4. Standard Response Pattern (Mới)

Consistent response format:

```python
from core.responses import success_response, error_response

@router.get("/items")
def get_items():
    try:
        items = fetch_items()
        return success_response(items)
    except Exception as e:
        return error_response(ErrorCode.INTERNAL_ERROR, str(e))
```

---

## Docker Deployment (Mới)

Hệ thống hỗ trợ containerization với Docker:

### Dockerfile

```dockerfile
# Multi-stage build
FROM python:3.11-slim as builder
# ... build stage

FROM python:3.11-slim as production
# ... production stage with non-root user
```

### Docker Compose

```yaml
services:
  rag-app:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./models:/app/models

  # Optional monitoring
  prometheus:
    image: prom/prometheus
    profiles: ["monitoring"]

  grafana:
    image: grafana/grafana
    profiles: ["monitoring"]
```

**Chạy ứng dụng:**
```bash
# Chỉ app
docker-compose up -d

# Với monitoring
docker-compose --profile monitoring up -d
```

---

## Cấu Trúc Thư Mục

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point chính
├── .env                  # Environment variables
├── app_config.json       # Runtime configuration
├── Dockerfile            # Docker build file
├── docker-compose.yml    # Docker compose config
│
├── core/                 # Core engine
│   ├── __init__.py       # Exports
│   ├── config_values.py  # RAGConfig singleton
│   ├── rag_context.py    # DI container
│   ├── search.py         # Search algorithms
│   ├── text_processing.py# Text utilities
│   ├── chunking.py       # Document chunking
│   ├── query.py          # Query processing
│   ├── responses.py      # Standard API responses (NEW)
│   ├── health.py         # Health & metrics (NEW)
│   └── async_utils.py    # Async utilities (NEW)
│
├── routes/               # API routes
│   ├── __init__.py       # Router exports
│   ├── state.py          # AppState singleton
│   ├── ask.py            # /ask endpoints
│   ├── api_v1.py         # /api/v1/* versioned API (NEW)
│   ├── knowledge_base.py # /kbs endpoints
│   ├── models.py         # /models endpoints
│   ├── system.py         # /system endpoints
│   └── debug.py          # /debug endpoints
│
├── docker/               # Docker configs (NEW)
│   └── prometheus.yml    # Prometheus scrape config
│
├── models/               # Model storage
│   ├── llm/              # GGUF models
│   ├── embedding/        # Sentence transformers
│   └── reranker/         # Cross-encoder models
│
├── data/                 # Knowledge base sources
│   └── {kb_name}/        # Documents per KB
│
├── index/                # Search indices
│   └── {kb_name}/        # Indices per KB
│       ├── faiss.index   # Vector index
│       ├── bm25.pkl      # BM25 index
│       └── metadata.json # Document metadata
│
├── static/               # Frontend assets
│   ├── index.html        # Main UI
│   ├── analytics.html    # Analytics dashboard
│   ├── libs/             # Offline libraries (NEW)
│   │   ├── chart.min.js  # Chart.js
│   │   ├── marked.min.js # Markdown parser
│   │   └── purify.min.js # DOMPurify XSS protection
│   └── assets/           # CSS, JS, images
│
├── tests/                # Test suite
│   ├── test_config_values.py
│   ├── test_rag_context.py
│   ├── test_ask_validation.py  # (NEW)
│   ├── test_search.py          # (NEW)
│   └── ...
│
└── debug/                # Debug logs
    └── sessions/         # RAG session traces
```

---

## API Endpoints Summary

### Legacy Endpoints (backward compatible)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| POST | `/ask` | RAG query (sync) |
| POST | `/ask/stream` | RAG query (streaming) |
| GET | `/kbs` | List knowledge bases |
| POST | `/kbs` | Create KB |
| DELETE | `/kbs/{name}` | Delete KB |
| POST | `/build-index` | Build index |
| GET | `/config` | Get config |
| GET | `/system/status` | System status |

### API v1 Endpoints (Mới - với pagination & standard responses)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/v1/health` | Full health check |
| GET | `/api/v1/health/live` | Liveness probe |
| GET | `/api/v1/health/ready` | Readiness probe |
| GET | `/api/v1/status` | System status |
| GET | `/api/v1/metrics` | Prometheus metrics |
| GET | `/api/v1/metrics/json` | Metrics (JSON) |
| GET | `/api/v1/knowledge-bases` | List KBs (paginated) |
| GET | `/api/v1/knowledge-bases/{name}` | KB details |
| GET | `/api/v1/knowledge-bases/{name}/documents` | Documents (paginated) |
| GET | `/api/v1/dashboard/summary` | Dashboard summary (NEW) |
| GET | `/api/v1/info` | API info |

### Analytics Endpoints (Mới)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/analytics/overview` | Thống kê tổng quan |
| GET | `/api/analytics/timeseries` | Query theo thời gian |
| GET | `/api/analytics/response-time` | Phân bổ response time |
| GET | `/api/analytics/kb-stats` | Thống kê theo KB |
| GET | `/api/analytics/popular-words` | Từ khóa phổ biến |
| GET | `/api/analytics/recent` | Queries gần đây |

---

## Tài Liệu Liên Quan

- [MODULES.md](./MODULES.md) - Chi tiết từng module
- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Hướng dẫn phát triển
- [API_DOCS.md](./API_DOCS.md) - API documentation
- [UPGRADE_RECOMMENDATIONS.md](./UPGRADE_RECOMMENDATIONS.md) - Đề xuất nâng cấp
