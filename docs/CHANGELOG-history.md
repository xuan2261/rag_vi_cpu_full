# Changelog - Lịch Sử Các Phiên Bản Cũ

> **Archive:** Tài liệu này ghi lại các phiên bản pre-release đến v2.5.0-rc2 (2025-01-14). Lịch sử từ v2.5.0 trở đi xem tại [CHANGELOG.md](./CHANGELOG.md).

---

## [2.5.0-rc2] - 2025-01-14

### RAG v2.5 Phase 4: Semantic Router

Phien ban nay them Semantic Router de dinh tuyen query den pipeline phu hop dua tren intent classification.

### Added

#### Intent Classification (`core/intent_classifier.py`)
- **`Intent` dataclass** - Dinh nghia intent voi keywords, pipeline, search_config
- **`ClassificationResult` dataclass** - Ket qua phan loai voi confidence score
- **`IntentClassifier` class** - Phan loai query dua tren keyword matching
  - Vietnamese diacritics support
  - Configurable confidence threshold (default: 0.2)
  - Hot-reload capability

#### Semantic Router (`core/semantic_router.py`)
- **`RouteResult` dataclass** - Ket qua routing voi response va metadata
- **`SemanticRouter` class** - Dinh tuyen query den pipeline
  - Auto-register 5 default pipelines
  - Integration voi ConversationMemory
  - `route()`, `classify_only()`, `get_stats()`, `reload_config()`

#### Pipelines Package (`pipelines/`)
- **`pipelines/base_pipeline.py`** - `execute_rag_pipeline()` common logic
- **`pipelines/legal_pipeline.py`** - Cau hoi phap luat (alpha=0.7, top_k=8)
- **`pipelines/technical_pipeline.py`** - Cau hoi ky thuat (alpha=0.8, top_k=6)
- **`pipelines/comparison_pipeline.py`** - So sanh (alpha=0.75, top_k=10)
- **`pipelines/definition_pipeline.py`** - Dinh nghia (alpha=0.85, top_k=4)
- **`pipelines/general_pipeline.py`** - Mac dinh (alpha=0.75, top_k=5)

#### Intent Configuration (`config/intents.yaml`)
- 5 intent definitions: legal, technical, comparison, definition, general
- Configurable keywords per intent
- Search parameters per intent

#### New API Endpoint
- **`POST /ask/classify`** - Phan loai intent khong execute pipeline

---

## [2.5.0-rc1] - 2025-01-14

### RAG v2.5 Phase 3: LangChain Adapter

Phiên bản này thêm LangChain adapter cho tích hợp với LangChain ecosystem.

### Added

#### Adapters Package (`adapters/`)
- **`adapters/langchain_adapter.py`** (~360 LOC)
  - `HVHQRetriever` - LangChain BaseRetriever implementation
  - `HVHQRetrieverSimple` - Fallback khi không có LangChain
  - `HVHQDocument` - Document dataclass
  - `get_retriever()` - Factory function auto-select retriever
  - `is_langchain_available()` - Check LangChain availability
  - `_validate_kb_name()` - Security validation

#### Security - kb_name Validation
```python
# Prevents path traversal attacks
get_retriever(kb_name="../etc/passwd")  # ValueError
```

---

## [2.5.0-beta] - 2025-01-14

### RAG v2.5 Phase 2: Conversation Memory Integration

Phiên bản này thêm hệ thống quản lý conversation memory cho multi-turn chat.

### Added

#### Conversation Memory Module (`core/conversation_memory.py`)
- **`Message` dataclass** - Đại diện một tin nhắn
- **`ConversationSession` class** - Session với sliding window history
  - `add_exchange()` - Thêm cặp user/assistant message
  - `get_context()` - Lấy history formatted cho prompt
  - `is_expired()` - Kiểm tra session timeout
  - `clear()` - Xóa history giữ session

- **`ConversationManager` class** - Quản lý sessions
  - Thread-safe singleton pattern với RLock
  - Sliding window: 10 exchanges max
  - Auto-cleanup expired sessions
  - LRU eviction khi đạt max_sessions (1000)

#### Session Management API (`routes/ask.py`)
- `POST /ask/clear-history` - Xóa history giữ session
- `GET /ask/session/{session_id}` - Lấy thông tin session
- `DELETE /ask/session/{session_id}` - Xóa session hoàn toàn
- `GET /ask/sessions/stats` - Thống kê Conversation Manager

---

## [2.5.0-alpha] - 2025-01-14

### RAG v2.5 Phase 1: Prompt Templates System

Phiên bản này thêm hệ thống quản lý prompt templates với hot-reload capability.

### Added

#### Prompt Templates Package (`prompts/`)
- **`prompts/templates.yaml`** - 5 template definitions:
  - `qa_default` - Default RAG Q&A template
  - `qa_with_history` - Multi-turn conversation support
  - `qa_strict` - Strict mode
  - `qa_force_vietnamese` - Force Vietnamese response
  - `qa_simple` - Simple streaming template

#### Core Module (`core/prompt_manager.py`)
- `PromptTemplate` class với variable substitution
- `PromptManager` class với hot-reload capability
- Thread-safe singleton pattern

#### Prompts API (`routes/prompts.py`)
- `GET /prompts` - List all templates
- `GET /prompts/{name}` - Get template details
- `POST /prompts/reload` - Hot-reload templates (localhost only)

---

## [2.3.0] - 2025-01-12

### Phase 1 Quick Wins - RAG Pipeline Optimization

### Changed

#### `core/config_values.py` - Config Optimization
- **HYBRID_ALPHA**: 0.9 → 0.75
- **BM25_BOOST**: 0.7 → 1.0
- **HYBRID_POOL**: 60 → 40
- **CACHE_SEMANTIC_THRESHOLD**: 0.92 → 0.88
- **MAX_CONTEXT_TOKENS**: 12000 → 6144

#### Config Validation
```python
def _safe_float_range(self, env_var: str, default: float, min_val: float, max_val: float) -> float:
```

---

## [2.2.0] - 2024-12-21

### Frontend Improvements & Analytics Release

### Added

#### Offline Libraries (`static/libs/`)
- **`chart.min.js`** - Chart.js v4.x
- **`marked.min.js`** - Marked.js
- **`purify.min.js`** - DOMPurify

#### Analytics Backend (`routes/analytics.py`)
- `GET /api/analytics/overview`
- `GET /api/analytics/timeseries`
- `GET /api/analytics/response-time`
- `GET /api/analytics/kb-stats`
- `GET /api/analytics/popular-words`
- `GET /api/analytics/recent`

### Security
- **XSS Protection** - Tất cả innerHTML assignments được sanitize

---

## [2.1.0] - 2024-12-21

### API Improvements & Infrastructure Release

### Added

#### Core Modules
- **`core/responses.py`** - Standard API Response Format
- **`core/health.py`** - Health Checks & Prometheus Metrics
- **`core/async_utils.py`** - Async/Await Utilities

#### Routes (`routes/api_v1.py`)
- `GET /api/v1/health` - Full health check
- `GET /api/v1/health/live` - K8s liveness probe
- `GET /api/v1/health/ready` - K8s readiness probe
- `GET /api/v1/status` - System status
- `GET /api/v1/metrics` - Prometheus metrics
- `GET /api/v1/knowledge-bases` - List KBs (paginated)

#### Infrastructure
- **`Dockerfile`** - Multi-stage Docker build
- **`docker-compose.yml`** - Docker Compose configuration

---

## [2.0.0] - 2024-12-21

### Major Refactoring Release

### Added

#### Core Modules
- **`core/config_values.py`** - RAGConfig singleton class
- **`core/rag_context.py`** - RAGContext dependency injection container
- **`core/search.py`** - Thêm function `multi_hop_context`

#### Routes
- **`routes/ask.py`** - Tách endpoints `/ask` và `/ask/stream`
- **`routes/state.py`** - Mở rộng AppState

### Changed

#### index_and_run.py
- **Giảm từ ~4300 xuống ~1350 dòng** (giảm 69%)
- Di chuyển ask endpoints sang `routes/ask.py`

### File Changes Summary
| File | Lines Before | Lines After | Change |
|------|-------------|-------------|--------|
| `index_and_run.py` | ~4300 | ~1350 | -69% |
| `routes/ask.py` | 0 | ~860 | New |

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

## Tài Liệu Liên Quan

- [CHANGELOG.md](./CHANGELOG.md) - Phiên bản hiện tại và migration guide