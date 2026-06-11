# Kiến Trúc Hệ Thống - RAG Vietnamese CPU

**Phiên bản:** 2.6.0 | **Cập nhật:** 2026-05-18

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
│  routes/           │  Các API endpoints (88 total)              │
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
│  33 modules          │ │ (pipelines/) │ │ (adapters/)          │
├──────────────────────┤ ├──────────────┤ ├──────────────────────┤
│  config_values.py    │ │ base_pipeline│ │ langchain_adapter.py │
│  rag_context.py      │ │ general      │ │ HVHQRetriever        │
│  search.py           │ │ legal        │ │ HVHQRetrieverSimple  │
│  model_initializer   │ │ technical    │ └──────────────────────┘
│  pipeline_executor   │ │ comparison   │
│  app_factory.py      │ │ definition   │
│  semantic_router.py  │ └──────────────┘
│  (deprecated)        │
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
| 1 | Request Validation | Pydantic validators (AskReq + session_id) |
| 2 | Session Memory | Load conversation history |
| 3 | Intent Classification | Classify query intent → pick prompt template |
| 4 | Pipeline Selection | Route to specialized pipeline |
| 5 | Cache Check | Exact match + Semantic similarity |
| 6 | Query Processing | Normalize, expand, detect role/rank |
| 7 | Hybrid Search | FAISS (semantic) + BM25 (keyword) parallel |
| 8 | Role/Rank Boost | Boost theo role metadata |
| 9 | Reranking | BGE cross-encoder rerank |
| 10 | Intent Filter | filter_context_by_query_intent |
| 11 | Dedup | deduplicate_by_article_topic |
| 12 | Adaptive Select | adaptive_passage_selection (ADAPTIVE_RETRIEVAL=true) |
| 13 | Context Format | format_context_with_token_limit (3 chars/token) |
| 14 | Prompt Render | Apply template (Qwen3 → system_prompt_qwen3.txt) |
| 15 | LLM Generation | Generate answer with context |
| 16 | Response Clean | clean_response_text, strip &lt;think&gt; blocks |
| 17 | Response Validation | validate_and_retry_response: citations/hallucination/echo |
| 18 | Save Session | Store to conversation memory |

---

## RAG Accuracy Evaluation & Safe Retrieval Upgrades (May 2026)

```
golden catalog -> run_rag_accuracy_eval.py -> JSON/Markdown reports
                                      │
                                      ▼
contextual index / retry / expansion / validator flags
                                      │
                                      ▼
production /ask stays raw-first unless flags are enabled
```

### Evaluation

- Golden cases live under `tests/_golden/rag_accuracy/`.
- `scripts/run_rag_accuracy_eval.py --mode retrieval` measures top source hit,
  article hit, citation validity, not-found handling, retry/expansion counts,
  and validator action counts.
- Reports are written to the active plan reports directory. Current baseline is
  preserved at `article_hit=0.8421`, `citation_valid=0.8421`,
  `not_found_pass=1.0`.

### Rollout Flags

| Flag | Default | Rollback |
|------|---------|----------|
| `CONTEXTUAL_INDEXING_ENABLED` | `0` | Set `0` and rebuild index to use raw text only |
| `CONTEXTUAL_RERANKING_ENABLED` | `0` | Set `0` so reranker scores raw chunk text |
| `RETRIEVAL_RETRY_ENABLED` | `0` | Set `0` to disable low-confidence retry |
| `SELECTIVE_QUERY_EXPANSION_ENABLED` | `0` | Set `0` to disable rule variants |

### Validator Feedback

`validate_response_with_feedback()` returns the final answer plus bounded public
metadata. Sync and streaming paths expose only `attempted`, `final_action`,
`reasons`, and `grounded`. Streaming buffers content until validation completes;
if retry/fallback happens, clients receive only the final validated answer.

### LightRAG Gate

`experiments/lightrag_pilot/` contains a deterministic gate for optional future
graph retrieval work. It does not run in production and does not add a LightRAG
dependency. A pilot requires explicit approval after the gate report.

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
│  templates.yaml      │  9 YAML templates                        │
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
| qa_vi_qwen_rag | Qwen3 Vietnamese RAG |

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

### Semantic Router (`core/semantic_router.py`) — DEPRECATED, pending removal (Phase 4)

> **Dead in production.** The live `/ask` path runs through `routes/ask_pipeline.py::_do_retrieval` and `core/query.py::get_pipeline_config` (simple/complex), NOT through this router. Per-intent retrieval tuning is being moved inside `_do_retrieval` (Phase 3). The diagram and pipeline table below describe the legacy design only.

```
Query ──▶ IntentClassifier ──▶ SemanticRouter ──▶ Pipeline   (legacy, not on live path)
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

External RAG integration via LangChain. See [MODULES-routes.md](./MODULES-routes.md) for full API.

```python
from adapters.langchain_adapter import HVHQRetriever
retriever = HVHQRetriever(base_url="http://localhost:8686", kb="default", top_k=5)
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
| Advanced RAG | `USE_RAG_FUSION`, `USE_CRAG_EVALUATION`, `USE_GRAPH_RAG`, `CONTEXTUAL_INDEXING_ENABLED`, `CONTEXTUAL_RERANKING_ENABLED`, `RETRIEVAL_RETRY_ENABLED`, `SELECTIVE_QUERY_EXPANSION_ENABLED` |

**Hot-reload:** `get_config().reload()` đọc lại `.env` mà không cần restart server.

### 3. RAGContext (`core/rag_context.py`)

Dependency Injection container.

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
| `/ask` | ask.py | 9 (sync, stream, classify, intents, sessions) |
| `/prompts` | prompts.py | 3 (list, get, reload) |
| `/api/v1/` | api_v1.py | 13 (health, metrics, KBs, cache) |
| `/api/analytics/` | analytics.py | 8 (stats, timeseries, export) |
| `/kbs/` | knowledge_base.py | 13 (CRUD, build, migrate, upload) |
| `/models/` | models.py | 9 (list, load, performance) |
| `/debug/` | debug.py | 13 (sessions, trace, breakpoints) |
| `/config/` | system_config.py | 9 (get, set, backup, restore) |
| `/embedding/` `/migration/` | embedding_migration_routes.py | 5 |
| `/logging/` | logging_metrics_routes.py | 5 |
| `/system/` | system.py | 1 (status) |
| `/` | static | 5 HTML dashboards |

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

## Frontend Architecture

### Static Dashboards (5)

| File | Purpose |
|------|---------|
| index.html | Main chat UI |
| analytics.html | Usage analytics dashboard |
| logging_dashboard.html | Log viewer |
| rag_debug_dashboard.html | RAG debug viewer |
| enhanced_debug_dashboard.html | Enhanced debug session viewer |

**Offline JS deps:** `static/libs/marked.min.js` (Markdown parse), `static/libs/purify.min.js` (XSS sanitize). No CDN dependency.

### SSE Streaming Flow (`/ask/stream`)

```
Client                          Server (ask_streaming_handler.py)
  │                                        │
  │──── POST /ask/stream ─────────────────▶│
  │                                        │
  │◀─── event: metadata ───────────────────│  session_id, kb, context_length,
  │     (session_id, models, timing)       │  citations_count, retrieval_time
  │                                        │
  │◀─── event: content (×N) ──────────────│  validated chunks; if validator
  │     (content, tokens_so_far)           │  retries/fallbacks, only final
  │                                        │  validated answer is emitted
  │                                        │
  │◀─── event: complete ───────────────────│  answer, citations[], mode,
  │     (answer, citations, metrics)       │  session_id, debug (optional)
  │                                        │
  │  [on error] event: error ─────────────│  error, session_id
```

**Frontend render order:** Markdown parse (marked.js) → citation decoration → DOMPurify sanitize.

`<think>...</think>` blocks stripped server-side via state-machine before streaming tokens.

**ttft_bucket:** fast < 3s / normal < 8s / slow < 15s / critical >= 15s.

---

**Indexing:** Documents (PDF/DOCX/TXT) → Text Extraction → Chunking (`legal_chunk_article_based`) → Embedding → FAISS index + BM25 index (stored in `index/{kb}/`).

### Query Flow

```
User Query
    │
    ▼
┌─────────────────┐
│ Validate & Clean │  AskReq (session_id, kb, question, ...)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Cache Check     │ ──▶ Cache Hit ──▶ Return
└─────────────────┘
    │ Cache Miss
    ▼
┌─────────────────┐
│ Hybrid Search   │  FAISS + BM25 parallel (async_search.py)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Rerank          │  BGE cross-encoder
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Intent Filter   │  filter_context_by_query_intent
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Dedup           │  deduplicate_by_article_topic
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Adaptive Select │  adaptive_passage_selection (if ADAPTIVE_RETRIEVAL=true)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Context Format  │  format_context_with_token_limit (3 chars/token budget)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ LLM Generate    │  Qwen2.5-3B-Instruct (default)
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Validate & Retry│  validate_and_retry_response: citations/hallucination/echo
└─────────────────┘
    │
    ▼
Return to User
```

---

## Model Architecture

### Models Used

| Model | Type | Format | Size | Notes |
|-------|------|--------|------|-------|
| Qwen2.5-3B-Instruct-Q5_K_M (default) | LLM | GGUF | ~2.3GB | Default; strip_thinking=false |
| Vi-Qwen2 | LLM | GGUF | ~2GB | Vietnamese-tuned |
| Gemma-4-E2B | LLM | GGUF Q4_K_M | ~2.9GB | Alt option |
| vietnamese-bi-encoder | Embedding | SentenceTransformer | ~500MB | |
| bge-reranker-v2-m3 | Reranker | CrossEncoder | ~1.5GB | |

**Model Selection:** Swap LLM via `.env` `GGUF_PATH`. Per-model profiles in `core/config_values.py` `MODEL_PROFILES` (arcee-vylinh, vi-qwen2, qwen3) control temperature, max_tokens, repeat_penalty, strip_thinking, context_budget.

**MAX_TOKENS:** Per-model via MODEL_PROFILES (e.g. qwen3 = 1500). Falls back to `MAX_TOKENS` env var.

### Model Loading (Lazy)

Models loaded on first use via `@property` in `RAGContext`. KV cache quantization applied via `type_k`/`type_v`; falls back silently on `TypeError`/`ValueError`.

---

## Deployment Architecture

### Docker Compose

```yaml
services:
  rag-app:
    build: .
    ports: ["8686:8686"]
    volumes:
      - ./data:/app/data
      - ./models:/app/models
      - ./index:/app/index
  prometheus:  # Optional — profiles: ["monitoring"]
  grafana:     # Optional — profiles: ["monitoring"]
```

### Health Checks

| Endpoint | Type |
|----------|------|
| `/api/v1/health` | Full — all components |
| `/api/v1/health/live` | Kubernetes liveness |
| `/api/v1/health/ready` | Kubernetes readiness |

---

## Performance Optimizations

| Phase | Change | Value |
|-------|--------|-------|
| Config | HYBRID_ALPHA | 0.9 → 0.85 |
| Config | BM25_BOOST | 0.7 → 0.5 |
| Config | MAX_CONTEXT_TOKENS | 12000 → 8192 |
| Cache | Embedding cache | 20000 entries |
| Cache | Rerank cache | 50000 entries |
| Reranker | Precision | FP16, batch 16 |
| LLM | Batch size | 4096, mmap, ctx 16384 |
| Search | Parallel | FAISS+BM25 ThreadPoolExecutor (4 workers) |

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
