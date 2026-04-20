# Chi Tiết Các Module - Routes & Adapters

Tài liệu mô tả chi tiết routes modules, adapters, và pipelines trong hệ thống RAG tiếng Việt.

---

## Mục Lục

1. [Routes Modules](#1-routes-modules)
2. [Adapters Module](#2-adapters-module)
3. [Semantic Router Module (Phase 4)](#3-semantic-router-module-phase-4)
4. [Các Module Hỗ Trợ](#4-các-module-hỗ-trợ)

---

## 1. Routes Modules

### 1.1 `state.py` - AppState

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

### 1.2 `ask.py` - RAG Endpoints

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

### 1.3 `api_v1.py` - Versioned API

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

### 1.4 `analytics.py` - Analytics Endpoints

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

## 2. Adapters Module

### 2.1 `adapters/langchain_adapter.py` - LangChain Integration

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

## 3. Semantic Router Module (Phase 4)

### 3.1 `core/intent_classifier.py` - Intent Classification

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
print(result.pipeline)    # "legal"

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

### 3.2 `core/semantic_router.py` - Query Routing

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
    metadata: Dict[str, Any]        # Additional metadata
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

### 3.3 `pipelines/` - Specialized Pipelines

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

### 3.4 `config/intents.yaml` - Intent Configuration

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

## 4. Cac Module Ho Tro

### 4.1 `analytics.py`

Tracking và phân tích usage:

```python
from analytics import track_query, get_analytics

track_query(query, kb, response_time, success=True)
stats = get_analytics(period="daily")
```

### 4.2 `conversation_memory.py`

Quản lý conversation history:

```python
from conversation_memory import ConversationMemory

memory = ConversationMemory(session_id="abc")
memory.add_turn(user="Câu hỏi", assistant="Trả lời")
history = memory.get_history(last_n=5)
```

### 4.3 `batch_processor.py`

Xử lý batch queries:

```python
from batch_processor import BatchProcessor

processor = BatchProcessor(max_concurrent=4)
results = await processor.process_batch(queries)
```

---

## Tài Liệu Liên Quan

- [MODULES.md](./MODULES.md) - Core modules
- [API_REFERENCE.md](./API_REFERENCE.md) - API documentation
- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc
