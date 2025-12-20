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
2. [Routes Modules](#2-routes-modules)
   - [state.py](#21-statepy---appstate)
   - [ask.py](#22-askpy---rag-endpoints)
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
    question: str
    kb: str
    session_id: Optional[str] = None
    top_k: int = 5
    use_multi_hop: bool = False
    stream: bool = False
    
    model_config = {"protected_namespaces": ()}
```

---

## 3. Các Module Hỗ Trợ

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

- [ARCHITECTURE.md](./ARCHITECTURE.md) - Tổng quan kiến trúc
- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Hướng dẫn phát triển
