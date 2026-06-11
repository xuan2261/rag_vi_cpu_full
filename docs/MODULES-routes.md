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
    "intent": {
        "name": "legal",
        "confidence": 0.85,
        "matched_keywords": ["quy định"],
        "pipeline": "legal"
    },
    "session_id": "optional-session-id",
    "mode": "normal",
    "debug": null,
    "metadata": {
        "processing_time": 1.23,
        "tokens_used": 456
    }
}
```

`mode` values: `"normal"` | `"low_confidence_not_found"` (when retrieval confidence is below threshold).

##### `POST /ask/stream`

Streaming RAG query (Server-Sent Events). Handled by `ask_streaming_handler.py`.

```
event: metadata
data: {"session_id": "...", "kb": "...", "question": "...", "context_length": 3200,
       "citations_count": 4, "retrieval_time": 0.45, "time_to_metadata": 0.5,
       "models": {"llm": "qwen2.5-3b", "embedding": "vietnamese-bi-encoder"}}

event: content
data: {"content": "Theo", "tokens_so_far": 1, "time_to_first_token": 1.2}

event: content
data: {"content": " quy", "tokens_so_far": 2}

event: complete
data: {"answer": "Theo quy định...", "citations": [...], "mode": "normal",
       "kb": "default", "metrics": {...}, "session_id": "...", "debug": null}

event: error
data: {"error": "...", "session_id": "..."}
```

#### Models

```python
class AskReq(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000)
    kb: str = Field(default="default", min_length=1, max_length=100)
    session_id: Optional[str] = None   # Multi-turn session identifier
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

#### All Endpoints (ask.py — 9 total)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| POST | `/ask` | Synchronous RAG query |
| POST | `/ask/stream` | SSE streaming RAG query |
| POST | `/ask/clear-history` | Clear session history |
| GET | `/ask/session/{session_id}` | Get session info |
| DELETE | `/ask/session/{session_id}` | Delete session |
| GET | `/ask/sessions/stats` | Session statistics |
| POST | `/ask/classify` | Classify query intent only |
| GET | `/ask/intents` | List all defined intents |
| POST | `/ask/intents/reload` | Hot-reload intent config |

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
| GET | `/api/v1/dashboard/summary` | Dashboard summary |
| GET | `/api/v1/info` | API info |
| GET | `/api/v1/cache/stats` | Cache statistics |
| POST | `/api/v1/cache/clear` | Clear response cache |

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
| DELETE | `/api/analytics/clear` | Clear analytics data |
| GET | `/api/analytics/export` | Export analytics CSV/JSON |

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

**Mục đích:** LangChain-compatible retriever wrapping HVHQ hybrid search. Graceful degradation when LangChain not installed.

```python
from adapters import get_retriever, is_langchain_available

retriever = get_retriever(kb_name="legal_docs", top_k=5, use_rerank=True, prefer_langchain=True)
docs = retriever.get_relevant_documents("Điều 15 là gì?")
# Each doc: doc.page_content, doc.metadata (source, score, article)
```

`HVHQRetriever` — full retriever with reranking (requires `langchain-core`).
`HVHQRetrieverSimple` — fallback, no LangChain dependency.

**Security:** `kb_name` rejects `..`, `/`, `\` to prevent path traversal.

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

> **DEPRECATED, pending removal (Phase 4).** Dead in production — `/ask` runs through `routes/ask_pipeline.py::_do_retrieval`. The example below documents the legacy facade only; do not use it on the live path.

**Mục đích:** Routes queries to specialized pipelines based on intent. Singleton.

```python
# DEPRECATED — not used on the production /ask path.
from core.semantic_router import get_semantic_router

router = get_semantic_router()
result = router.route(query="Điều 15 quy định gì?", session_id="sess-123", kb_name="default")
# result.intent, result.pipeline_name, result.response, result.citations
classification = router.classify_only("So sánh A và B?")
router.reload_config()   # Hot-reload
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

## 4. Các Module Hỗ Trợ

### 4.1 `ask_streaming_handler.py` - SSE Streaming Handler

**Mục đích:** Generates Server-Sent Events for `/ask/stream`. Extracted from ask.py. 347 LOC. No routes — called by ask.py.

**Key behaviors:**
- Strips `<think>...</think>` blocks via state-machine before emitting tokens
- Emits `time_to_first_token` on first content chunk
- `ttft_bucket`: fast < 3s / normal < 8s / slow < 15s / critical >= 15s
- Integrates with `ConversationManager` to persist session after stream completes

**SSE event schema:**

| event | key fields |
|-------|-----------|
| metadata | session_id, kb, question, context_length, citations_count, retrieval_time, time_to_metadata, models.{llm,embedding} |
| content | content (token), tokens_so_far, time_to_first_token (first chunk only) |
| complete | answer, citations[], mode, kb, metrics, session_id?, debug? |
| error | error, session_id |

---

### 4.2 `knowledge_base.py` - KB Management (13 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/kbs` | List all KBs |
| GET | `/kbs/{kb_name}` | KB details |
| POST | `/kbs` | Create new KB |
| DELETE | `/kbs/{kb_name}` | Delete KB |
| POST | `/build-index` | Build/rebuild index |
| GET | `/kbs/{kb_name}/consistency` | Check embedding consistency |
| POST | `/kbs/{kb_name}/migrate` | Migrate KB embeddings |
| POST | `/kbs/migrate-all` | Migrate all KBs |
| GET | `/kbs/statistics` | Aggregate KB statistics |
| GET | `/kbs/{kb_name}/documents` | List documents |
| DELETE | `/kbs/{kb_name}/documents` | Delete documents |
| POST | `/kbs/{kb_name}/upload` | Upload document files |
| GET | `/kbs/{kb_name}/documents/analyze` | Analyze document quality |

---

### 4.3 `models.py` - Model Management (9 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/models` | List available models |
| POST | `/models/change` | Hot-swap LLM model |
| GET | `/config/models` | Get model config |
| POST | `/config/models` | Update model config |
| GET | `/performance/models` | All model performance stats |
| GET | `/performance/models/{model_id}` | Single model stats |
| POST | `/performance/compare` | Compare two models |
| GET | `/performance/trends/{model_id}` | Performance time-series |
| GET | `/performance/benchmark` | Run benchmark |

---

### 4.4 `debug.py` - Debug Tracing (13 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/debug/files` | List debug session files |
| GET | `/debug/sessions` | List active sessions |
| GET | `/debug/sessions/{session_id}` | Get session trace |
| GET | `/debug/sessions/{session_id}/export` | Export session JSON |
| DELETE | `/debug/sessions` | Clear all sessions |
| GET | `/debug/traces/search` | Search traces by keyword |
| GET | `/debug/breakpoints` | List registered breakpoints |
| POST | `/debug/breakpoints/{name}` | Toggle breakpoint |
| GET | `/debug/config` | Get debugger config |
| POST | `/debug/config` | Update debugger config |
| GET | `/debug/performance` | Performance summary |
| GET | `/debug/errors` | Error log |
| GET | `/debug/health` | Debugger health |

---

### 4.5 `system_config.py` - Config Management (9 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/config` | Get current runtime config |
| POST | `/config` | Update runtime config |
| GET | `/config/ui` | Get UI config |
| POST | `/config/ui` | Update UI config |
| POST | `/config/reset` | Reset to defaults |
| GET | `/config/export` | Export config JSON |
| POST | `/config/import` | Import config JSON |
| GET | `/config/backup` | Create config backup |
| POST | `/config/restore` | Restore from backup |

---

### 4.6 `embedding_migration_routes.py` - Embedding & Migration (5 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/embedding/consistency/check-all` | Check all KBs for embedding drift |
| POST | `/embedding/consistency/fix-all` | Re-embed inconsistent KBs |
| GET | `/embedding/models/compare` | Compare embedding models |
| POST | `/embedding/models/validate` | Validate embedding model |
| GET | `/migration/status` | Migration job status |

---

### 4.7 `logging_metrics_routes.py` - Logging Config (5 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/logging/config` | Get log level/categories |
| POST | `/logging/config` | Update log level (hot-reload) |
| GET | `/logging/metrics` | Per-category log counters |
| POST | `/logging/metrics/clear` | Reset log counters |
| GET | `/logging/system` | System log tail |

---

### 4.8 `prompts.py` - Prompt Templates (3 endpoints)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/prompts` | List all templates (9 total) |
| GET | `/prompts/{template_name}` | Get template detail |
| POST | `/prompts/reload` | Hot-reload templates.yaml |

---

### 4.9 `system.py` - System Status (1 endpoint)

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/system/status` | Full system status (models, KBs, config) |

---

**Total endpoints: 88** across 11 route modules.

---

## Tài Liệu Liên Quan

- [MODULES.md](./MODULES.md) - Core modules
- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc

