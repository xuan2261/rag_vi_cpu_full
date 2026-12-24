# Kiến Trúc Hệ Thống - RAG Vietnamese CPU (Zero-PyTorch)

**Phiên bản:** V7.1 | **Cập nhật:** 2026-12-24

---

## Tổng Quan

Hệ thống RAG (Retrieval-Augmented Generation) tiếng Việt tối ưu cho **CPU Windows 10/11 LAN 8 GB RAM**, chạy hoàn toàn **offline**, không phụ thuộc PyTorch/`transformers`/`FlagEmbedding`.

```text
┌──────────────────────────────────────────────────────────────────┐
│                     Frontend (static/)                           │
│        index.html, analytics.html, enhanced_debug_dashboard      │
│          (Chart.js, Marked.js, DOMPurify 3.5.1 offline)          │
└───────────────────────────────┬──────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────┐
│               FastAPI App (core/app_factory.py)                  │
│   13 routers | Security headers (nosniff, DENY, no-referrer)     │
│   require_admin (Bearer SHA-256) | Rate limit (SQLite)           │
└───────────────────────────────┬──────────────────────────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
┌───────────────────┐  ┌──────────────────┐  ┌────────────────────┐
│   Core Engine     │  │  Zero-PyTorch    │  │  Sidecar / Index   │
│  94 .py modules   │  │   ONNX Runtime   │  │                    │
├───────────────────┤  ├──────────────────┤  ├────────────────────┤
│ onnx_embedding.py │  │ INT8 Embedding   │  │ llama-server.exe   │
│ onnx_reranker.py  │  │ (dynamic pad,    │  │ (-ctk/-ctv q8_0,   │
│ bm25_index.py     │  │  ORT_SEQUENTIAL) │  │  cache_prompt:true)│
│ llama_server_     │  │ INT8 Reranker    │  ├────────────────────┤
│   client.py       │  │ (micro-batch=4)  │  │ FAISS (.faiss)     │
│ parent_child_     │  │                  │  │ BM25S (.bm25s/,    │
│   expander.py     │  │                  │  │  mmap, no pickle)  │
│ adaptive_fast_    │  │                  │  │ metadata JSON      │
│   path.py         │  │                  │  │                    │
└───────────────────┘  └──────────────────┘  └────────────────────┘
```

---

## Luồng Xử Lý Query (V7.1)

```text
Client (/ask hoặc /ask/stream)
  └─▶ Validate input + SQLite rate limit
  └─▶ Single Query Encode (dùng chung xuyên suốt)
        ├─▶ RAGCache (sync + stream, cô lập cache_scope)
        ├─▶ resolve_kb (tái sử dụng EmbeddingCache khi kb="auto")
        ├─▶ Canonical QA
        └─▶ Parallel Hybrid Search: FAISS + BM25S mmap (đ→d)
              └─▶ Weighted RRF + title-scoped role/rank boost (bỏ khi comparison/multi-hop)
              └─▶ Adaptive Fast-Path (bỏ qua ONNX reranker nếu tin cậy cao)
              └─▶ Parent-Child Expansion (query-aware về Điều gốc)
              └─▶ Dedup / Compression / Format (kept_items_out 1-1 citation)
              └─▶ llama-server sidecar hoặc call_llm_locked() (llama_cpp)
              └─▶ Response Validator + nh3 / _StreamingSanitizer
              └─▶ Save RAGCache + Conversation Memory + Metrics
```

---

## RAG Accuracy Evaluation & V7.1 Rollout Flags

- **Golden catalog (68 câu):** `tests/_golden/rag_accuracy/catalog_v7_extended.json` (61 câu dương + 7 câu âm tính).
- **Benchmark runner:** [`scripts/benchmark_v7.py`](../scripts/benchmark_v7.py) (`--mode offline-bm25s` và `--mode full`).
- **Kết quả offline V7.1 đã kiểm chứng:**

| Profile | Article Hit | MRR | Must Contain | Top1 MustNC | Not Found | P50 / P95 | RSS |
|---------|-------------|-----|--------------|-------------|-----------|-----------|-----|
| `bm25s_only` | `0.9344` | `0.8243` | `0.7869` | `0.9836` | `1.0000` | `0.47 / 0.60 ms` | `65.66 MB` |
| `bm25s_parent_child` | `0.9344` | `0.8270` | `0.8525` | `0.9508` | `1.0000` | `1.90 / 7.17 ms` | `66.27 MB` |
| `hybrid_fast_path` | **`0.9672`** | **`0.8811`** | **`0.8852`** | `0.9836` | `1.0000` | `2.50 / 3.75 ms` | `66.69 MB` |

### V7.1 Rollout Flags (đọc trong `core/config_values.py` & `index_and_run.py`)

| Flag | Default V7.1 | Rollback / Ghi chú |
|------|--------------|--------------------|
| `CONTEXTUAL_INDEXING_ENABLED` | `true` | Đặt `false` và rebuild index nếu muốn raw-only |
| `CONTEXTUAL_RERANKING_ENABLED` | `false` | Giữ `false` để reranker chấm văn bản gốc |
| `PARENT_CHILD_EXPANSION_ENABLED` | `true` | Đặt `false` để tắt mở rộng Điều gốc |
| `ADAPTIVE_FAST_PATH_ENABLED` | `true` | Đặt `false` để luôn chạy reranker |
| `ALLOW_LEGACY_BM25_PICKLE` | `0` | Fail-closed; chỉ đặt `1` tạm khi chưa rebuild `.bm25s` |
| `RETRIEVAL_RETRY_ENABLED` | `false` | Retry retrieval 1 lần khi điểm thấp |
| `SELECTIVE_QUERY_EXPANSION_ENABLED` | `false` | Sinh biến thể query rule-based khi retry |

### LightRAG Gate

`experiments/lightrag_pilot/` chứa gate thử nghiệm graph retrieval tách biệt, không nằm trên đường `/ask` production.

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

### Per-Intent Retrieval Tuning (`core/query.py::get_intent_aware_config`)

The legacy `semantic_router` + `pipelines/` layer was dead in production and has
been **removed**. The live `/ask` path runs through `routes/ask_pipeline.py::_do_retrieval`
and `core/query.py` (complexity-based `get_pipeline_config`, optionally overridden
by `get_intent_aware_config`). A request is classified once; a corpus-backed intent
above the confidence floor overrides alpha/top_k, otherwise the complexity default
stands.

| Intent | Template | Alpha | Top-K | Use Case |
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
retriever = HVHQRetriever(base_url="http://localhost:8000", kb="default", top_k=5)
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
| Server | `PORT=8000`, `HOST=0.0.0.0` |
| LLM Runtime | `CTX_LEN=4096`, `N_THREADS=<physical cores>`, `LLM_N_BATCH=512`, `LLM_USE_MLOCK=false` |
| LLM Generation | `TEMPERATURE=0.1`, `TOP_P=0.9`, `MAX_TOKENS=1500` |
| Hybrid Search | `HYBRID_ALPHA=0.65`, `BM25_BOOST=1.0`, `HYBRID_POOL=50` |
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

## Model Architecture (V7.1)

| Model | Type | Format | Ghi chú |
|-------|------|--------|---------|
| `Qwen3.5-2B-Instruct-Q4_K_M` | LLM | GGUF (~1.3–1.6 GB) | Khuyến nghị cho 8 GB RAM (profile `qwen3`, `temp=0.2`, `max_tokens=1024`, `strip_thinking=true`) |
| `Qwen2.5-3B-Instruct-Q4_K_M` | LLM | GGUF (~2.0 GB) | Default `GGUF_PATH` legacy |
| `vietnamese-bi-encoder-onnx` | Embedding | ONNX INT8 (~130 MB) | Zero-PyTorch (`core/onnx_embedding.py`, `tokenizer.json` bắt buộc) |
| `bge-reranker-v2-m3-onnx` | Reranker | ONNX INT8 (~570 MB) | Micro-batching `batch_size=4` (`core/onnx_reranker.py`) |

**Model Selection:** cấu hình qua `.env` (`LLM_BACKEND`, `LLAMA_SERVER_URL`, `LLM_MODEL_PROFILE`, `EMB_MODEL`, `RERANKER_PATH`) hoặc `POST /models/change` (admin).

---

## Deployment Architecture

### Docker Compose (Zero-PyTorch)

`Dockerfile` dùng multi-stage `python:3.11-slim` cài `requirements-zero-torch.txt` (không PyTorch, chỉ `libgomp1`, non-root `appuser`), lắng nghe port `8000`. Monitoring profile (`prometheus` + `grafana`) yêu cầu đặt `GF_SECURITY_ADMIN_PASSWORD` trong `.env`.

### Health Checks

| Endpoint | Auth | Type |
|----------|------|------|
| `/api/v1/health/live` | Public | Kubernetes liveness |
| `/api/v1/health/ready` | Public | Readiness (trả `503` khi `llama-server`/model lỗi) |
| `/api/v1/health` | Admin | Full component health check |

---

## Performance Optimizations (8 GB RAM CPU)

Xem bảng mặc định đầy đủ tại [config-parameters-reference.md](./config-parameters-reference.md). Điểm nổi bật: `CTX_LEN=4096`, `LLM_N_BATCH=512`, `LLM_USE_MLOCK=false`, `LLM_KV_CACHE_TYPE=q8_0`, `HYBRID_ALPHA=0.65`, `BM25_BOOST=1.0`, `RERANKER_MAX_CANDIDATES=10`, `MAX_CONTEXT_TOKENS=2048`, caches `500/2000/5000`, dynamic padding & length-sorted micro-batching (`batch_size=4`), `ORT_SEQUENTIAL`, `allow_spinning="0"`.

---

## Security Architecture

- **Auth:** `require_admin` (`Authorization: Bearer <HVHQ_ADMIN_TOKEN>`, SHA-256 constant-time) bảo vệ mọi mutation & endpoint quản trị. `GET /models` công khai nhưng ẩn đường dẫn tuyệt đối. *(Lưu ý đang hoãn: UI Bearer Auth trong `static/*.html`.)*
- **Input / Index / Upload:** `ALLOW_LEGACY_BM25_PICKLE=0` (fail-closed), regex `kb_name`, SSRF allowlist `LLAMA_SERVER_ALLOWED_HOSTS`, ZIP-bomb guard (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, real decompressed bytes), `/upload` chỉ trả basename.
- **XSS & Headers:** `nh3` (`sanitize_answer`), `_StreamingSanitizer` tag-aware cho SSE, `DOMPurify 3.5.1` offline, security headers (`nosniff`, `DENY`, `no-referrer`).
- **Rate Limit:** SQLite sliding window, trả `503` khi DB locked.

---

## Xem Thêm

- [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md) - Checklist triển khai offline Windows 8 GB RAM
- [codebase-summary.md](./codebase-summary.md) - Chi tiết modules
- [config-parameters-reference.md](./config-parameters-reference.md) - Tham số cấu hình V7.1
- [API_REFERENCE.md](./API_REFERENCE.md) - API documentation
- [INSTALLATION.md](./INSTALLATION.md) - Hướng dẫn cài đặt
