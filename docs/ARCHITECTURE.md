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
│  ├── knowledge_base│  /kb/* - Quản lý knowledge base           │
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

#### 3.3 Các routes khác

| Route | Endpoints | Chức năng |
|-------|-----------|-----------|
| `knowledge_base.py` | `/kb/list`, `/kb/create`, `/kb/delete` | Quản lý KB |
| `models.py` | `/models/list`, `/models/load` | Quản lý models |
| `system.py` | `/health`, `/metrics` | System info |
| `debug.py` | `/debug/sessions`, `/debug/trace` | Debug tools |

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

1. **Request Validation**: Kiểm tra câu hỏi, KB, session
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

---

## Cấu Trúc Thư Mục

```
rag_vi_cpu_full/
├── index_and_run.py      # Entry point chính
├── .env                  # Environment variables
├── app_config.json       # Runtime configuration
│
├── core/                 # Core engine
│   ├── __init__.py       # Exports
│   ├── config_values.py  # RAGConfig singleton
│   ├── rag_context.py    # DI container
│   ├── search.py         # Search algorithms
│   ├── text_processing.py# Text utilities
│   ├── chunking.py       # Document chunking
│   └── query.py          # Query processing
│
├── routes/               # API routes
│   ├── __init__.py       # Router exports
│   ├── state.py          # AppState singleton
│   ├── ask.py            # /ask endpoints
│   ├── knowledge_base.py # /kb endpoints
│   ├── models.py         # /models endpoints
│   ├── system.py         # /system endpoints
│   └── debug.py          # /debug endpoints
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
│   └── assets/           # CSS, JS, images
│
├── tests/                # Test suite
│   ├── test_config_values.py
│   ├── test_rag_context.py
│   └── ...
│
└── debug/                # Debug logs
    └── sessions/         # RAG session traces
```

---

## Tài Liệu Liên Quan

- [MODULES.md](./MODULES.md) - Chi tiết từng module
- [DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md) - Hướng dẫn phát triển
- [API_DOCS.md](../API_DOCS.md) - API documentation
