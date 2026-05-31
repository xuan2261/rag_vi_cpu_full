# Project Roadmap - RAG Vietnamese CPU

**Phiên bản:** 2.5.x | **Cập nhật:** 2026-05-18

---

## Version History

| Version | Date | Status | Highlights |
|---------|------|--------|------------|
| 1.x | 2024 Q3 | Completed | Initial RAG system |
| 2.0.0 | 2024-12-21 | Completed | Core refactoring |
| 2.1.0 | 2024-12-21 | Completed | API versioning, Docker |
| 2.2.0 | 2024-12-21 | Completed | Analytics, XSS protection |
| 2.3.0 | 2025-01-12 | Completed | Pipeline optimization |
| 2.5.0 | 2025-02-14 | Completed | Prompt Templates, Conversation Memory, LangChain, Semantic Router |
| 2.5.1 | 2025-02-13 | Completed | Gemma-4-E2B model integration |
| 2.5.2 | 2026-04-29 | Completed | Streaming render stability, Qwen3 answer quality hardening |
| 2.5.3 | 2026-05-22 | Completed | Sprint 1 Security, Concurrency & Quality Hardening |
| 2.5.4 | 2026-05-23 | Completed | Sprint 3 Security, Validation & Delimiter Hardening |
| 2.5.7 | 2026-05-31 | Completed | RAG accuracy eval, contextual retrieval flags, CRAG-lite validator feedback, LightRAG gate |
| 2.6.0 | TBD | Planned | Authentication & Multi-worker deployment support |
| 3.0.0 | TBD | Planned | Multi-language, GPU support |

---

## Completed Features

### v2.5.7 - RAG Accuracy Evaluation & Contextual Retrieval (Completed)
- [x] Golden eval catalog/schema and offline runner for retrieval/answer quality.
- [x] Contextual indexing metadata enrichment behind default-off flags.
- [x] Confidence retrieval retry and selective query expansion behind flags, with bounded public metadata.
- [x] Validator feedback loop for high hallucination, low groundedness, citation/article mismatch, echo, and false not-found.
- [x] Streaming validation buffers untrusted chunks before final answer emission.
- [x] LightRAG pilot gate recommends a separate experiment only when graph-relevant eval failures reach threshold.
- [x] Rollback via flags: set `CONTEXTUAL_INDEXING_ENABLED=0`, `CONTEXTUAL_RERANKING_ENABLED=0`, `RETRIEVAL_RETRY_ENABLED=0`, `SELECTIVE_QUERY_EXPANSION_ENABLED=0`.

### v2.5.4 - May 2026 Security & Delimiter Hardening (Completed)
- [x] Vá 7 lỗi bảo mật trung bình: Gated require_admin trên GET/DELETE/POST session endpoints; Áp dụng Pydantic strict schemas (extra="forbid") bảo vệ config endpoints.
- [x] Khắc phục traversal trên endpoint DELETE document bằng safe_join containment.
- [x] Mở rộng bộ lọc prompt delimiters chặn đứng Qwen, ChatML, Alpaca, Mistral, Gemma, Phi, Llama3 và bọc escape_user_query tại Conversation History Store boundary để chống bypass đa tầng.
- [x] Triển khai ZIP-Bomb structural validation chặn entry > 50MB, tổng > 200MB, nén > 100x và PDF > 2000 trang, tự động dọn dẹp file rác tránh DoS đĩa.
- [x] Loại bỏ timing attack trên token bằng constant_time_equal đệm cố định 256 ký tự và so sánh timing-safe không rẽ nhánh.
- [x] Viết thêm 30+ unit test mới và 6 test attacks mô phỏng chặn đứng các kịch bản tấn công nguy hiểm, tổng test suite đạt 1519 PASS.

### v2.5.3 - May 2026 Quality & Security Hardening (Completed)
- [x] Vá 7 lỗi Critical bảo mật và hiệu năng: Rate Limiting, SSE Slot Leak, Event-Loop responsive, Atomic Config, Path Injection Validation, Session/Conversation Thread-Safety, Semantic Router Leak.
- [x] Bổ sung 9 bộ test integration, smoke, và attack DoS/Directory Traversal bảo mật.
- [x] Triển khai Startup Worker-Count Guardrail ngăn chặn WEB_CONCURRENCY > 1 bảo vệ state.
- [x] Token budget coefficient unified to 3 chars/token end-to-end; per-passage floor 2000→1000 chars.
- [x] Relaxed system prompt for hybrid RAG; fixed frontend regex breaking list rendering.
- [x] Institution group `=== HEADER ===` separation in retrieved context.
- [x] Condition-line list rendering; DOM-safe term highlighting; citation card preservation.
- [x] Expanded `thi lại`/`trưởng khoa` queries with negated retake guard and duty expansion.
- [x] `raw_to_clean_changed`, `clean_to_final_changed`, `time_to_first_token` observability flags.
- [x] Model profiles in `config_values.py`: arcee-vylinh, vi-qwen2, qwen3.
- [x] Code review audit fixes: TTFT optimization, max_tokens reset, `<think>` stripping, Vietnamese token estimation, dead code removal.

### v2.5.2 - Streaming & Answer Quality Hardening (Apr 2026)
- [x] Removed fake citation placeholders from prompts.
- [x] Added backend normalization for malformed citations and object-scope filtering.
- [x] Tightened retrieval for CNTT/ngoại ngữ exemption, retake, exam eligibility, and instructor-duty queries.
- [x] Added frontend guards for Markdown citation rendering and source-card filtering.
- [x] Verified 10-query live `/ask/stream` regression and browser-rendered MHTML capture.

### v2.5.1 - Model Integration (Feb 2025)
- [x] Gemma-4-E2B GGUF model (2.9GB) added to models/
- [x] llama-cpp-python upgraded 0.3.16 → 0.3.20
- [x] Model benchmarking script updated
- [x] Documentation updated for model selection

### v2.5.0 - RAG Enhancement (Feb 2025)

#### Phase 1: Prompt Templates
- [x] `core/prompt_manager.py` - PromptManager singleton
- [x] `prompts/templates.yaml` - 8 YAML templates
- [x] `routes/prompts.py` - API endpoints (/prompts/*)
- [x] Hot-reload without server restart
- [x] Variable substitution with Jinja2-style

#### Phase 2: Conversation Memory
- [x] `core/conversation_memory.py` - ConversationManager singleton
- [x] Multi-turn chat support
- [x] Sliding window (10 exchanges max)
- [x] Session timeout (30 minutes)
- [x] Disk persistence for sessions
- [x] Session management endpoints

#### Phase 3: LangChain Adapter
- [x] `adapters/langchain_adapter.py` - HVHQRetriever class
- [x] `adapters/langchain_adapter.py` - HVHQRetrieverSimple class
- [x] LangChain BaseRetriever integration
- [x] Document conversion utilities
- [x] External RAG system integration

#### Phase 4: Semantic Router
- [x] `core/semantic_router.py` - SemanticRouter singleton
- [x] `core/intent_classifier.py` - IntentClassifier
- [x] `config/intents.yaml` - Intent configuration
- [x] 5 specialized pipelines (general, legal, technical, comparison, definition)
- [x] Intent-based query routing
- [x] Pipeline-specific parameters (alpha, top_k, template)

#### Phase 5: Response Validator & Quality
- [x] `core/response_validator.py` - ResponseValidator singleton (210 LOC)
- [x] Citation presence checking
- [x] Structured format validation
- [x] Hallucination risk assessment (low/medium/high)
- [x] Echo response detection
- [x] Vietnamese-specific "not found" pattern validation
- [x] Thread-safe double-check locking singleton
- [x] `prompts/templates.yaml` v2.0 - Structured format with hallucination guardrails
- [x] Answer quality improvements (reranker tuning, context filtering, prompt merging)
- [x] `RERANKER_MAX_CANDIDATES`: 4 -> 10

#### Tests (v2.5)
- [x] `test_prompt_manager.py` (12 tests)
- [x] `test_conversation_memory.py` (18 tests)
- [x] `test_langchain_adapter.py` (15 tests)
- [x] `test_semantic_router.py` (20 tests)
- [x] `test_intent_classifier.py` - Intent classifier tests
- [x] `test_response_validator.py` - Response validator tests
- [x] Total: ~500+, 31 test files

### v2.3.0 - Pipeline Optimization (Jan 2025)

#### Phase 1: Config Tuning
- [x] `HYBRID_ALPHA`: 0.9 → 0.85 (better semantic/keyword balance)
- [x] `BM25_BOOST`: 0.7 → 0.5 (keyword matching)
- [x] `HYBRID_POOL`: 60 → 50 (reduced pool size)
- [x] `CACHE_SEMANTIC_THRESHOLD`: 0.92 → 0.88 (more cache hits)
- [x] `MAX_CONTEXT_TOKENS`: 12000 → 6144 (50% reduction)
- [x] Added `_safe_float_range()` for config validation

#### Phase 2: Enhanced Caching
- [x] `CACHE_EMBEDDING_SIZE`: 20000 (LRU embedding cache)
- [x] `CACHE_RERANK_SIZE`: 50000 (rerank score cache)
- [x] `CACHE_RETRIEVAL_TTL`: 1800 (30min retrieval cache)
- [x] Multi-tier caching architecture (Exact, Semantic, Embedding, Rerank)

#### Phase 3: Reranker Optimization
- [x] `RERANKER_USE_FP16`: true (faster inference)
- [x] `RERANKER_BATCH_SIZE`: 16 (batch processing)
- [x] `RERANKER_MAX_CANDIDATES`: 6 → 4 (reduced candidates)
- [x] `RERANKER_MIN_SCORE`: 0.15 (score threshold)

#### Phase 4: LLM Optimization
- [x] `LLM_N_BATCH`: 4096 (batch prompt processing)
- [x] `LLM_USE_MMAP`: true (memory-mapped model)
- [x] `CTX_LEN`: 16384 (context window)

#### Phase 5: Parallel Search
- [x] `USE_PARALLEL_SEARCH`: true
- [x] `PARALLEL_SEARCH_WORKERS`: 4
- [x] ThreadPoolExecutor for FAISS+BM25 parallel

#### Advanced RAG Features
- [x] RRF Fusion (`core/rrf_fusion.py`)
- [x] CRAG-lite evaluation (`core/crag_evaluation.py`)
- [x] Graph RAG for legal docs (`core/legal_graph.py`)
- [x] Async search (`core/async_search.py`)

#### Tests
- [x] `test_rrf_fusion.py` (18 tests)
- [x] `test_crag_evaluation.py` (16 tests)
- [x] `test_legal_graph.py` (14 tests)
- [x] Total: 201 tests (from 156)

### v2.2.0 - Frontend & Analytics (Dec 2024)

- [x] Offline libraries (Chart.js, Marked.js, DOMPurify)
- [x] Analytics backend (`routes/analytics.py`)
- [x] Analytics dashboard (`static/analytics.html`)
- [x] XSS protection (DOMPurify sanitization)
- [x] NotificationManager, debounce, CacheManager
- [x] Dashboard summary endpoint

### v2.1.0 - API & Infrastructure (Dec 2024)

- [x] API versioning (`/api/v1/*`)
- [x] Standard response format (`core/responses.py`)
- [x] Health checks (`core/health.py`)
- [x] Prometheus metrics
- [x] Docker support (Dockerfile, docker-compose.yml)
- [x] Kubernetes probes (liveness, readiness)
- [x] Pagination support

### v2.0.0 - Core Refactoring (Dec 2024)

- [x] RAGConfig singleton (`core/config_values.py`)
- [x] RAGContext DI container (`core/rag_context.py`)
- [x] Ask endpoints moved to `routes/ask.py`
- [x] AppState bridge (`routes/state.py`)
- [x] Pydantic input validation
- [x] 156 unit tests

---

## Planned Features

### v2.6.0 - Security & Reliability (TBD)

#### Authentication
- [ ] API key authentication
- [ ] OAuth 2.0 support
- [ ] User session management
- [ ] Role-based access control (RBAC)

#### Rate Limiting
- [ ] Request rate limiting per IP
- [ ] Token bucket algorithm
- [ ] Rate limit headers
- [ ] Configurable limits per endpoint

#### Reliability
- [ ] Circuit breaker pattern
- [ ] Graceful degradation
- [ ] Request retry with backoff
- [ ] Timeout configuration per endpoint

#### Monitoring
- [ ] Distributed tracing (OpenTelemetry)
- [ ] Custom Grafana dashboards
- [ ] Alerting rules
- [ ] Performance baselines

### v3.0.0 - Multi-language & GPU (TBD)

#### Multi-language Support
- [ ] English language support
- [ ] Language detection
- [ ] Cross-lingual search
- [ ] Multi-language embeddings

#### GPU Acceleration
- [ ] CUDA support for embeddings
- [ ] GPU reranking
- [ ] Mixed precision inference
- [ ] Multi-GPU support

#### Advanced Features
- [x] Conversation memory persistence (Done in v2.5)
- [ ] Document summarization
- [ ] Question generation
- [ ] Feedback learning

### v3.1.0 - Enterprise Features (TBD)

#### Multi-tenancy
- [ ] Tenant isolation
- [ ] Per-tenant KB management
- [ ] Usage quotas
- [ ] Billing integration

#### Administration
- [ ] Admin dashboard
- [ ] User management UI
- [ ] KB management UI
- [ ] Analytics reporting

#### Integration
- [ ] Webhook notifications
- [ ] External API connectors
- [ ] SSO integration
- [ ] Audit logging

---

## Technical Debt

### High Priority

| Item | Status | Notes |
|------|--------|-------|
| Update `top_k` range in docs | Done | 1-15 → 1-50 |
| Consolidate port documentation | Done | 8000 is correct |
| Update test count in README | Done | 201 → ~260 |
| Document new v2.3 modules | Done | rrf_fusion, crag_evaluation, legal_graph |
| Document new v2.5 modules | Done | prompt_manager, conversation_memory, langchain_adapter, semantic_router |

### Medium Priority

| Item | Status | Notes |
|------|--------|-------|
| Add API rate limiting | Planned v2.6 | |
| Implement request caching headers | Planned | |
| Add request ID to all responses | Partial | |
| Standardize error codes | Done | |

### Low Priority

| Item | Status | Notes |
|------|--------|-------|
| Migrate to async handlers | Partial | Some routes still sync |
| Add OpenAPI examples | Planned | |
| Improve test coverage | Ongoing | Target: 90% |
| Performance benchmarks | Planned | |

---

## Performance Targets

### Current (v2.5.x)

| Metric | Target | Actual |
|--------|--------|--------|
| Query latency (P50) | < 3s | ~2.5s |
| Query latency (P95) | < 8s | ~6s |
| Cache hit rate | > 30% | ~35% |
| Memory usage | < 8GB | ~6GB |

### Planned (v3.0.0)

| Metric | Target |
|--------|--------|
| Query latency (P50) | < 1.5s |
| Query latency (P95) | < 4s |
| Cache hit rate | > 50% |
| GPU memory | < 4GB |

---

## Documentation Roadmap

### Completed

- [x] README.md - Project overview
- [x] docs/codebase-summary.md - Codebase structure
- [x] docs/code-standards.md - Coding conventions
- [x] docs/system-architecture.md - Architecture docs
- [x] docs/CHANGELOG.md - Version history
- [x] docs/API_REFERENCE.md - API documentation
- [x] docs/INSTALLATION.md - Setup guide
- [x] docs/USER_GUIDE.md - User manual

### Planned

- [ ] docs/deployment-guide.md - Production deployment
- [ ] docs/performance-tuning.md - Performance guide
- [ ] docs/troubleshooting.md - Common issues
- [ ] docs/contributing.md - Contribution guide

---

## Release Process

### Version Numbering

```
MAJOR.MINOR.PATCH

MAJOR: Breaking changes
MINOR: New features (backward compatible)
PATCH: Bug fixes
```

### Release Checklist

1. [ ] Update version in `index_and_run.py`
2. [ ] Update version in `README.md`
3. [ ] Update `docs/CHANGELOG.md`
4. [ ] Run all tests (`pytest tests/ -v`)
5. [ ] Build Docker image
6. [ ] Tag release (`git tag v2.5.0`)
7. [ ] Update documentation

---

## Contributors

- Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam
- Claude Code Assistant (refactoring, documentation)

---

## Xem Thêm

- [CHANGELOG.md](./CHANGELOG.md) - Chi tiết thay đổi
- [codebase-summary.md](./codebase-summary.md) - Cấu trúc code
- [system-architecture.md](./system-architecture.md) - Kiến trúc
