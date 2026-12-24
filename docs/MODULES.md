# Chi Tiết Các Module - Core

Tài liệu mô tả chi tiết các module core trong hệ thống RAG tiếng Việt.

---

## Mục Lục

**Documented (full detail):**
1. [config_values.py](#1-config_valuespy---ragconfig)
2. [rag_context.py](#2-rag_contextpy---ragcontext)
3. [search.py](#3-searchpy---search-engine)
4. [text_processing.py](#4-text_processingpy---text-utilities)
5. [chunking.py](#5-chunkingpy---document-chunking)
6. [query.py](#6-querypy---query-processing)
7. [responses.py](#7-responsespy---api-responses)
8. [health.py](#8-healthpy---health--metrics)
9. [prompt_manager.py](#9-prompt_managerpy---prompt-templates)

**Stub sections (public API reference):**
10. [context.py](#10-contextpy)
11. [pipeline_executor.py](#11-pipeline_executorpy)
12. [model_initializer.py](#12-model_initializerpy)
13. [response_validator.py](#13-response_validatorpy)
14. [app_factory.py](#14-app_factorypy)
15. [app_config.py](#15-app_configpy)
16. [cache.py](#16-cachepy)
17. [kb_manager.py](#17-kb_managerpy)
18. [semantic_router.py](#18-semantic_routerpy)
19. [intent_classifier.py](#19-intent_classifierpy)
20. [conversation_memory.py](#20-conversation_memorypy)
21. [rag_logger.py](#21-rag_loggerpy)
22. [rag_debugger.py](#22-rag_debuggerpy)
23. [rrf_fusion.py](#23-rrf_fusionpy)
24. [async_search.py](#24-async_searchpy)
25. [crag_evaluation.py](#25-crag_evaluationpy)
26. [embedding_rerank_cache.py](#26-embedding_rerank_cachepy)
27. [legal_graph.py](#27-legal_graphpy)
28. [model_performance_tracker.py](#28-model_performance_trackerpy)
29. [qa.py](#29-qapy)
30. [kb_utils.py](#30-kb_utilspy)
31. [model_loader.py](#31-model_loaderpy)
32. [config_helpers.py](#32-config_helperspy)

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

config = get_config()
print(config.ROOT)           # Path: thư mục gốc project
print(config.CTX_LEN)        # int: context length (default: 4096)
print(config.CHUNK_SIZE)     # int: kích thước chunk (default: 1200; legal subchunk=900)
```

#### Cấu hình tiêu biểu (đầy đủ xem [config-parameters-reference.md](./config-parameters-reference.md))

| Biến | Type | Default | Mô tả |
|------|------|---------|-------|
| `DATA_DIR` / `INDEX_DIR` / `MODELS_DIR` | Path | `./data`, `./index`, `./models` | Thư mục dữ liệu, chỉ mục, models |
| `RERANKER_PATH` | str | `models/reranker/bge-reranker-v2-m3` | Đường dẫn reranker (ONNX/ST) |
| `CTX_LEN` | int | `4096` | Context window size (8 GB RAM) |
| `LLM_N_BATCH` | int | `512` | Batch size inference |
| `LLM_USE_MLOCK` | bool | `false` | Không khóa RAM cứng |
| `HYBRID_ALPHA` / `BM25_BOOST` | float | `0.65` / `1.0` | Trọng số hybrid FAISS + BM25S |
| `HYBRID_POOL` | int | `50` | Pool size cho hybrid search |
| `CONTEXTUAL_INDEXING_ENABLED` | bool | `true` | Bật contextual indexing mặc định |
| `PARENT_CHILD_EXPANSION_ENABLED` | bool | `true` | Mở rộng về Điều gốc |
| `ADAPTIVE_FAST_PATH_ENABLED` | bool | `true` | Bỏ qua reranker khi đủ tin cậy |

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

**Mục đích:** Core search algorithms — hybrid search, multi-hop, context formatting, score normalization, role-rank boost. 617 LOC.

**Public API:**
```python
from core.search import (
    hybrid_search,                    # FAISS + BM25 combined search
    multi_hop_context,                # Decompose complex query → sub-searches → merge
    reorder_context,                  # "Lost in the Middle" mitigation
    format_context_with_token_limit,  # Format passages within token budget (3 chars/token)
    normalize_scores,                 # Min-max score normalization
)
```

`hybrid_search` signature:
```python
results = hybrid_search(
    query, kb_name, emb_model, index, bm25, metadata,
    top_k=10, hybrid_pool=100, alpha=0.7, session_id=None
)
# Returns: List[Dict] — content, score, source, chunk_id
```

---

## 4. `text_processing.py` - Text Utilities

**Mục đích:** Vietnamese text normalization, tokenization, LLM response post-processing pipeline. 1057 LOC.

**Public API:**
```python
from core.text_processing import (
    normalize_text,        # Unicode + whitespace normalization
    tokenize_vi,           # Vietnamese word tokenization
    clean_response_text,   # Strip hallucination, fix terms, enforce context compliance
    remove_think_blocks,   # Strip <think>...</think> via state-machine
)
```

---

## 5. `chunking.py` - Document Chunking

**Mục đích:** Fixed-size and legal article-based document chunking. 323 LOC.

**Public API:**
```python
from core.chunking import chunk_text, legal_chunk_article_based

chunks = chunk_text(text, chunk_size=512, overlap=50)
chunks = legal_chunk_article_based(text, preserve_articles=True)
# legal variant preserves điều/khoản structure, adds context headers
```

---

## 6. `query.py` - Query Processing

**Mục đích:** Query expansion, role/rank detection, complexity routing, query decomposition. 337 LOC.

**Public API:**
```python
from core.query import (
    expand_query,          # Add synonyms/variants
    detect_query_intent,   # Returns {type, topic}
    decompose_query,       # Split complex query → sub-queries via LLM
    detect_role_rank,      # Detect military role/rank mentions for boost
)
```

---

## 7. `responses.py` - API Responses

**Mục đích:** Standardized JSON response format for all API endpoints. 230 LOC.

**Public API:**
```python
from core.responses import (
    APIResponse, ErrorDetail, PaginatedResponse,
    APIError, ErrorCode,
    success_response, error_response, paginate,
    validation_error, not_found_error, internal_error,
)
```

Response shapes: `{success, data, error, timestamp}` / `{success, data, pagination, timestamp}`. See [system-architecture.md](./system-architecture.md) for full JSON examples.

---

## 8. `health.py` - Health & Metrics

**Mục đích:** Component health checks + Prometheus metrics. 328 LOC.

**Public API:**
```python
from core.health import HealthChecker, get_metrics, track_request_time

checker = HealthChecker(version="2.0")
result = checker.full_health_check({"llm": check_llm_fn, "db": check_db_fn})
# result.status: "healthy" | "degraded" | "unhealthy"
# result.components: Dict, result.system: {cpu, memory, disk}
```

#### Prometheus Metrics

```python
from core.health import get_metrics

metrics = get_metrics()
metrics.inc_counter("rag_requests_total", labels={"status": "success"})
metrics.set_gauge("rag_active_sessions", 5)
metrics.observe_histogram("rag_latency_seconds", 0.5)
text = metrics.get_metrics_text()   # Prometheus text format
data = metrics.get_metrics_dict()   # Dict format
```

#### Decorators

```python
from core.health import track_request_time

@track_request_time("rag_query")
def process_query(query: str):
    return do_processing(query)
```

---

## 9. `prompt_manager.py` - Prompt Templates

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
| `qa_legal` | Legal documents with citations | context, question, tail |
| `qa_technical` | Technical queries | context, question, tail |
| `qa_comparison` | Compare items | context, question, tail |
| `qa_with_history` | Multi-turn với history | history, context, question |
| `qa_strict` | Strict mode, chỉ trả lời khi có đủ thông tin | context, question |
| `qa_force_vietnamese` | Buộc trả lời tiếng Việt | context, question, tail |
| `qa_simple` | Simple streaming | context, question |
| `qa_vi_qwen_rag` | Qwen3 Vietnamese RAG | context, question, tail |

---

## Tài Liệu Liên Quan

- [MODULES-routes.md](./MODULES-routes.md) - Routes, adapters, pipelines
- [system-architecture.md](./system-architecture.md) - Tổng quan kiến trúc

---

## 10. `context.py`

**Mục đích:** Post-retrieval context refinement — filter by intent, dedup by article/topic, adaptive passage selection, passage compression. 576 LOC.

**Public API:**
```python
from core.context import (
    filter_context_by_query_intent,   # Remove passages irrelevant to detected intent
    deduplicate_by_article_topic,     # Dedup passages sharing same article/topic
    adaptive_passage_selection,       # Dynamic passage count based on query complexity
    compress_passages,                # Shorten individual passages to fit token budget
)
```

---

## 11. `pipeline_executor.py`

**Mục đích:** Orchestrates the full retrieval pipeline — hybrid search → rerank → context format. Thin wrapper used by ask.py. 507 LOC.

**Public API:**
```python
from core.pipeline_executor import (
    execute_hybrid_search,            # Run FAISS+BM25 with config defaults
    execute_rerank,                   # Run BGE reranker on candidates
    execute_format_context,           # format_context_with_token_limit wrapper
    get_context_budget_for_model,     # Return per-model token budget from MODEL_PROFILES
)
```

---

## 12. `model_initializer.py`

**Mục đích:** Thread-safe loading of LLM, embedding, and reranker models with KV-cache quantization and warmup. 354 LOC.

**Public API:**
```python
from core.model_initializer import (
    load_llm,           # Load GGUF LLM; applies type_k/type_v KV quant with fallback
    load_embedding,     # Load SentenceTransformer embedding model
    load_reranker,      # Load BGE CrossEncoder reranker
    warmup_model,       # Run dummy inference to pre-fill KV cache
)
```

KV quant fallback: catches `TypeError`/`ValueError` and retries without quant params.

---

## 13. `response_validator.py`

**Mục đích:** Validates LLM responses for citation accuracy, hallucination risk, and echo (repeating the question). Triggers retry or fallback. 430 LOC.

**Pattern:** Singleton

**Public API:**
```python
from core.response_validator import get_response_validator

validator = get_response_validator()
result = validator.validate_and_retry_response(
    response=llm_output,
    context=formatted_context,
    question=user_question,
    llm=llm_model,
    prompt=rendered_prompt,
)
# Returns: validated/retried response string
```

Checks: citation presence, hallucination markers, echo detection. Retries up to `VALIDATOR_MAX_RETRIES` times; falls back to safe response on repeated failure.

---

## 14. `app_factory.py`

**Mục đích:** Creates the FastAPI app instance, mounts static files, and registers all routers. 86 LOC.

**Public API:**
```python
from core.app_factory import create_app, register_routers

app = create_app()          # Returns configured FastAPI instance
register_routers(app)       # Includes all route modules
```

---

## 15. `app_config.py`

**Mục đích:** Persistent runtime configuration stored in `app_config.json`. Separate from `RAGConfig` (env-based). 347 LOC.

**Pattern:** Singleton

**Public API:**
```python
from core.app_config import get_app_config

cfg = get_app_config()
cfg.get("ui_theme", default="dark")
cfg.set("ui_theme", "light")
cfg.save()          # Persist to app_config.json
cfg.reset()         # Restore defaults
cfg.export()        # Returns dict snapshot
cfg.import_config(data)  # Bulk import
```

---

## 16. `cache.py`

**Mục đích:** Two-tier response cache — Layer 1: exact hash match (LRU, TTL 24h, 1000 entries); Layer 2: semantic similarity (embedding cosine > 0.88). 374 LOC.

**Pattern:** Singleton (`RAGCache`)

**Public API:**
```python
from core.cache import get_cache

cache = get_cache()
hit = cache.get(query, kb_name)          # Returns cached response or None
cache.set(query, kb_name, response)      # Store response
cache.get_stats()                        # Hit/miss counters
cache.clear()                            # Flush all entries
```

---

## 17. `kb_manager.py`

**Mục đích:** Knowledge Base CRUD, metadata management, and index path resolution. 597 LOC.

**Public API:**
```python
from core.kb_manager import get_kb_manager, KBMetadata

mgr = get_kb_manager()
mgr.list_kbs()                           # List all KB names
mgr.get_kb(kb_name)                      # Returns KBMetadata
mgr.create_kb(kb_name, description)      # Create new KB directory + metadata
mgr.delete_kb(kb_name)                   # Remove KB and index files
mgr.get_kb_stats(kb_name)               # Document count, index size, etc.
```

`KBMetadata` dataclass fields: `name`, `description`, `document_count`, `created_at`, `updated_at`, `embedding_model`.

---

## 18. `semantic_router.py` — REMOVED

The `semantic_router` + `pipelines/` layer was dead in production and has been
removed. The live `/ask` path runs through `routes/ask_pipeline.py::_do_retrieval`;
per-intent retrieval tuning is applied there via `core/query.py::get_intent_aware_config`,
and `core/intent_classifier.py` still drives prompt-template selection + metadata.

---

## 19. `intent_classifier.py`

**Mục đích:** Classifies query intent using keyword matching + embedding similarity. Returns intent name, confidence, matched keywords. 274 LOC.

**Pattern:** Singleton

**Public API:**
```python
from core.intent_classifier import get_intent_classifier

clf = get_intent_classifier()
result = clf.classify(query)
# Returns: {name, confidence, matched_keywords, prompt_template, search_config}

clf.reload()          # Hot-reload intent definitions
clf.get_intents()     # List all defined intents
```

---

## 20. `conversation_memory.py`

**Mục đích:** Multi-turn conversation history with sliding window (10 exchanges), session timeout (30 min), in-memory + disk persistence. 351 LOC.

**Pattern:** Singleton (`ConversationManager`)

**Public API:**
```python
from core.conversation_memory import get_conversation_manager

mgr = get_conversation_manager()
mgr.add_turn(session_id, question, answer)
history = mgr.get_history(session_id)     # List[{role, content, timestamp}]
mgr.clear_session(session_id)
stats = mgr.get_stats()                   # Active sessions, total turns
```

---

## 21. `rag_logger.py`

**Mục đích:** Structured logging by category (query, search, llm, cache, system) with hot-reload of log level. 315 LOC.

**Public API:**
```python
from core.rag_logger import get_rag_logger

logger = get_rag_logger()
logger.log_query(session_id, question, kb)
logger.log_search(session_id, results_count, elapsed)
logger.log_llm(session_id, tokens, elapsed)
logger.log_cache(session_id, hit=True)
logger.set_level("DEBUG")     # Hot-reload log level
logger.get_metrics()          # Per-category counters
```

---

## 22. `rag_debugger.py`

**Mục đích:** Step-level debug tracing with named breakpoints and session capture. 707 LOC.

**Public API:**
```python
from core.rag_debugger import rag_debugger

rag_debugger.breakpoint(
    "step_name",
    session_id=session_id,
    variable1=value1,
    execution_time=elapsed,   # 0 = auto-calculate from timestamps
)
rag_debugger.start_session(session_id)
rag_debugger.end_session(session_id)
rag_debugger.get_session(session_id)    # Returns full trace
rag_debugger.list_sessions()
rag_debugger.clear_sessions()
```

---

## 23. `rrf_fusion.py`

**Mục đích:** Reciprocal Rank Fusion — merges ranked lists from multiple search variants. 221 LOC.

**Public API:**
```python
from core.rrf_fusion import reciprocal_rank_fusion

merged = reciprocal_rank_fusion(
    ranked_lists,    # List[List[Dict]] — one list per query variant
    k=60,            # RRF constant (config: RRF_K)
    top_n=10,
)
```

---

## 24. `async_search.py`

**Mục đích:** Parallel FAISS + BM25 search using `ThreadPoolExecutor` (4 workers). Replaces the removed `async_utils.py`. 154 LOC.

**Public API:**
```python
from core.async_search import parallel_hybrid_search

results = await parallel_hybrid_search(
    query, kb_name, emb_model, index, bm25, metadata,
    top_k=10, alpha=0.85,
)
```

---

## 25. `crag_evaluation.py`

**Mục đích:** CRAG-lite quality evaluation — scores retrieval confidence and triggers re-retrieval when below threshold. 291 LOC.

**Config:** `USE_CRAG_EVALUATION=true`, `CRAG_THRESHOLD=0.5`

**Public API:**
```python
from core.crag_evaluation import evaluate_retrieval_quality

score, should_retry = evaluate_retrieval_quality(
    query, passages, threshold=0.5
)
```

---

## 26. `embedding_rerank_cache.py`

**Mục đích:** LRU caches for embedding vectors (5000 entries) and rerank scores (10000 entries). 192 LOC.

**Public API:**
```python
from core.embedding_rerank_cache import get_embedding_cache, get_rerank_cache

emb_cache = get_embedding_cache()
emb_cache.get(text)           # Returns cached vector or None
emb_cache.set(text, vector)

rerank_cache = get_rerank_cache()
rerank_cache.get(query, passage)
rerank_cache.set(query, passage, score)
```

---

## 27. `legal_graph.py`

**Mục đích:** Graph RAG — builds and traverses a document graph for legal texts, merging graph-traversal results with vector search. 475 LOC.

**Config:** `USE_GRAPH_RAG=true`, `GRAPH_HOPS=2`, `GRAPH_TOP_K=5`

**Public API:**
```python
from core.legal_graph import get_legal_graph

graph = get_legal_graph(kb_name)
graph.build(chunks)                          # Build graph from chunks
results = graph.traverse(query, hops=2)      # BFS/DFS traversal
merged = graph.merge_with_vector(query, vector_results)
```

---

## 28. `model_performance_tracker.py`

**Mục đích:** Tracks model load time, inference latency, token throughput per model. 472 LOC.

**Pattern:** Singleton

**Public API:**
```python
from core.model_performance_tracker import get_model_tracker

tracker = get_model_tracker()
tracker.record_load(model_id, elapsed_s)
tracker.record_inference(model_id, tokens, elapsed_s)
tracker.get_stats(model_id)       # avg latency, throughput, call count
tracker.compare_models()          # Side-by-side comparison dict
tracker.get_trends(model_id)      # Time-series data
```

---

## 29. `qa.py`

**Mục đích:** Canonical QA via embedding similarity — finds the best matching Q&A pair from a curated set. 40 LOC.

**Public API:**
```python
from core.qa import find_canonical_answer

answer, score = find_canonical_answer(query, qa_pairs, emb_model, threshold=0.85)
# Returns (answer_str, similarity_score) or (None, 0.0) if below threshold
```

---

## 30. `kb_utils.py`

**Mục đích:** KB path and index helper utilities — resolves file paths for FAISS/BM25 index files and metadata. 193 LOC.

**Public API:**
```python
from core.kb_utils import (
    get_kb_index_path,       # Returns Path to FAISS index file
    get_kb_bm25_path,        # Returns Path to BM25 pickle
    get_kb_metadata_path,    # Returns Path to metadata JSON
    kb_exists,               # bool check
    list_kb_names,           # List all KB dirs under INDEX_DIR
)
```

---

## 31. `model_loader.py`

**Mục đích:** Embedding model path normalization — resolves model name to local path or HuggingFace ID. 39 LOC.

**Public API:**
```python
from core.model_loader import resolve_embedding_model_path

path = resolve_embedding_model_path(model_name_or_path)
# Returns: str — local path if exists, else HF model ID
```

---

## 32. `config_helpers.py`

**Mục đích:** Safe type-coercion helpers for reading environment variables and resolving `MODEL_PROFILES` targets (`resolve_model_profile_target()`). 93 LOC.

**Public API:**
```python
from core.config_helpers import (
    safe_int,                    # int(env_var) with default + inline comment strip
    safe_float,                  # float(env_var) with default
    safe_float_range,            # float clamped to [min_val, max_val]
    safe_bool,                   # "true"/"1"/"yes" → True
    safe_str,                    # str with default
    load_text_file,              # Read text file, return "" on missing
    resolve_model_profile_target # Resolve LLM_MODEL_PROFILE / LLM_MODEL_NAME / path
)
```

---

## V7.1 Modules (Zero-PyTorch, Retrieval & Security)

> Ghi chú: `18. semantic_router.py` đã bị gỡ khỏi codebase; intent routing hiện chạy trong `routes/ask_pipeline.py` qua `core/query.py::get_intent_aware_config`.

| Module | LOC | Symbols / Vai trò chính |
|--------|-----|-------------------------|
| `core/onnx_embedding.py` | 279 | `OnnxInt8Embedding`, `has_onnx_model`, `resolve_onnx_model_file` — dynamic padding, `ORT_SEQUENTIAL`, `allow_spinning="0"`, `ORT_NUM_THREADS`, `ORT_DISABLE_MEM_ARENA` |
| `core/onnx_reranker.py` | 109 | `OnnxInt8Reranker` — length-sorted micro-batching (`batch_size=4`), không cần PyTorch/`FlagEmbedding` |
| `core/bm25_index.py` | 157 | `BM25SIndex` (`bm25s`, `mmap=True`, `allow_pickle=False`), `tokenize_vi_dual` (`đ→d`) |
| `core/llama_server_client.py` | 233 | `LlamaServerClient` (`cache_prompt: True`, split `httpx.Timeout`/`Limits`), `build_llama_server_command`, `validate_llama_server_url()` |
| `core/parent_child_expander.py` | 292 | `expand_to_parent_articles(..., query=...)` — mở rộng đoạn con về Điều gốc theo `PARENT_CHILD_MAX_CHARS` / `PARENT_CHILD_MAX_SIBLINGS` |
| `core/adaptive_fast_path.py` | 163 | `evaluate_fast_path`, `apply_fast_path_scores` — bỏ qua reranker khi độ tin cậy cao |
| `core/auth.py` | 102 | `require_admin`, `validate_token_strength`, so sánh SHA-256 constant-time |
| `core/upload_safety.py` | 235 | `save_upload_safely`, ZIP-bomb guard (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, đếm byte giải nén thật, chặn `compress_size==0`) |


