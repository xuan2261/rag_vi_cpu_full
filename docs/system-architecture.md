# Kiến Trúc Hệ Thống - RAG Vietnamese CPU

**Phiên bản:** 2.5.1 | **Cập nhật:** 2025-02-13

---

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
│              (index_and_run.py → core/app_factory.py)           │
├─────────────────────────────────────────────────────────────────┤
│  routes/           │  Các API endpoints (66 total)              │
│  ├── ask.py        │  /ask, /ask/stream - Hỏi đáp RAG          │
│  ├── ask_streaming │  SSE streaming response handler            │
│  │   _handler.py   │                                            │
│  ├── api_v1.py     │  /api/v1/* - Versioned API                │
│  ├── analytics.py  │  /api/analytics/* - Thống kê              │
│  ├── debug.py      │  /debug/* - Debug và tracing              │
│  ├── knowledge_base│  /kbs/* - Quản lý knowledge base          │
│  ├── models.py     │  /models/* - Quản lý models               │
│  ├── prompts.py    │  /prompts/* - Prompt templates (v2.5)     │
│  └── system.py     │  /system/* - Thông tin hệ thống           │
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┼───────────┐
                    ▼           ▼           ▼
┌──────────────────────┐ ┌──────────────┐ ┌──────────────────────┐
│  Core Engine (core/) │ │ Pipelines    │ │ Adapters             │
│  30 modules          │ │ (pipelines/) │ │ (adapters/)          │
├──────────────────────┤ ├──────────────┤ ├──────────────────────┤
│  config_values.py    │ │ base_pipeline│ │ langchain_adapter.py │
│  rag_context.py      │ │ general      │ │ HVHQRetriever        │
│  search.py           │ │ legal        │ │ HVHQRetrieverSimple  │
│  model_initializer   │ │ technical    │ └──────────────────────┘
│  pipeline_executor   │ │ comparison   │
│  app_factory.py      │ │ definition   │
│  semantic_router.py  │ └──────────────┘
│  prompt_manager.py   │
│  conversation_memory │
│  cache.py            │
│  text_processing.py  │
│  responses.py        │
│  health.py           │
│  response_validator  │
└──────────────────────┘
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

## Luồng Xử Lý Query (v2.5)

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│  /ask    │────▶│ Semantic │────▶│  Search  │────▶│  LLM     │
│  Request │     │  Route   │     │  Router  │     │  Engine  │     │  Generate│
└──────────┘     └──────────┘     └──────────┘     └──────────┘     └──────────┘
                      │                │                │                │
                      ▼                ▼                ▼                ▼
                 ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
                 │ Validate│     │ Intent  │     │ Hybrid  │     │ Format  │
                 │ Request │     │ Classify│     │ Search  │     │ Response│
                 └─────────┘     └─────────┘     └─────────┘     └─────────┘
                      │                │                │
                      ▼                │      ┌─────────┼──────────┐
                 ┌─────────┐           │      ▼         ▼          ▼
                 │ Session │           │ ┌─────────┐ ┌─────────┐ ┌─────────┐
                 │ Memory  │           │ │ FAISS   │ │ BM25    │ │ Rerank  │
                 └─────────┘           │ │ Semantic│ │ Keyword │ │ Results │
                      │                │ └─────────┘ └─────────┘ └─────────┘
                      ▼                ▼
                 ┌─────────┐     ┌─────────┐
                 │ History │     │ Pipeline│
                 │ Context │     │ Select  │
                 └─────────┘     └─────────┘
```

### Chi Tiết Từng Bước

| Step | Component | Mô tả |
|------|-----------|-------|
| 1 | Request Validation | Pydantic validators (AskReq) |
| 2 | Session Memory | Load conversation history (v2.5) |
| 3 | Intent Classification | Classify query intent (v2.5) |
| 4 | Pipeline Selection | Route to specialized pipeline (v2.5) |
| 5 | Cache Check | Exact match + Semantic similarity |
| 6 | Query Processing | Normalize, expand, detect intent |
| 7 | Hybrid Search | FAISS (semantic) + BM25 (keyword) |
| 8 | Role/Rank Boost | Boost theo role metadata |
| 9 | Reranking | BGE cross-encoder rerank |
| 10 | Context Format | Token limit, dedup |
| 11 | Prompt Render | Apply prompt template (v2.5) |
| 12 | LLM Generation | Generate answer with context |
| 13 | Response Clean | Clean, validate response |
| 13b | Response Validation | Validate citations, format, hallucination risk (v2.5) |
| 14 | Save Session | Store to conversation memory (v2.5) |

---

## Advanced RAG Pipeline (v2.3)

### Option 1: RRF Fusion

```
Query ──┬── Variant 1 ──▶ Search ──┐
        ├── Variant 2 ──▶ Search ──┼──▶ RRF Fusion ──▶ Final Results
        └── Variant 3 ──▶ Search ──┘
```

**Config:** `USE_RAG_FUSION=true`, `RRF_K=60`, `MAX_QUERY_VARIANTS=3`

### Option 2: CRAG-lite Evaluation

```
Query ──▶ Search ──▶ CRAG Evaluate ──┬── High confidence ──▶ Use results
                                     └── Low confidence ──▶ Retry/Refine
```

**Config:** `USE_CRAG_EVALUATION=true`, `CRAG_THRESHOLD=0.5`

### Option 3: Graph RAG (Legal Documents)

```
Query ──▶ Entity Extract ──▶ Graph Traverse ──▶ Merge with Vector Results
```

**Config:** `USE_GRAPH_RAG=true`, `GRAPH_HOPS=2`, `GRAPH_TOP_K=5`

---

## RAG v2.5 Components

### Prompt Templates (`core/prompt_manager.py`)

Hot-reloadable prompt management system.

```
┌─────────────────────────────────────────────────────────────────┐
│                      PromptManager                               │
├─────────────────────────────────────────────────────────────────┤
│  templates.yaml      │  8 YAML templates                        │
│  get_prompt_manager()│  Singleton access                        │
│  render()            │  Variable substitution                   │
│  reload()            │  Hot-reload without restart              │
└─────────────────────────────────────────────────────────────────┘
```

### Templates:
| Template | Use Case |
|----------|----------|
| qa_default | General Q&A |
| qa_legal | Legal documents |
| qa_technical | Technical queries |
| qa_comparison | Compare items |
| qa_with_history | Multi-turn follow-up |
| qa_strict | Strict factual answers |
| qa_force_vietnamese | Force Vietnamese output |
| qa_simple | Simple/short answers |

### Conversation Memory (`core/conversation_memory.py`)

Multi-turn chat với sliding window.

```
┌─────────────────────────────────────────────────────────────────┐
│                   ConversationManager                            │
├─────────────────────────────────────────────────────────────────┤
│  Session Storage     │  In-memory + disk persistence            │
│  Sliding Window      │  10 exchanges max                        │
│  Session Timeout     │  30 minutes                              │
│  History Format      │  [{role, content, timestamp}]            │
└─────────────────────────────────────────────────────────────────┘
```

**Endpoints:**
- `DELETE /ask/clear-history` - Clear session
- `GET /ask/session/{id}` - Get session info
- `GET /ask/sessions/stats` - Session statistics

### Semantic Router (`core/semantic_router.py`)

Intent-based query routing to specialized pipelines.

```
Query ──▶ IntentClassifier ──▶ SemanticRouter ──▶ Pipeline
                │                    │
                ▼                    ▼
         ┌──────────┐         ┌──────────────┐
         │ general  │         │ GeneralPipe  │
         │ legal    │         │ LegalPipe    │
         │ technical│    ──▶  │ TechnicalPipe│
         │ compare  │         │ ComparePipe  │
         │ define   │         │ DefinePipe   │
         └──────────┘         └──────────────┘
```

**Pipelines (`pipelines/`):**
| Pipeline | Template | Alpha | Top-K | Use Case |
|----------|----------|-------|-------|----------|
| general | qa_default | 0.75 | 5 | Fallback |
| legal | qa_legal | 0.70 | 8 | Legal docs, citations |
| technical | qa_technical | 0.80 | 6 | Technical queries |
| comparison | qa_comparison | 0.75 | 10 | Compare items |
| definition | qa_default | 0.85 | 4 | Define terms |

### LangChain Adapter (`adapters/langchain_adapter.py`)

External RAG integration via LangChain.

```python
from adapters.langchain_adapter import HVHQRetriever, HVHQRetrieverSimple

# Full retriever with reranking
retriever = HVHQRetriever(
    base_url="http://localhost:8000",
    kb="default",
    top_k=5
)

# Simple retriever (faster)
simple = HVHQRetrieverSimple(base_url="http://localhost:8000")

# Use in LangChain
from langchain.chains import RetrievalQA
chain = RetrievalQA.from_chain_type(llm=llm, retriever=retriever)
```

---

## Caching Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        RAGCache                                  │
├─────────────────────────────────────────────────────────────────┤
│  Layer 1: Exact Cache     │  LRU, TTL 24h, 1000 entries         │
│  Layer 2: Semantic Cache  │  Embedding similarity > 0.88        │
│  Layer 3: Embedding Cache │  LRU 5000, cache embeddings         │
│  Layer 4: Rerank Cache    │  LRU 10000, cache rerank scores     │
└─────────────────────────────────────────────────────────────────┘
```

### Cache Flow

```
Query ──▶ Exact Match? ──┬── Yes ──▶ Return cached
                         │
                         └── No ──▶ Semantic Match? ──┬── Yes ──▶ Return
                                                      │
                                                      └── No ──▶ Execute
```

---

## Component Details

### 1. Entry Point (`index_and_run.py`)

**Responsibilities:**
- Load environment (.env)
- Initialize RAGConfig singleton
- CLI parsing (--build-index, --kb)
- Delegate to `core/app_factory.py` for app creation
- Delegate to `core/model_initializer.py` for model loading
- Start FastAPI server via uvicorn

**Extracted Modules:**
- `core/app_factory.py` - FastAPI app creation, static files, router mounting
- `core/model_initializer.py` - LLM, Embedding, Reranker loading with thread-safe caching
- `core/pipeline_executor.py` - Hybrid search, rerank, context formatting wrappers

**CLI Options:**
```bash
python index_and_run.py                    # Run server
python index_and_run.py --build-index      # Build index
python index_and_run.py --build-index --kb default  # Build specific KB
```

### 2. RAGConfig (`core/config_values.py`)

Singleton class — **nguồn sự thật duy nhất** cho toàn bộ config. Helper functions tách riêng trong `core/config_helpers.py`.

```
.env ──→ load_dotenv() MỘT LẦN ──→ RAGConfig singleton
                                          │
                   ┌──────────────────────┼──────────────────────┐
                   ▼                      ▼                      ▼
           index_and_run.py        routes/ask.py           core/search.py
           (get_config().X)        (get_config().X)        (get_config().X)
```

**Key Config Groups:**

| Group | Examples |
|-------|----------|
| Server | `PORT=8686`, `HOST=0.0.0.0` |
| LLM Runtime | `CTX_LEN=16384`, `N_THREADS=CPU_COUNT`, `LLM_N_BATCH=4096` |
| LLM Generation | `TEMPERATURE=0.1`, `TOP_P=0.9`, `MAX_TOKENS=1500` |
| Hybrid Search | `HYBRID_ALPHA=0.85`, `BM25_BOOST=0.5`, `HYBRID_POOL=50` |
| Cache | `CACHE_ENABLED=true`, `CACHE_SEMANTIC_THRESHOLD=0.88` |
| Advanced RAG | `USE_RAG_FUSION`, `USE_CRAG_EVALUATION`, `USE_GRAPH_RAG` |

**Hot-reload:** `get_config().reload()` đọc lại `.env` mà không cần restart server.

### 3. RAGContext (`core/rag_context.py`)

Dependency Injection container.

**Dependencies:**

| Category | Properties |
|----------|------------|
| Loaders | `llm_loader`, `emb_loader`, `index_loader`, `reranker_loader` |
| Managers | `kb_manager`, `app_config` |
| Loggers | `rag_logger`, `rag_debugger`, `model_tracker` |
| Search | `hybrid_search`, `rerank_passages`, `multi_hop_context` |
| Text | `format_context`, `filter_context`, `normalize_text` |

### 4. AppState (`routes/state.py`)

Bridge giữa `index_and_run.py` và routes.

```python
from routes.state import get_app_state

state = get_app_state()
result = state.hybrid_search(query, kb_name)
llm = state.llm_loader()
```

---

## API Architecture

### Route Groups

| Prefix | Router | Endpoints |
|--------|--------|-----------|
| `/ask` | ask.py | 8 (sync, stream, classify, intents, sessions) |
| `/prompts` | prompts.py | 3 (list, get, reload) |
| `/api/v1/` | api_v1.py | 15 (health, metrics, KBs) |
| `/api/analytics/` | analytics.py | 6 (stats, timeseries) |
| `/kbs/` | knowledge_base.py | 8 (CRUD, build) |
| `/models/` | models.py | 5 (list, load) |
| `/debug/` | debug.py | 10 (sessions, trace) |
| `/system/` | system.py | 6 (config, status) |
| `/` | static | 5 (HTML, assets) |

### Response Format

**Success:**
```json
{
    "success": true,
    "data": {...},
    "timestamp": "2025-01-13T00:00:00"
}
```

**Pagination:**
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

**Error:**
```json
{
    "success": false,
    "error": {
        "code": "E001",
        "message": "Validation error",
        "details": {...}
    }
}
```

---

## Data Flow

### Indexing Flow

```
Documents (data/{kb}/)
    │
    ▼
┌─────────────────┐
│ Text Extraction │ (PDF, DOCX, TXT)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Chunking        │ (legal_chunk_article_based)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Embedding       │ (vietnamese-bi-encoder)
└─────────────────┘
    │
    ├──────────────────────┐
    ▼                      ▼
┌─────────────────┐   ┌─────────────────┐
│ FAISS Index     │   │ BM25 Index      │
│ (index/{kb}/)   │   │ (index/{kb}/)   │
└─────────────────┘   └─────────────────┘
```

### Query Flow

```
User Query
    │
    ▼
┌─────────────────┐
│ Validate & Clean │
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Cache Check     │ ──▶ Cache Hit ──▶ Return
└─────────────────┘
    │ Cache Miss
    ▼
┌─────────────────┐
│ Hybrid Search   │ (FAISS + BM25 parallel)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Rerank          │ (BGE cross-encoder)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Context Format  │ (token limit, dedup)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ LLM Generate    │ (Qwen2.5-3B)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Clean Response  │
└─────────────────┘
    │
    ▼
Return to User
```

---

## Model Architecture

### Models Used

| Model | Type | Format | Size |
|-------|------|--------|------|
| Qwen2.5-3B (default) | LLM | GGUF Q4_K_M | ~2GB |
| Gemma-4-E2B (v2.5.1+) | LLM | GGUF Q4_K_M | ~2.9GB |
| vietnamese-bi-encoder | Embedding | SentenceTransformer | ~500MB |
| bge-reranker-v2-m3 | Reranker | CrossEncoder | ~1.5GB |

**Model Selection:** Swap LLM models via `.env` `GGUF_PATH` variable. Configure context length with `CTX_LEN` (default: 16384).

### Model Loading (Lazy)

```python
# Models loaded on first use
@property
def llm(self):
    if self._llm is None:
        self._llm = self._llm_loader()
    return self._llm
```

---

## Deployment Architecture

### Docker Compose

```yaml
services:
  rag-app:
    build: .
    ports:
      - "8686:8686"
    volumes:
      - ./data:/app/data
      - ./models:/app/models
      - ./index:/app/index

  prometheus:  # Optional
    image: prom/prometheus
    profiles: ["monitoring"]

  grafana:     # Optional
    image: grafana/grafana
    profiles: ["monitoring"]
```

### Health Checks

| Endpoint | Type | Mô tả |
|----------|------|-------|
| `/api/v1/health` | Full | All components check |
| `/api/v1/health/live` | Liveness | Kubernetes liveness |
| `/api/v1/health/ready` | Readiness | Kubernetes readiness |

---

## Performance Optimizations (v2.3)

### Phase 1: Config Tuning
- `HYBRID_ALPHA`: 0.9 → 0.85
- `BM25_BOOST`: 0.7 → 0.5
- `MAX_CONTEXT_TOKENS`: 12000 → 8192

### Phase 2: Enhanced Caching
- Embedding cache (20000 entries)
- Rerank cache (50000 entries)
- Retrieval TTL (30 min)

### Phase 3: Reranker Optimization
- FP16 precision
- Batch size 16
- Max candidates 10

### Phase 4: LLM Optimization
- Batch size 4096
- Memory-mapped model
- Context 16384

### Phase 5: Parallel Search
- FAISS + BM25 parallel
- ThreadPoolExecutor (4 workers)

---

## Security Architecture

### Input Validation
- Pydantic Field validators
- Path traversal prevention
- Max length limits

### XSS Protection
- DOMPurify sanitization
- Offline libraries (no CDN)

### Authentication
- Currently: None (internal use)
- Planned: API key, OAuth

---

## Xem Thêm

- [codebase-summary.md](./codebase-summary.md) - Chi tiết modules
- [code-standards.md](./code-standards.md) - Coding conventions
- [API_REFERENCE.md](./API_REFERENCE.md) - API documentation
- [INSTALLATION.md](./INSTALLATION.md) - Hướng dẫn cài đặt
