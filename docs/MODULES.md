# Chi Tiết Các Module

Tài liệu mô tả chi tiết từng module trong hệ thống RAG tiếng Việt.

---

## Mục Lục

1. [Core Modules](#1-core-modules)
   - [config_values.py](#11-config_valuespy---ragconfig)
   - [rag_context.py](#12-rag_contextpy---ragcontext)
   - [search.py](#13-searchpy---search-engine)
   - [text_processing.py](#14-text_processingpy---text-utilities)
   - [chunking.py](#15-chunkingpy---document-chunking)
   - [query.py](#16-querypy---query-processing)
   - [responses.py](#17-responsespy---api-responses-mới)
   - [health.py](#18-healthpy---health--metrics-mới)
   - [async_utils.py](#19-async_utilspy---async-utilities-mới)
   - [prompt_manager.py](#110-prompt_managerpy---prompt-templates-mới)
2. [Routes Modules](#2-routes-modules)
   - [state.py](#21-statepy---appstate)
   - [ask.py](#22-askpy---rag-endpoints)
   - [api_v1.py](#23-api_v1py---versioned-api-mới)
   - [analytics.py](#24-analyticspy---analytics-endpoints-mới)
3. [Các Module Hỗ Trợ](#3-các-module-hỗ-trợ)

---

## 1. Core Modules

### 1.1 `config_values.py` - RAGConfig

**Mục đích:** Quản lý tập trung cấu hình hệ thống từ environment variables.

**Pattern:** Singleton

#### Classes

```python
class RAGConfig:
    """
    Singleton class chứa toàn bộ configuration.
    Load từ .env file và environment variables.
    """
```

#### Cách sử dụng

```python
from core.config_values import get_config

# Lấy instance (singleton)
config = get_config()

# Truy cập cấu hình
print(config.ROOT_PATH)      # Path: thư mục gốc project
print(config.CTX_LEN)        # int: context length (default: 16384)
print(config.CHUNK_SIZE)     # int: kích thước chunk (default: 512)
```

#### Danh sách Configuration

| Biến | Type | Default | Mô tả |
|------|------|---------|-------|
| **Directories** ||||
| `ROOT_PATH` | Path | Auto-detect | Thư mục gốc project |
| `DATA_DIR` | Path | `{ROOT}/data` | Thư mục chứa documents |
| `INDEX_DIR` | Path | `{ROOT}/index` | Thư mục chứa indices |
| `LLM_MODELS_DIR` | Path | `{ROOT}/models/llm` | Thư mục LLM models |
| `EMBEDDING_MODELS_DIR` | Path | `{ROOT}/models/embedding` | Thư mục embedding models |
| **LLM Config** ||||
| `CTX_LEN` | int | 16384 | Context window size |
| `MAX_TOKENS` | int | 2048 | Max tokens để generate |
| `TEMPERATURE` | float | 0.3 | Sampling temperature |
| `TOP_P` | float | 0.9 | Top-p sampling |
| `TOP_K_SAMPLING` | int | 40 | Top-k sampling |
| **Processing** ||||
| `CHUNK_SIZE` | int | 512 | Kích thước chunk |
| `CHUNK_OVERLAP` | int | 50 | Overlap giữa chunks |
| `TOP_K` | int | 5 | Số kết quả trả về |
| `HYBRID_POOL` | int | 100 | Pool size cho hybrid search |
| **Server** ||||
| `HOST` | str | "0.0.0.0" | Server host |
| `PORT` | int | 8686 | Server port |

#### Reset Config (cho testing)

```python
from core.config_values import RAGConfig

# Reset singleton để reload config
RAGConfig.reset()

# Tạo config mới với root path khác
config = RAGConfig(root_path=Path("/custom/path"))
```

---

### 1.2 `rag_context.py` - RAGContext

**Mục đích:** Dependency Injection container - quản lý tất cả dependencies của hệ thống.

**Pattern:** Singleton + Dependency Injection

#### Classes

```python
class RAGContext:
    """
    Central dependency injection container.
    Thread-safe singleton với lazy loading.
    """
```

#### Cách sử dụng

```python
from core.rag_context import get_rag_context, init_rag_context

# Khởi tạo với dependencies (thường trong index_and_run.py)
ctx = init_rag_context(
    llm_loader=lambda: load_llm_model(),
    emb_loader=lambda: load_embedding_model(),
    hybrid_search_fn=hybrid_search,
    rerank_fn=rerank_passages,
    rag_logger=logger,
    ...
)

# Sử dụng trong các module khác
ctx = get_rag_context()

# Truy cập models (lazy loaded)
llm = ctx.llm           # Load LLM model nếu chưa có
emb = ctx.emb           # Load embedding model nếu chưa có

# Sử dụng search functions
results = ctx.hybrid_search(query, kb_name, top_k=10)
reranked = ctx.rerank_passages(query, results)

# Logging
ctx.rag_logger.info("Processing query...")
ctx.rag_debugger.log_step("search", {"query": query})
```

#### Properties và Setters

| Category | Property | Type | Mô tả |
|----------|----------|------|-------|
| **Loaders** ||||
| | `llm_loader` | Callable | Function load LLM model |
| | `emb_loader` | Callable | Function load embedding model |
| | `index_loader` | Callable | Function load FAISS index |
| | `reranker_loader` | Callable | Function load reranker |
| **Models** (lazy loaded) ||||
| | `llm` | Any | LLM model instance |
| | `emb` | Any | Embedding model instance |
| | `index` | Any | FAISS index instance |
| | `reranker` | Any | Reranker model instance |
| **Managers** ||||
| | `kb_manager` | Any | Knowledge base manager |
| | `app_config` | Any | Application config manager |
| **Loggers** ||||
| | `rag_logger` | Logger | Main RAG logger |
| | `rag_debugger` | Any | Debug/trace logger |
| | `model_tracker` | Any | Model usage tracker |
| **Functions** ||||
| | `hybrid_search` | Callable | Hybrid search function |
| | `rerank_passages` | Callable | Rerank function |
| | `multi_hop_context` | Callable | Multi-hop search |
| | `format_context` | Callable | Format context function |
| | `filter_context` | Callable | Filter context function |
| | `normalize_text` | Callable | Text normalization |
| | `clean_response` | Callable | Response cleaning |

#### Cache Management

```python
ctx = get_rag_context()

# Xóa cache của một model
ctx.clear_llm_cache()
ctx.clear_emb_cache()
ctx.clear_index_cache()
ctx.clear_reranker_cache()

# Xóa toàn bộ cache
ctx.clear_all_caches()

# Reset hoàn toàn (singleton mới)
RAGContext.reset()
```

---

### 1.3 `search.py` - Search Engine

**Mục đích:** Các thuật toán tìm kiếm core của hệ thống.

#### Functions

##### `hybrid_search`

Kết hợp FAISS vector search và BM25 keyword search:

```python
from core.search import hybrid_search

results = hybrid_search(
    query="Quy định về nghỉ phép năm?",
    kb_name="noi_quy",
    emb_model=embedding_model,
    index=faiss_index,
    bm25=bm25_index,
    metadata=doc_metadata,
    top_k=10,
    hybrid_pool=100,
    alpha=0.7,  # Weight cho vector search
    session_id="session-123"
)

# Returns: List[Dict] với các trường:
# - content: str - Nội dung passage
# - score: float - Điểm kết hợp
# - source: str - Nguồn document
# - chunk_id: int - ID của chunk
```

##### `multi_hop_context`

Xử lý câu hỏi phức tạp bằng cách phân tách thành sub-queries:

```python
from core.search import multi_hop_context

results = multi_hop_context(
    q="So sánh quy định nghỉ phép của sĩ quan và hạ sĩ quan",
    kb="noi_quy",
    emb_model=emb,
    llm=llm,
    load_index_fn=load_index,
    decompose_query_fn=decompose_query,
    hybrid_search_fn=hybrid_search,
    rerank_passages_fn=rerank_passages,
    top_k=5
)
```

**Luồng xử lý:**
```
Query phức tạp
    ↓
[Decompose] → ["Quy định nghỉ phép sĩ quan?", 
               "Quy định nghỉ phép hạ sĩ quan?"]
    ↓
[Search mỗi sub-query]
    ↓
[Merge + Deduplicate]
    ↓
[Rerank tổng hợp]
    ↓
Final results
```

##### `reorder_context`

Sắp xếp lại context để tránh "Lost in the Middle" effect:

```python
from core.search import reorder_context

# Passages quan trọng nhất ở đầu và cuối
reordered = reorder_context(passages, strategy="edges")
```

##### `format_context_with_token_limit`

Format context với giới hạn token:

```python
from core.search import format_context_with_token_limit

formatted = format_context_with_token_limit(
    passages=results,
    max_tokens=4000,
    tokenizer=tokenizer
)
# Returns: str - Context đã format
```

---

### 1.4 `text_processing.py` - Text Utilities

**Mục đích:** Xử lý văn bản tiếng Việt.

#### Functions

##### `normalize_text`

Chuẩn hóa Unicode và whitespace:

```python
from core.text_processing import normalize_text

text = normalize_text("  Xin   chào   ")
# Returns: "Xin chào"
```

##### `tokenize_vi`

Tokenize tiếng Việt:

```python
from core.text_processing import tokenize_vi

tokens = tokenize_vi("Hệ thống RAG tiếng Việt")
# Returns: ["Hệ_thống", "RAG", "tiếng_Việt"]
```

##### `clean_response_text`

Làm sạch response từ LLM:

```python
from core.text_processing import clean_response_text

cleaned = clean_response_text(
    response="Theo quy định...",
    context=original_context,
    strict_mode=True
)
```

**Chức năng:**
- Loại bỏ hallucination
- Sửa thuật ngữ sai
- Đảm bảo compliance với context

---

### 1.5 `chunking.py` - Document Chunking

**Mục đích:** Chia nhỏ documents thành chunks phù hợp.

#### Functions

##### `chunk_text`

Chunking cơ bản theo kích thước:

```python
from core.chunking import chunk_text

chunks = chunk_text(
    text=long_document,
    chunk_size=512,
    overlap=50
)
```

##### `legal_chunk_article_based`

Chunking đặc biệt cho văn bản pháp luật:

```python
from core.chunking import legal_chunk_article_based

chunks = legal_chunk_article_based(
    text=legal_document,
    preserve_articles=True
)
```

**Đặc điểm:**
- Giữ nguyên cấu trúc điều/khoản
- Không cắt giữa câu
- Thêm context header

---

### 1.6 `query.py` - Query Processing

**Mục đích:** Xử lý và mở rộng truy vấn.

#### Functions

##### `expand_query`

Mở rộng query với synonyms và variants:

```python
from core.query import expand_query

expanded = expand_query(
    query="nghỉ phép",
    synonyms={"nghỉ phép": ["nghỉ ngơi", "ngày nghỉ"]}
)
# Returns: "nghỉ phép nghỉ ngơi ngày nghỉ"
```

##### `detect_query_intent`

Phát hiện intent của query:

```python
from core.query import detect_query_intent

intent = detect_query_intent("Quy định nghỉ phép như thế nào?")
# Returns: {"type": "definition", "topic": "nghỉ phép"}
```

##### `decompose_query`

Phân tách query phức tạp:

```python
from core.query import decompose_query

sub_queries = decompose_query(
    query="So sánh A và B",
    llm=llm_model
)
# Returns: ["A là gì?", "B là gì?", "Điểm khác nhau?"]
```

---

### 1.7 `responses.py` - API Responses (Mới)

**Mục đích:** Chuẩn hóa response format và error handling cho toàn bộ API.

#### Classes và Functions

```python
from core.responses import (
    # Response models
    APIResponse,        # Generic response wrapper
    ErrorDetail,        # Error information
    PaginatedResponse,  # Paginated response
    PaginationMeta,     # Pagination metadata
    
    # Error handling
    APIError,           # Custom exception
    ErrorCode,          # Standard error codes
    
    # Helper functions
    success_response,   # Create success response
    error_response,     # Create error response
    paginate,           # Create paginated response
    validation_error,   # Create validation error
    not_found_error,    # Create 404 error
    internal_error,     # Create 500 error
    service_unavailable,# Create 503 error
)
```

#### Cách sử dụng

```python
from core.responses import success_response, paginate, APIError, ErrorCode

# Success response
@router.get("/items")
def get_items():
    items = fetch_items()
    return success_response(items)

# Paginated response
@router.get("/items")
def list_items(page: int = 1, page_size: int = 20):
    items = fetch_all_items()
    return paginate(items, page=page, page_size=page_size)

# Error handling
@router.get("/items/{id}")
def get_item(id: str):
    item = find_item(id)
    if not item:
        raise APIError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message=f"Item '{id}' not found"
        )
    return success_response(item)
```

#### Response Format

```json
// Success
{
    "success": true,
    "data": {...},
    "error": null,
    "timestamp": "2024-01-01T00:00:00",
    "request_id": "optional"
}

// Error
{
    "success": false,
    "data": null,
    "error": {
        "code": "NOT_FOUND",
        "message": "Resource not found",
        "field": null,
        "details": null
    },
    "timestamp": "2024-01-01T00:00:00"
}

// Paginated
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
    },
    "timestamp": "2024-01-01T00:00:00"
}
```

---

### 1.8 `health.py` - Health & Metrics (Mới)

**Mục đích:** Health monitoring và Prometheus metrics.

#### Classes

```python
from core.health import (
    HealthChecker,       # Component health checker
    PrometheusMetrics,   # Metrics collector
    ComponentHealth,     # Health status model
    HealthCheckResponse, # Full health response
)
```

#### Health Checker

```python
from core.health import HealthChecker

checker = HealthChecker(version="2.0")

# Define component checks
def check_llm():
    if llm_loaded:
        return {"status": "healthy"}
    return {"status": "unhealthy", "message": "LLM not loaded"}

def check_db():
    try:
        db.ping()
        return {"status": "healthy", "details": {"latency_ms": 5}}
    except Exception as e:
        return {"status": "unhealthy", "message": str(e)}

# Run full health check
result = checker.full_health_check({
    "llm": check_llm,
    "database": check_db,
})

print(result.status)      # "healthy", "degraded", or "unhealthy"
print(result.components)  # Dict of component health
print(result.system)      # System info (CPU, memory, disk)
```

#### Prometheus Metrics

```python
from core.health import get_metrics, PrometheusMetrics

metrics = get_metrics()

# Counters
metrics.inc_counter("rag_requests_total")
metrics.inc_counter("rag_requests_total", labels={"status": "success"})

# Gauges
metrics.set_gauge("rag_active_sessions", 5)

# Histograms
metrics.observe_histogram("rag_latency_seconds", 0.5)

# Export as Prometheus text format
text = metrics.get_metrics_text()

# Export as dict
data = metrics.get_metrics_dict()
```

#### Decorators

```python
from core.health import track_request_time

@track_request_time("rag_query")
def process_query(query: str):
    # Automatically tracks duration and success/error
    return do_processing(query)
```

---

### 1.9 `async_utils.py` - Async Utilities (Mới)

**Mục đích:** Utilities cho async/await patterns, đặc biệt cho CPU-bound operations.

#### Functions

```python
from core.async_utils import (
    run_in_thread,       # Run sync function in thread pool
    async_wrap,          # Decorator to wrap sync functions
    gather_with_limit,   # Concurrent execution with limit
    timeout_wrapper,     # Add timeout to coroutine
    cleanup_thread_pool, # Cleanup on shutdown
)

from core.async_utils import (
    AsyncBatchProcessor, # Batch processing
    AsyncRetry,          # Retry decorator
)
```

#### Cách sử dụng

```python
# Run CPU-bound operation without blocking event loop
result = await run_in_thread(expensive_computation, arg1, arg2)

# Wrap sync function for async use
@async_wrap
def slow_sync_function():
    time.sleep(1)
    return "done"

result = await slow_sync_function()

# Concurrent execution with limit
results = await gather_with_limit(
    [fetch_data(url) for url in urls],
    limit=10
)

# Add timeout
result = await timeout_wrapper(
    slow_operation(),
    timeout_seconds=5.0,
    default="timeout"
)

# Retry decorator
@AsyncRetry(max_attempts=3, delay=1.0, backoff=2.0)
async def flaky_operation():
    response = await external_api()
    return response

# Batch processing
processor = AsyncBatchProcessor(batch_size=10, max_concurrent=3)
results = await processor.process(items, async_process_batch)
```

---

### 1.10 `prompt_manager.py` - Prompt Templates (Mới)

**Mục đích:** Quản lý prompt templates với hot-reload capability.

**Pattern:** Singleton

#### Classes

##### `PromptTemplate`

Template đơn lẻ với variable substitution:

```python
class PromptTemplate:
    """Single prompt template with variable substitution."""

    name: str           # Template name
    description: str    # Template description
    system_prompt: str  # System prompt với placeholders
    user_prompt: str    # User prompt với placeholders
    variables: List[str] # Required variables (e.g., ["context", "question"])
```

##### `PromptManager`

Manager singleton quản lý tất cả templates:

```python
from core.prompt_manager import get_prompt_manager

manager = get_prompt_manager()

# Get template
template = manager.get_template("qa_default")

# Render với variables
result = template.render(
    context="Thông tin...",
    question="Câu hỏi?",
    tail=""  # optional
)
# Returns: {"system": "...", "user": "..."}

# List all templates
templates = manager.list_templates()
# Returns: {"qa_default": "Description...", ...}

# Hot-reload từ disk
manager.reload()
```

#### Cách sử dụng

```python
from core.prompt_manager import get_prompt_manager, reset_prompt_manager

# Lấy singleton instance
manager = get_prompt_manager()

# Get default template
template = manager.get_template()  # returns qa_default

# Get specific template
template = manager.get_template("qa_with_history")

# Render prompts
prompts = template.render(
    context="[1] Điều 5: Quy định...",
    question="Quy định nghỉ phép năm?",
    history="User: Xin chào\nAI: Chào bạn"  # for qa_with_history
)

print(prompts["system"])  # System prompt
print(prompts["user"])    # User prompt

# Get template info
info = manager.get_template_info("qa_strict")
# Returns: {name, description, variables, system_prompt_preview, user_prompt_preview}

# Reset singleton (testing)
reset_prompt_manager()
```

#### Template YAML Format

Templates được định nghĩa trong `prompts/templates.yaml`:

```yaml
version: "1.0"
default_template: "qa_default"

templates:
  qa_default:
    name: "Default Q&A"
    description: "Template mac dinh cho hoi dap RAG"
    system: |
      Bạn là trợ lý AI...
    user: |
      [THÔNG TIN THAM KHẢO]
      {context}

      [CÂU HỎI]
      {question}
      {tail}
    variables:
      - context
      - question
      - tail
```

#### Available Templates

| Template | Description | Variables |
|----------|-------------|-----------|
| `qa_default` | Default RAG Q&A | context, question, tail |
| `qa_with_history` | Multi-turn với history | history, context, question |
| `qa_strict` | Strict mode, chỉ trả lời khi có đủ thông tin | context, question |
| `qa_force_vietnamese` | Buộc trả lời tiếng Việt | context, question, tail |
| `qa_simple` | Simple streaming | context, question |

---

## 2. Routes Modules

### 2.1 `state.py` - AppState

**Mục đích:** Bridge giữa `index_and_run.py` và các routes. Singleton chứa tất cả dependencies cần thiết cho API.

#### Class

```python
class AppState:
    """
    Singleton state container cho FastAPI application.
    Được initialize trong index_and_run.py.
    """
```

#### Khởi tạo

```python
from routes.state import init_app_state, get_app_state

# Trong index_and_run.py
init_app_state(
    # Model loaders
    llm_loader=load_llm,
    emb_loader=load_embedding,
    
    # Search functions
    hybrid_search=hybrid_search_fn,
    rerank_passages=rerank_fn,
    
    # Managers
    kb_manager=kb_manager,
    app_config=app_config,
    
    # Loggers
    rag_logger=logger,
    rag_debugger=debugger,
    
    # Text processing
    normalize_text=normalize_text,
    clean_response_text=clean_response_text,
    
    # Other
    hybrid_pool=100,
    strict_mode=True
)
```

#### Sử dụng trong Routes

```python
from routes.state import get_app_state

@router.post("/ask")
async def ask_endpoint(req: AskReq):
    state = get_app_state()
    
    # Sử dụng các dependencies
    results = state.hybrid_search(req.question, req.kb)
    llm = state.llm_loader()
    
    return {"answer": generate_answer(llm, results)}
```

---

### 2.2 `ask.py` - RAG Endpoints

**Mục đích:** Endpoints chính cho hỏi đáp RAG.

#### Endpoints

##### `POST /ask`

Synchronous RAG query:

```python
# Request
{
    "question": "Quy định nghỉ phép năm?",
    "kb": "noi_quy",
    "session_id": "optional-session-id",
    "top_k": 5,
    "use_multi_hop": false
}

# Response
{
    "answer": "Theo quy định...",
    "sources": [
        {"content": "...", "source": "file.txt", "score": 0.95}
    ],
    "metadata": {
        "processing_time": 1.23,
        "tokens_used": 456
    }
}
```

##### `POST /ask/stream`

Streaming RAG query (Server-Sent Events):

```python
# Request (same as /ask)

# Response: SSE stream
data: {"type": "token", "content": "Theo"}
data: {"type": "token", "content": " quy"}
data: {"type": "token", "content": " định"}
...
data: {"type": "sources", "content": [...]}
data: {"type": "done"}
```

#### Models

```python
class AskReq(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000)
    kb: str = Field(default="default", min_length=1, max_length=100)
    session_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=50)
    use_multi_hop: bool = False
    stream: bool = False
    
    model_config = {"protected_namespaces": ()}
    
    @field_validator("question")
    def validate_question(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty")
        return v
    
    @field_validator("kb")
    def validate_kb(cls, v):
        v = v.strip().lower()
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Invalid KB name")
        return v or "default"
```

---

### 2.3 `api_v1.py` - Versioned API (Mới)

**Mục đích:** API versioned với prefix `/api/v1/` cho future compatibility.

#### Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/v1/health` | Full health check |
| GET | `/api/v1/health/live` | Kubernetes liveness probe |
| GET | `/api/v1/health/ready` | Kubernetes readiness probe |
| GET | `/api/v1/status` | System status |
| GET | `/api/v1/metrics` | Prometheus metrics (text) |
| GET | `/api/v1/metrics/json` | Metrics JSON format |
| GET | `/api/v1/knowledge-bases` | List KBs (paginated) |
| GET | `/api/v1/knowledge-bases/{name}` | KB details |
| GET | `/api/v1/knowledge-bases/{name}/documents` | Documents (paginated) |
| GET | `/api/v1/dashboard/summary` | Dashboard summary (NEW) |
| GET | `/api/v1/info` | API info |

#### Cách sử dụng

```python
# Health check
GET /api/v1/health
Response:
{
    "success": true,
    "data": {
        "status": "healthy",
        "components": {
            "llm": {"status": "healthy", "latency_ms": 1.2},
            "embedding": {"status": "healthy"},
            "kb_manager": {"status": "healthy"}
        },
        "system": {"cpu": {...}, "memory": {...}}
    }
}

# Paginated list
GET /api/v1/knowledge-bases?page=1&page_size=10
Response:
{
    "success": true,
    "data": [...],
    "pagination": {
        "page": 1,
        "page_size": 10,
        "total_items": 25,
        "total_pages": 3,
        "has_next": true,
        "has_prev": false
    }
}

# Prometheus metrics
GET /api/v1/metrics
Response: (text/plain)
# TYPE rag_uptime_seconds gauge
rag_uptime_seconds 3600.00
# TYPE rag_requests_total counter
rag_requests_total{status="success"} 150
```

---

### 2.4 `analytics.py` - Analytics Endpoints (Mới)

**Mục đích:** Cung cấp API analytics cho frontend dashboard.

#### Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/api/analytics/overview` | Thống kê tổng quan |
| GET | `/api/analytics/timeseries` | Query theo thời gian |
| GET | `/api/analytics/response-time` | Phân bổ response time |
| GET | `/api/analytics/kb-stats` | Thống kê theo KB |
| GET | `/api/analytics/popular-words` | Từ khóa phổ biến |
| GET | `/api/analytics/recent` | Queries gần đây |

#### Cách sử dụng

```python
# Overview stats
GET /api/analytics/overview
Response:
{
    "ok": true,
    "stats": {
        "total_queries": 150,
        "avg_response_time": 2.5,
        "queries_today": 25,
        "avg_sources": 4.2
    }
}

# Time series
GET /api/analytics/timeseries?period=day&limit=14
Response:
{
    "ok": true,
    "data": [
        {"period": "2024-01-01", "count": 25},
        {"period": "2024-01-02", "count": 30}
    ]
}

# Popular words
GET /api/analytics/popular-words?limit=10
Response:
{
    "ok": true,
    "words": [
        {"word": "quy định", "count": 45},
        {"word": "giảng viên", "count": 38}
    ]
}
```

#### Functions

```python
from routes.analytics import record_query

# Ghi nhận query để tracking
record_query(
    question="Câu hỏi",
    kb="default",
    response_time=1.5,
    num_sources=3,
    answer_length=500
)
```

---

## 3. Adapters Module

### 3.1 `adapters/langchain_adapter.py` - LangChain Integration (Mới)

**Mục đích:** Tích hợp HVHQ RAG với LangChain ecosystem.

**Pattern:** Factory + Adapter

#### Classes

##### `HVHQRetriever`

LangChain-compatible retriever wrapping HVHQ hybrid search:

```python
from adapters import HVHQRetriever

retriever = HVHQRetriever(
    kb_name="default",
    top_k=5,
    use_rerank=True,
    hybrid_alpha=0.75
)

# LangChain interface
docs = retriever.get_relevant_documents("Dieu 15 la gi?")

# Với LangChain chains
from langchain.chains import RetrievalQA
chain = RetrievalQA.from_chain_type(llm=llm, retriever=retriever)
```

##### `HVHQRetrieverSimple`

Fallback retriever khi không có LangChain:

```python
from adapters import get_retriever

retriever = get_retriever(prefer_langchain=False)
docs = retriever.retrieve("Dieu 15 la gi?")

for doc in docs:
    print(doc.page_content)
    print(doc.metadata)  # source, score, article
```

##### `HVHQDocument`

Document dataclass cho non-LangChain usage:

```python
@dataclass
class HVHQDocument:
    page_content: str
    metadata: Dict[str, Any]
```

#### Factory Function

```python
from adapters import get_retriever, is_langchain_available

# Auto-select retriever
retriever = get_retriever(
    kb_name="legal_docs",
    top_k=5,
    use_rerank=True,
    prefer_langchain=True  # Use LangChain if available
)

# Check availability
if is_langchain_available():
    print("LangChain mode")
else:
    print("Simple mode")
```

#### Security

kb_name validation ngăn path traversal:

```python
# Valid: alphanumeric, underscore, hyphen
get_retriever(kb_name="legal_docs")
get_retriever(kb_name="kb-2024")

# Invalid - raises ValueError
get_retriever(kb_name="../etc/passwd")
get_retriever(kb_name="kb/../../")
```

#### Xem thêm

- [langchain-integration.md](./langchain-integration.md) - Hướng dẫn chi tiết

---

## 4. Semantic Router Module (Phase 4)

### 4.1 `core/intent_classifier.py` - Intent Classification

**Muc dich:** Phan loai intent cua cau hoi nguoi dung dua tren keyword matching.

**Pattern:** Singleton

#### Classes

##### `Intent`

```python
@dataclass
class Intent:
    name: str           # Intent identifier
    display_name: str   # Human-readable name
    description: str    # Intent description
    keywords: List[str] # Keywords for matching
    examples: List[str] # Example queries
    pipeline: str       # Pipeline to use
    prompt_template: str # Template for this intent
    search_config: Dict[str, Any]  # Optimized search params
```

##### `ClassificationResult`

```python
@dataclass
class ClassificationResult:
    intent: str              # Detected intent name
    confidence: float        # Confidence score (0-1)
    matched_keywords: List[str]  # Keywords that matched
    pipeline: str            # Recommended pipeline
    prompt_template: str     # Template to use
    search_config: Dict[str, Any]  # Search parameters
```

##### `IntentClassifier`

```python
from core.intent_classifier import get_intent_classifier

classifier = get_intent_classifier()

# Classify a query
result = classifier.classify("Dieu 15 quy dinh gi?")
print(result.intent)       # "legal"
print(result.confidence)   # 0.5
print(result.pipeline)     # "legal"

# List all intents
intents = classifier.list_intents()
# {"legal": "Hoi ve dieu luat...", "technical": "...", ...}

# Hot-reload config
classifier.reload()
```

#### Intent Types

| Intent | Description | Keywords |
|--------|-------------|----------|
| `legal` | Cau hoi phap luat | dieu, khoan, luat, nghi dinh, thong tu, quy dinh... |
| `technical` | Cau hoi ky thuat | thiet bi, quy trinh, van hanh, bao tri, radar... |
| `comparison` | So sanh 2+ doi tuong | so sanh, khac nhau, giong nhau, hon, kem... |
| `definition` | Hoi dinh nghia | la gi, nghia la, dinh nghia, khai niem... |
| `general` | Cac cau hoi khac | (default fallback) |

#### Vietnamese Diacritics Support

Classifier loai bo dau tieng Viet khi matching de ho tro ca query co dau va khong dau:

```python
# Both queries match "dieu" keyword
classifier.classify("Điều 15 là gì?")  # -> legal
classifier.classify("Dieu 15 la gi?")  # -> legal
```

---

### 4.2 `core/semantic_router.py` - Query Routing

**Muc dich:** Dinh tuyen query den pipeline phu hop dua tren intent.

**Pattern:** Singleton

#### Classes

##### `RouteResult`

```python
@dataclass
class RouteResult:
    intent: str                    # Detected intent
    confidence: float              # Classification confidence
    pipeline_name: str             # Pipeline that executed
    response: str                  # Generated response
    citations: List[Dict[str, Any]]  # Source citations
    session_id: Optional[str]      # Session ID if multi-turn
    metadata: Dict[str, Any]       # Additional metadata
```

##### `SemanticRouter`

```python
from core.semantic_router import get_semantic_router

router = get_semantic_router()

# Route a query
result = router.route(
    query="Dieu 15 quy dinh gi?",
    session_id="sess-123",
    kb_name="default"
)

print(result.intent)        # "legal"
print(result.pipeline_name) # "legal"
print(result.response)      # "Theo Dieu 15..."
print(result.citations)     # [{source: "...", score: 0.95}]

# Classify without executing pipeline
classification = router.classify_only("So sanh A va B?")

# Get router statistics
stats = router.get_stats()

# Hot-reload config
router.reload_config()
```

---

### 4.3 `pipelines/` - Specialized Pipelines

**Muc dich:** Cac pipeline chuyen biet voi tham so toi uu cho tung loai query.

#### Pipeline Files

| File | Function | Description |
|------|----------|-------------|
| `base_pipeline.py` | `execute_rag_pipeline()` | Logic RAG chung |
| `legal_pipeline.py` | `legal_pipeline()` | Cau hoi phap luat (alpha=0.7, top_k=8) |
| `technical_pipeline.py` | `technical_pipeline()` | Cau hoi ky thuat (alpha=0.8, top_k=6) |
| `comparison_pipeline.py` | `comparison_pipeline()` | So sanh (alpha=0.75, top_k=10) |
| `definition_pipeline.py` | `definition_pipeline()` | Dinh nghia (alpha=0.85, top_k=4) |
| `general_pipeline.py` | `general_pipeline()` | Mac dinh (alpha=0.75, top_k=5) |

#### Pipeline Signature

```python
def legal_pipeline(
    query: str,
    kb_name: str,
    template_name: str,
    history: str = "",
    search_config: Dict[str, Any] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Returns:
        {
            "response": str,
            "citations": List[Dict],
            "metrics": {"retrieval_time": float, "generation_time": float, ...}
        }
    """
```

#### Search Config per Intent

| Intent | alpha | top_k | use_rerank | Template |
|--------|-------|-------|------------|----------|
| legal | 0.7 | 8 | True | qa_legal |
| technical | 0.8 | 6 | True | qa_technical |
| comparison | 0.75 | 10 | True | qa_comparison |
| definition | 0.85 | 4 | True | qa_default |
| general | 0.75 | 5 | True | qa_default |

---

### 4.4 `config/intents.yaml` - Intent Configuration

**Muc dich:** Cau hinh intent voi hot-reload capability.

#### Format

```yaml
version: "1.0"

intents:
  legal:
    name: "Cau hoi phap luat"
    description: "Hoi ve dieu luat, quy dinh, nghi dinh"
    keywords:
      - "dieu"
      - "khoan"
      - "luat"
    examples:
      - "Dieu 15 quy dinh gi?"
    pipeline: "legal"
    prompt_template: "qa_legal"
    search_config:
      alpha: 0.7
      top_k: 8
      use_rerank: true

routing:
  default_intent: "general"
  confidence_threshold: 0.2
```

#### Hot-Reload

```python
from core.intent_classifier import get_intent_classifier

classifier = get_intent_classifier()
classifier.reload()  # Reload from disk
```

---

## 5. Cac Module Ho Tro

### `analytics.py`

Tracking và phân tích usage:

```python
from analytics import track_query, get_analytics

track_query(query, kb, response_time, success=True)
stats = get_analytics(period="daily")
```

### `conversation_memory.py`

Quản lý conversation history:

```python
from conversation_memory import ConversationMemory

memory = ConversationMemory(session_id="abc")
memory.add_turn(user="Câu hỏi", assistant="Trả lời")
history = memory.get_history(last_n=5)
```

### `batch_processor.py`

Xử lý batch queries:

```python
from batch_processor import BatchProcessor

processor = BatchProcessor(max_concurrent=4)
results = await processor.process_batch(queries)
```

---

## Tài Liệu Liên Quan

- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc
- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Hướng dẫn phát triển
