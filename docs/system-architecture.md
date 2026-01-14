# Kiến Trúc Hệ Thống - RAG Vietnamese CPU

**Phiên bản:** 2.3.0 | **Cập nhật:** 2025-01-13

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
│                     (index_and_run.py)                          │
├─────────────────────────────────────────────────────────────────┤
│  routes/           │  Các API endpoints (57 total)              │
│  ├── ask.py        │  /ask, /ask/stream - Hỏi đáp RAG          │
│  ├── api_v1.py     │  /api/v1/* - Versioned API                │
│  ├── analytics.py  │  /api/analytics/* - Thống kê              │
│  ├── debug.py      │  /debug/* - Debug và tracing              │
│  ├── knowledge_base│  /kbs/* - Quản lý knowledge base          │
│  ├── models.py     │  /models/* - Quản lý models               │
│  └── system.py     │  /system/* - Thông tin hệ thống           │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Core Engine (core/)                       │
├─────────────────────────────────────────────────────────────────┤
│  config_values.py  │  RAGConfig - Cấu hình singleton            │
│  rag_context.py    │  RAGContext - Dependency Injection         │
│  search.py         │  Hybrid Search, Multi-hop, Reranking       │
│  async_search.py   │  Parallel FAISS+BM25 search (v2.3)         │
│  rrf_fusion.py     │  RRF Fusion multi-query (v2.3)             │
│  crag_evaluation.py│  CRAG-lite evaluation (v2.3)               │
│  legal_graph.py    │  Graph RAG cho legal docs (v2.3)           │
│  cache.py          │  Multi-tier caching (v2.3)                 │
│  text_processing.py│  Xử lý văn bản tiếng Việt                  │
│  responses.py      │  Standard API responses                    │
│  health.py         │  Health checks & Prometheus metrics        │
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
                           ┌──────────┼──────────┐
                           ▼          ▼          ▼
                      ┌─────────┐ ┌─────────┐ ┌─────────┐
                      │ FAISS   │ │ BM25    │ │ Rerank  │
                      │ Semantic│ │ Keyword │ │ Results │
                      └─────────┘ └─────────┘ └─────────┘
```

### Chi Tiết Từng Bước

| Step | Component | Mô tả |
|------|-----------|-------|
| 1 | Request Validation | Pydantic validators (AskReq) |
| 2 | Cache Check | Exact match + Semantic similarity |
| 3 | Query Processing | Normalize, expand, detect intent |
| 4 | Hybrid Search | FAISS (semantic) + BM25 (keyword) |
| 5 | Role/Rank Boost | Boost theo role metadata |
| 6 | Reranking | BGE cross-encoder rerank |
| 7 | Context Format | Token limit, dedup |
| 8 | LLM Generation | Generate answer with context |
| 9 | Response Clean | Clean, validate response |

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
- Initialize logging (rag_logger, rag_debugger)
- Load models (LLM, Embedding, Reranker)
- Initialize AppState with dependencies
- Mount static files and routers
- Start FastAPI server

**CLI Options:**
```bash
python index_and_run.py                    # Run server
python index_and_run.py --build-index      # Build index
python index_and_run.py --build-index --kb default  # Build specific KB
```

### 2. RAGConfig (`core/config_values.py`)

Singleton class quản lý tất cả configuration từ environment.

**Key Config Groups:**

| Group | Examples |
|-------|----------|
| Server | `PORT=8000`, `HOST=0.0.0.0` |
| LLM | `CTX_LEN=8192`, `MAX_TOKENS=600` |
| Hybrid Search | `HYBRID_ALPHA=0.75`, `BM25_BOOST=1.0` |
| Cache | `CACHE_ENABLED=true`, `CACHE_SEMANTIC_THRESHOLD=0.88` |
| Advanced RAG | `USE_RAG_FUSION`, `USE_CRAG_EVALUATION`, `USE_GRAPH_RAG` |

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
| `/ask` | ask.py | 2 (sync, stream) |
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
| Qwen2.5-3B | LLM | GGUF Q4_K_M | ~2GB |
| vietnamese-bi-encoder | Embedding | SentenceTransformer | ~500MB |
| bge-reranker-v2-m3 | Reranker | CrossEncoder | ~1.5GB |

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
      - "8000:8000"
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
- `HYBRID_ALPHA`: 0.9 → 0.75
- `BM25_BOOST`: 0.7 → 1.0
- `MAX_CONTEXT_TOKENS`: 12000 → 6144

### Phase 2: Enhanced Caching
- Embedding cache (5000 entries)
- Rerank cache (10000 entries)
- Retrieval TTL (30 min)

### Phase 3: Reranker Optimization
- FP16 precision
- Batch size 8
- Max candidates 4

### Phase 4: LLM Optimization
- Batch size 512
- Memory-mapped model
- Context 8192

### Phase 5: Parallel Search
- FAISS + BM25 parallel
- ThreadPoolExecutor (2 workers)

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
