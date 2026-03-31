# Changelog - Lịch Sử Thay Đổi

Tất cả các thay đổi đáng chú ý của dự án được ghi lại trong file này.

---

## [Unreleased]

### Đang phát triển
- Performance monitoring và optimization
- Advanced caching strategies

---

## [2.5.0-patch1] - 2025-02-09

### Config Unification Refactor & Response Validator

#### Changed (Thay đổi)

##### `core/config_values.py` - Config Unification
- **Refactor**: Hợp nhất 5 nguồn config (core/config.py, index_and_run.py, config_manager.py, utils, routes) thành RAGConfig singleton duy nhất
- Helper functions tách riêng sang `core/config_helpers.py` (DRY)
- Cập nhật config defaults cho production (80GB RAM server):
  - `LLM_N_BATCH`: 512 → 4096
  - `CACHE_EMBEDDING_SIZE`: 5000 → 20000
  - `CACHE_RERANK_SIZE`: 10000 → 50000
  - `RERANKER_BATCH_SIZE`: 8 → 16
  - `PARALLEL_SEARCH_WORKERS`: 2 → 4

##### `core/config_helpers.py` (New)
- Extracted DRY helper functions: `safe_int`, `safe_float`, `safe_float_range`, `safe_bool`, `safe_str`, `load_text_file`
- Supports inline comment stripping (`value.split("#")[0]`)

#### Added (Thêm mới)

##### `core/response_validator.py` (New - 175 LOC)
- **`ValidationResult` dataclass** - Kết quả validation (is_valid, citations, format, hallucination_risk)
- **`ResponseValidator` class** - Validate LLM responses for quality
  - Citation checking (regex `[N]` pattern)
  - Structured format checking (Vietnamese headers)
  - Hallucination risk assessment (low/medium/high)
  - "Not found" response detection
- **`get_response_validator()`** - Thread-safe singleton accessor
- **`reset_response_validator()`** - Reset for testing

##### `tests/test_response_validator.py` (New)
- Unit tests for ResponseValidator

#### Commits
- `ca055ba` - docs: update config architecture after unification refactor
- `78d0a2b` - refactor(config): unify 5 config sources into RAGConfig singleton

**Test Results:** 311 tests collected

---

## [2.5.0] - 2025-01-14

### RAG v2.5 Release - Major Feature Update

**Version 2.5.0** la ban phat hanh chinh thuc voi 4 tinh nang moi:

| Phase | Feature | Status |
|-------|---------|--------|
| Phase 1 | Prompt Templates | ✅ Done |
| Phase 2 | Conversation Memory | ✅ Done |
| Phase 3 | LangChain Adapter | ✅ Done |
| Phase 4 | Semantic Router | ✅ Done |

**Test Results:** 292 passed, 2 skipped

---

## [2.5.0-rc2] - 2025-01-14

### RAG v2.5 Phase 4: Semantic Router

Phien ban nay them Semantic Router de dinh tuyen query den pipeline phu hop dua tren intent classification.

### Added (Them moi)

#### Intent Classification (`core/intent_classifier.py`)

- **`Intent` dataclass** - Dinh nghia intent voi keywords, pipeline, search_config
- **`ClassificationResult` dataclass** - Ket qua phan loai voi confidence score
- **`IntentClassifier` class** - Phan loai query dua tren keyword matching
  - Vietnamese diacritics support (loai bo dau khi matching)
  - Configurable confidence threshold (default: 0.2)
  - Hot-reload capability
- **Helper functions:**
  - `get_intent_classifier()` - Singleton accessor
  - `reset_intent_classifier()` - Reset for testing

#### Semantic Router (`core/semantic_router.py`)

- **`RouteResult` dataclass** - Ket qua routing voi response va metadata
- **`SemanticRouter` class** - Dinh tuyen query den pipeline
  - Auto-register 5 default pipelines
  - Integration voi ConversationMemory
  - `route()` - Route va execute pipeline
  - `classify_only()` - Phan loai khong execute
  - `get_stats()` - Router statistics
  - `reload_config()` - Hot-reload
- **Helper functions:**
  - `get_semantic_router()` - Singleton accessor
  - `reset_semantic_router()` - Reset for testing

#### Pipelines Package (`pipelines/`)

- **`pipelines/__init__.py`** - Package exports
- **`pipelines/base_pipeline.py`** - `execute_rag_pipeline()` common logic
- **`pipelines/legal_pipeline.py`** - Cau hoi phap luat (alpha=0.7, top_k=8)
- **`pipelines/technical_pipeline.py`** - Cau hoi ky thuat (alpha=0.8, top_k=6)
- **`pipelines/comparison_pipeline.py`** - So sanh (alpha=0.75, top_k=10)
- **`pipelines/definition_pipeline.py`** - Dinh nghia (alpha=0.85, top_k=4)
- **`pipelines/general_pipeline.py`** - Mac dinh (alpha=0.75, top_k=5)

#### Intent Configuration (`config/intents.yaml`)

- 5 intent definitions: legal, technical, comparison, definition, general
- Configurable keywords per intent
- Search parameters per intent (alpha, top_k, use_rerank)
- Routing config (default_intent, confidence_threshold)

#### New API Endpoint

- **`POST /ask/classify`** - Phan loai intent khong execute pipeline
  - Input: `{question: string}`
  - Output: intent, confidence, matched_keywords, pipeline, search_config

#### New Prompt Templates (`prompts/templates.yaml`)

- **`qa_legal`** - Template cho cau hoi phap luat voi trich dan chinh xac
- **`qa_technical`** - Template cho cau hoi ky thuat voi giai thich chi tiet
- **`qa_comparison`** - Template cho cau hoi so sanh

### Changed (Thay doi)

#### `routes/ask.py`

- Import `get_intent_classifier`
- **`/ask` response** - Them `intent` field voi classification result
- **`POST /ask/classify`** - New endpoint for intent classification

#### `routes/state.py`

- Them `_semantic_router` va `_intent_classifier` fields
- Them `set_semantic_router()`, `set_intent_classifier()` setters
- Them getters cho semantic router

### Features

#### Intent-Based Query Routing

```python
from core.semantic_router import get_semantic_router

router = get_semantic_router()
result = router.route(query="Dieu 15 quy dinh gi?", kb_name="default")
# result.intent = "legal"
# result.pipeline_name = "legal"
# result.response = "Theo Dieu 15..."
```

#### Keyword Matching voi Vietnamese Support

```python
from core.intent_classifier import get_intent_classifier

classifier = get_intent_classifier()

# Both match "dieu" keyword
classifier.classify("Điều 15 là gì?")  # -> legal, conf=0.5
classifier.classify("Dieu 15 la gi?")  # -> legal, conf=0.5
```

#### Optimized Search per Intent

| Intent | alpha | top_k | Template |
|--------|-------|-------|----------|
| legal | 0.7 | 8 | qa_legal |
| technical | 0.8 | 6 | qa_technical |
| comparison | 0.75 | 10 | qa_comparison |
| definition | 0.85 | 4 | qa_default |
| general | 0.75 | 5 | qa_default |

### Backward Compatibility

- `intent` field in `/ask` response is optional - clients can ignore
- Existing queries work without changes
- Default pipeline handles unclassified queries

---

## [2.5.0-rc1] - 2025-01-14

### RAG v2.5 Phase 3: LangChain Adapter

Phiên bản này thêm LangChain adapter cho tích hợp với LangChain ecosystem.

### Added (Thêm mới)

#### Adapters Package (`adapters/`)

- **`adapters/__init__.py`** - Package exports
- **`adapters/langchain_adapter.py`** (~360 LOC) - LangChain integration
  - `HVHQRetriever` - LangChain BaseRetriever implementation
  - `HVHQRetrieverSimple` - Fallback khi không có LangChain
  - `HVHQDocument` - Document dataclass cho simple mode
  - `get_retriever()` - Factory function auto-select retriever
  - `is_langchain_available()` - Check LangChain availability
  - `_validate_kb_name()` - Security validation

#### Examples

- **`examples/langchain_integration.py`** - Usage examples
  - Basic retrieval example
  - LangChain QA chain example
  - External system integration example

#### Documentation

- **`docs/langchain-integration.md`** - Usage guide

### Features

#### Optional LangChain Dependency

```python
# Check availability
from adapters import is_langchain_available
if is_langchain_available():
    from adapters import HVHQRetriever
```

#### LangChain-Compatible Retriever

```python
from adapters import HVHQRetriever

retriever = HVHQRetriever(kb_name="default", top_k=5)
docs = retriever.get_relevant_documents("Dieu 15 la gi?")

# With chains
from langchain.chains import RetrievalQA
chain = RetrievalQA.from_chain_type(llm=llm, retriever=retriever)
```

#### Graceful Degradation

```python
from adapters import get_retriever

# Auto-selects HVHQRetriever or HVHQRetrieverSimple
retriever = get_retriever(kb_name="default")
docs = retriever.retrieve("query")
```

#### Security - kb_name Validation

```python
# Prevents path traversal attacks
get_retriever(kb_name="../etc/passwd")  # ValueError
get_retriever(kb_name="kb/../../")      # ValueError

# Allowed: alphanumeric, underscore, hyphen only
get_retriever(kb_name="legal_docs")     # OK
get_retriever(kb_name="kb-2024")        # OK
```

### Technical Details

#### Retriever Parameters

| Parameter | Type | Default | Range |
|-----------|------|---------|-------|
| `kb_name` | str | "default" | alphanumeric, `_`, `-` |
| `top_k` | int | 5 | 1-50 |
| `use_rerank` | bool | True | - |
| `hybrid_alpha` | float | 0.75 | 0.0-1.0 |

#### Document Metadata

```python
{
    "source": "file.txt",
    "score": 0.95,
    "article": "Điều 15",
    "kb_name": "default"
}
```

---

## [2.5.0-beta] - 2025-01-14

### RAG v2.5 Phase 2: Conversation Memory Integration

Phiên bản này thêm hệ thống quản lý conversation memory cho multi-turn chat với sliding window và auto-cleanup.

### Added (Thêm mới)

#### Conversation Memory Module (`core/conversation_memory.py`)

- **`Message` dataclass** - Đại diện một tin nhắn (role, content, timestamp)
- **`ConversationSession` class** - Session với sliding window history
  - `add_exchange()` - Thêm cặp user/assistant message
  - `get_context()` - Lấy history formatted cho prompt injection
  - `is_expired()` - Kiểm tra session timeout (default 30 phút)
  - `clear()` - Xóa history giữ session
  - Serialization: `to_dict()`, `from_dict()`

- **`ConversationManager` class** - Quản lý sessions
  - Thread-safe singleton pattern với RLock
  - Sliding window: 10 exchanges max (configurable)
  - Auto-cleanup expired sessions (5 phút interval)
  - Disk persistence (optional)
  - LRU eviction khi đạt max_sessions (1000)
  - Session ID validation (alphanumeric, dash, underscore)

- **Helper functions:**
  - `get_conversation_manager()` - Singleton accessor
  - `reset_conversation_manager()` - Reset for testing

#### Session Management API (`routes/ask.py`)

- `POST /ask/clear-history` - Xóa history giữ session active
- `GET /ask/session/{session_id}` - Lấy thông tin session
- `DELETE /ask/session/{session_id}` - Xóa session hoàn toàn
- `GET /ask/sessions/stats` - Thống kê Conversation Manager

### Changed (Thay đổi)

#### `routes/ask.py`

- **`AskReq` model** - Thêm `session_id` field (optional)
- **`/ask` endpoint** - Tích hợp conversation memory:
  - Sử dụng `qa_with_history` template khi có history
  - Tự động lưu exchange sau response
  - Trả về `session_id` trong response
- **`/ask/stream` endpoint** - Tương tự `/ask`

#### Frontend Integration

- `static/index.html` - Session tracking với `sessionStorage`
- Auto-generate session ID khi bắt đầu conversation
- Gửi `session_id` trong mỗi request

### Technical Details

#### Session Configuration

| Config | Value | Description |
|--------|-------|-------------|
| `max_sessions` | 1000 | Số sessions tối đa |
| `session_timeout` | 1800 | Timeout 30 phút (giây) |
| `cleanup_interval` | 300 | Cleanup mỗi 5 phút |
| `window_size` | 10 | Max 10 exchanges/session |

#### Session ID Format

```
sess-{timestamp}-{uuid8}
Example: sess-1736834520-a1b2c3d4
```

#### History Context Injection

```python
# Template qa_with_history sử dụng history
template.render(
    context="[1] Điều 5...",
    question="Quy định nghỉ phép?",
    history="User: Câu hỏi trước\nAssistant: Trả lời trước"
)
```

#### Backward Compatibility

- `session_id` là optional - không ảnh hưởng single-turn queries
- Khi không có `session_id`, hoạt động như trước

---

## [2.5.0-alpha] - 2025-01-14

### RAG v2.5 Phase 1: Prompt Templates System

Phiên bản này thêm hệ thống quản lý prompt templates với hot-reload capability.

### Added (Thêm mới)

#### Prompt Templates Package (`prompts/`)

- **`prompts/__init__.py`** - Package initialization
- **`prompts/templates.yaml`** - 5 template definitions:
  - `qa_default` - Default RAG Q&A template
  - `qa_with_history` - Multi-turn conversation support
  - `qa_strict` - Strict mode, chỉ trả lời khi có đủ thông tin
  - `qa_force_vietnamese` - Force Vietnamese response
  - `qa_simple` - Simple streaming template

#### Core Module

- **`core/prompt_manager.py`** (~190 LOC) - PromptManager singleton
  - `PromptTemplate` class với variable substitution
  - `PromptManager` class với hot-reload capability
  - Thread-safe singleton pattern
  - `get_prompt_manager()` helper function
  - `reset_prompt_manager()` for testing

#### Prompts API (`routes/prompts.py`)

- `GET /prompts` - List all templates với count và default
- `GET /prompts/{name}` - Get template details (variables, preview)
- `POST /prompts/reload` - Hot-reload templates (localhost only)

#### Tests

- **`tests/test_prompt_manager.py`** - 20 unit tests
  - Template loading tests
  - Variable substitution tests
  - Hot-reload tests
  - Error handling tests

### Changed (Thay đổi)

- **`routes/ask.py`** - Sử dụng templates thay vì hardcoded prompts
- **`index_and_run.py`** - Include prompts router

### Technical Details

#### Template Variable Substitution

```python
template = manager.get_template("qa_default")
result = template.render(
    context="[1] Điều 5: Quy định...",
    question="Quy định nghỉ phép năm?",
    tail=""  # optional variable
)
# Returns: {"system": "...", "user": "..."}
```

#### Hot-Reload API

```bash
# Reload templates without server restart
curl -X POST http://localhost:8686/prompts/reload
```

---

## [2.3.0] - 2025-01-12

### Phase 1 Quick Wins - RAG Pipeline Optimization

Phiên bản này tối ưu hóa RAG pipeline cho Vietnamese legal documents với các thay đổi config và cải thiện hiệu suất.

### Changed (Thay đổi)

#### `core/config_values.py` - Config Optimization
- **HYBRID_ALPHA**: 0.9 → 0.75 (tối ưu cho Vietnamese legal docs, cân bằng semantic/keyword)
- **BM25_BOOST**: 0.7 → 1.0 (full keyword matching cho legal terminology)
- **HYBRID_POOL**: 60 → 40 (giảm pool size, tăng hiệu suất)
- **CACHE_SEMANTIC_THRESHOLD**: 0.92 → 0.88 (tăng cache hits)
- **MAX_CONTEXT_TOKENS**: 12000 → 6144 (giảm 50%, tối ưu context window)
- Thêm `_safe_float_range()` method cho validation HYBRID_ALPHA trong [0,1]

#### `core/search.py`
- Sử dụng `MAX_CONTEXT_TOKENS` từ config thay vì hardcoded value

#### `core/cache.py`
- Cache semantic threshold giờ đọc từ `get_config()` thay vì hardcoded

#### `utils/config_manager.py`
- Đồng bộ config values với core/config_values.py

### Technical Details

#### Config Validation
```python
def _safe_float_range(self, env_var: str, default: float, min_val: float, max_val: float) -> float:
    """Safely get float from environment with range validation"""
    value = self._safe_float(env_var, default)
    if value < min_val or value > max_val:
        return default
    return value
```

#### Optimized Defaults Table
| Config | Before | After | Reason |
|--------|--------|-------|--------|
| HYBRID_ALPHA | 0.9 | 0.75 | Better balance semantic/keyword for legal docs |
| BM25_BOOST | 0.7 | 1.0 | Full keyword matching importance |
| HYBRID_POOL | 60 | 40 | Reduced pool, faster processing |
| CACHE_SEMANTIC_THRESHOLD | 0.92 | 0.88 | More aggressive caching |
| MAX_CONTEXT_TOKENS | 12000 | 6144 | 50% reduction, fits model context |

---

## [2.2.0] - 2024-12-21

### Frontend Improvements & Analytics Release

Phiên bản này cải thiện frontend với offline libraries, XSS protection, analytics dashboard và các utilities.

### Added (Thêm mới)

#### Offline Libraries (`static/libs/`)

- **`chart.min.js`** - Chart.js v4.x cho biểu đồ analytics
- **`marked.min.js`** - Marked.js cho markdown parsing
- **`purify.min.js`** - DOMPurify cho XSS sanitization

#### Analytics Backend (`routes/analytics.py`)

- `GET /api/analytics/overview` - Thống kê tổng quan (queries, response time, etc.)
- `GET /api/analytics/timeseries` - Query counts theo thời gian
- `GET /api/analytics/response-time` - Phân bổ response time
- `GET /api/analytics/kb-stats` - Thống kê theo knowledge base
- `GET /api/analytics/popular-words` - Từ khóa phổ biến trong queries
- `GET /api/analytics/recent` - Các queries gần đây
- `record_query()` function để tracking

#### Dashboard Summary (`routes/api_v1.py`)

- `GET /api/v1/dashboard/summary` - Aggregated dashboard data
  - System health status
  - Models status (LLM, Embedding)
  - Knowledge base statistics
  - Activity metrics (queries today, avg response time)

#### Frontend Utilities (`static/index.html`)

- **NotificationManager** - Enhanced notification system
  - Stack-based notifications (max 5)
  - Icons và colors cho success/error/warning/info
  - Dismiss button và auto-dismiss
  - Backward compatible `showNotification()` function

- **`debounce()`** - Utility function cho debouncing user input

- **CacheManager** - LocalStorage caching với TTL
  - `set(key, value, ttl)` - Cache với expiry
  - `get(key)` - Get với auto-expire check
  - `fetch(url, options, ttl)` - Cached fetch wrapper

- **SettingsManager** - User settings persistence
  - Auto-save on change
  - Auto-load on page load
  - Debounced saves

### Changed (Thay đổi)

- **`static/index.html`**
  - Chuyển từ CDN sang local libraries (offline support)
  - Thêm DOMPurify sanitization cho markdown output
  - Enhanced notification system thay thế simple alerts

- **`static/analytics.html`**
  - Chuyển từ CDN sang local Chart.js
  - Thêm DOMPurify XSS protection cho tất cả innerHTML
  - `sanitize()` helper function cho user content

### Security (Bảo mật)

- **XSS Protection** - Tất cả innerHTML assignments được sanitize với DOMPurify
- **Content Security** - Chỉ cho phép safe HTML tags trong markdown rendering

---

## [2.1.0] - 2024-12-21

### API Improvements & Infrastructure Release

Phiên bản này thêm API versioning, standard responses, health checks, metrics và Docker support.

### Added (Thêm mới)

#### Core Modules

- **`core/responses.py`** - Standard API Response Format
  - `APIResponse`, `ErrorDetail`, `PaginatedResponse` models
  - `APIError` custom exception class
  - `ErrorCode` standard error codes
  - Helper functions: `success_response()`, `error_response()`, `paginate()`
  - `validation_error()`, `not_found_error()`, `internal_error()`, `service_unavailable()`

- **`core/health.py`** - Health Checks & Prometheus Metrics
  - `HealthChecker` class cho component health monitoring
  - `PrometheusMetrics` class với counters, gauges, histograms
  - `get_metrics()` global metrics instance
  - `get_system_info()` system information
  - `track_request_time()` decorator

- **`core/async_utils.py`** - Async/Await Utilities
  - `run_in_thread()` - Run sync functions in thread pool
  - `async_wrap()` decorator
  - `gather_with_limit()` - Concurrent execution with limits
  - `AsyncBatchProcessor`, `AsyncRetry`, `timeout_wrapper()`

#### Routes

- **`routes/api_v1.py`** - Versioned API với `/api/v1/` prefix
  - `GET /api/v1/health` - Full health check
  - `GET /api/v1/health/live` - Kubernetes liveness probe
  - `GET /api/v1/health/ready` - Kubernetes readiness probe
  - `GET /api/v1/status` - System status
  - `GET /api/v1/metrics` - Prometheus metrics (text format)
  - `GET /api/v1/metrics/json` - Metrics JSON format
  - `GET /api/v1/knowledge-bases` - List KBs (paginated)
  - `GET /api/v1/knowledge-bases/{name}` - KB details
  - `GET /api/v1/knowledge-bases/{name}/documents` - Documents (paginated)
  - `GET /api/v1/info` - API info

#### Infrastructure

- **`Dockerfile`** - Multi-stage Docker build
  - Python 3.11-slim base
  - Non-root user for security
  - Health check configuration
  - Optimized layer caching

- **`docker-compose.yml`** - Docker Compose configuration
  - Main RAG application service
  - Optional Prometheus monitoring (profile: monitoring)
  - Optional Grafana visualization (profile: monitoring)
  - Volume mounts for data, models, logs

- **`docker/prometheus.yml`** - Prometheus scrape configuration

#### Tests

- **`tests/test_ask_validation.py`** - 24 test methods
  - Input validation tests cho AskReq
  - Path traversal prevention tests
  - Vietnamese text handling tests

- **`tests/test_search.py`** - 22 test methods
  - Tests cho `format_context_with_token_limit`
  - Tests cho `reorder_context`
  - Tests cho `calculate_hybrid_score`
  - Tests cho `apply_role_rank_boost`

### Changed (Thay đổi)

#### routes/ask.py

- Thêm Pydantic Field validators cho `AskReq`:
  - `question`: min_length=1, max_length=10000, strip whitespace
  - `kb`: min_length=1, max_length=100, lowercase, path traversal prevention
  - `top_k`: ge=1, le=50

#### core/__init__.py

- Export thêm các modules mới:
  - `APIError`, `APIResponse`, `ErrorCode`, `PaginatedResponse`
  - `error_response`, `success_response`, `paginate`
  - `HealthChecker`, `PrometheusMetrics`, `get_metrics`, `get_system_info`

#### index_and_run.py

- Include `api_v1_router`
- Initialize API v1 dependencies

### Technical Details

#### New Patterns Implemented

1. **Standard Response Pattern** - Consistent JSON format cho tất cả responses
2. **Pagination Pattern** - Standard pagination với metadata
3. **Health Check Pattern** - Component-based health monitoring
4. **Metrics Pattern** - Prometheus-compatible metrics collection

#### Test Coverage

- Total tests: 156 (từ 110 tests trước)
- New tests: 46 (24 ask validation + 22 search)
- All tests passing

#### Docker Support

```bash
# Basic usage
docker-compose up -d

# With monitoring
docker-compose --profile monitoring up -d
```

---

## [2.0.0] - 2024-12-21

### Major Refactoring Release

Phiên bản này thực hiện refactoring lớn để cải thiện cấu trúc code, maintainability và testability.

### Added (Thêm mới)

#### Core Modules
- **`core/config_values.py`** - RAGConfig singleton class
  - Quản lý tập trung configuration từ environment
  - Thread-safe singleton pattern
  - Type-safe configuration với default values
  - Method `reset()` cho testing

- **`core/rag_context.py`** - RAGContext dependency injection container
  - Central registry cho tất cả dependencies
  - Lazy loading cho models
  - Cache management methods
  - Thread-safe với double-check locking

- **`core/search.py`** - Thêm function `multi_hop_context`
  - Xử lý câu hỏi phức tạp với multi-hop reasoning
  - Dependency injection pattern
  - Support session tracking

#### Routes
- **`routes/ask.py`** - Tách endpoints `/ask` và `/ask/stream`
  - ~860 lines code
  - Streaming response generator
  - Request validation với Pydantic

- **`routes/state.py`** - Mở rộng AppState
  - Thêm 15+ dependencies mới
  - Support cho ask endpoints

#### Tests
- **`tests/test_config_values.py`** - 15 test methods
  - Singleton behavior tests
  - Default values tests
  - Type conversion tests
  - Reset functionality tests

- **`tests/test_rag_context.py`** - 29 test methods
  - Singleton behavior tests
  - Dependency injection tests
  - Lazy loading tests
  - Cache management tests
  - Thread safety tests

#### Documentation
- **`docs/system-architecture.md`** - Kiến trúc hệ thống
- **`docs/MODULES.md`** - Chi tiết các module
- **`docs/DEVELOPER_GUIDE.md`** - Hướng dẫn phát triển
- **`docs/CHANGELOG.md`** - File này

### Changed (Thay đổi)

#### index_and_run.py
- **Giảm từ ~4300 xuống ~1350 dòng** (giảm 69%)
- Di chuyển ask endpoints sang `routes/ask.py`
- Thay thế local functions bằng wrappers gọi core
- Consolidated imports thành groups
- Sử dụng `ask_router` từ routes

#### core/__init__.py
- Thêm exports cho `RAGConfig`, `RAGContext`
- Thêm helper functions `get_config()`, `get_rag_context()`
- Thêm export `multi_hop_context`

#### routes/__init__.py
- Thêm export `ask_router`

### Removed (Loại bỏ)

- Functions trùng lặp trong `index_and_run.py`:
  - `format_context_with_token_limit` (moved to core)
  - `reorder_context` (moved to core)
  - `create_streaming_response_generator` (moved to routes/ask.py)
  - `api_ask` (moved to routes/ask.py)
  - `api_ask_stream` (moved to routes/ask.py)

### Fixed (Sửa lỗi)

- Syntax error trong `routes/ask.py` line 719 (string quote issue)
- Test failures do `.env` values override defaults
- Windows path issues trong bash commands

### Technical Details

#### Design Patterns Implemented
1. **Singleton Pattern** - RAGConfig, RAGContext, AppState
2. **Dependency Injection** - Core functions nhận dependencies qua parameters
3. **Factory Pattern** - Lazy loading models
4. **Wrapper Pattern** - Local wrappers inject dependencies

#### Test Coverage
- Total tests: 110 (66 original + 44 new)
- All tests passing
- Coverage cho config_values và rag_context modules

---

## [1.x.x] - Previous Versions

### Features
- Hybrid search (FAISS + BM25)
- Multi-hop context for complex queries
- Vietnamese text processing
- Streaming responses
- Knowledge base management
- Model management (LLM, Embedding, Reranker)
- Conversation memory
- Analytics and tracking
- Debug/trace logging

---

## Migration Guide

### Từ 1.x lên 2.0

#### 1. Import Changes

```python
# Cũ
from index_and_run import format_context_with_token_limit

# Mới
from core.search import format_context_with_token_limit
```

#### 2. Configuration Access

```python
# Cũ
import os
ctx_len = int(os.getenv("CTX_LEN", 16384))

# Mới
from core import get_config
config = get_config()
ctx_len = config.CTX_LEN
```

#### 3. Dependency Access

```python
# Cũ
from index_and_run import hybrid_search, rag_logger

# Mới
from core import get_rag_context
ctx = get_rag_context()
hybrid_search = ctx.hybrid_search
rag_logger = ctx.rag_logger
```

#### 4. Testing

```python
# Thêm reset trong setup
def setup_method(self):
    from core.config_values import RAGConfig
    from core.rag_context import RAGContext
    RAGConfig.reset()
    RAGContext.reset()
```

---

## Commit History

```
6ef4d07 add_test_modules
        - tests/test_config_values.py (15 tests)
        - tests/test_rag_context.py (29 tests)

xxxxxxx Create RAGContext and RAGConfig modules
        - core/config_values.py
        - core/rag_context.py
        - Updated core/__init__.py

xxxxxxx Move ask endpoints to routes/ask.py
        - routes/ask.py (~860 lines)
        - Updated routes/state.py
        - Updated index_and_run.py

xxxxxxx Move multi_hop_context to core/search.py
        - Added to core/search.py
        - Updated core/__init__.py

xxxxxxx Consolidate imports and use core wrappers
        - Reduced index_and_run.py
        - Created wrapper functions
```

---

## File Changes Summary

| File | Lines Before | Lines After | Change |
|------|-------------|-------------|--------|
| `index_and_run.py` | ~4300 | ~1350 | -69% |
| `core/config_values.py` | 0 | ~105 | New |
| `core/rag_context.py` | 0 | ~350 | New |
| `routes/ask.py` | 0 | ~860 | New |
| `routes/state.py` | ~50 | ~120 | +140% |
| `tests/test_config_values.py` | 0 | ~200 | New |
| `tests/test_rag_context.py` | 0 | ~400 | New |

**Total new test code:** ~600 lines
**Total new core code:** ~455 lines
**Net reduction in main file:** ~2950 lines

---

## Contributors

- Refactoring: Claude Code Assistant
- Review: Project Team

---

## License

[Project License]
