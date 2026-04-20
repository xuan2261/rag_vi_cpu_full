# Chi Tiết Các Module - Core

Tài liệu mô tả chi tiết các module core trong hệ thống RAG tiếng Việt.

---

## Mục Lục

1. [config_values.py](#1-config_valuespy---ragconfig)
2. [rag_context.py](#2-rag_contextpy---ragcontext)
3. [search.py](#3-searchpy---search-engine)
4. [text_processing.py](#4-text_processingpy---text-utilities)
5. [chunking.py](#5-chunkingpy---document-chunking)
6. [query.py](#6-querypy---query-processing)
7. [responses.py](#7-responsespy---api-responses)
8. [health.py](#8-healthpy---health--metrics)
9. [async_utils.py](#9-async_utilspy---async-utilities)
10. [prompt_manager.py](#10-prompt_managerpy---prompt-templates)

---

## 1. `config_values.py` - RAGConfig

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

#### Reset Config (cho testing)

```python
from core.config_values import RAGConfig

# Reset singleton để reload config
RAGConfig.reset()

# Tạo config mới với root path khác
config = RAGConfig(root_path=Path("/custom/path"))
```

---

## 2. `rag_context.py` - RAGContext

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

## 3. `search.py` - Search Engine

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

## 4. `text_processing.py` - Text Utilities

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

## 5. `chunking.py` - Document Chunking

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

## 6. `query.py` - Query Processing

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

## 7. `responses.py` - API Responses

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

## 8. `health.py` - Health & Metrics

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
print(result.system)     # System info (CPU, memory, disk)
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

## 9. `async_utils.py` - Async Utilities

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

## 10. `prompt_manager.py` - Prompt Templates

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

## Tài Liệu Liên Quan

- [MODULES-routes.md](./MODULES-routes.md) - Routes, adapters, pipelines
- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc
