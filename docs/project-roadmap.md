# Project Roadmap - RAG Vietnamese CPU

**Phiên bản:** V7.1 | **Cập nhật:** 2026-12-24

---

## Version History

| Version | Date | Status | Highlights |
|---------|------|--------|------------|
| 1.x | 2024 Q3 | Completed | Initial RAG system |
| 2.0.0 | 2024-12-21 | Completed | Core refactoring |
| 2.1.0 | 2024-12-21 | Completed | API versioning, Docker |
| 2.2.0 | 2024-12-21 | Completed | Analytics, XSS protection |
| 2.3.0 | 2025-01-12 | Completed | Pipeline optimization |
| 2.5.0–2.5.2 | 2025-02–2026-04 | Completed | Prompt Templates, Memory, LangChain, Streaming/Qwen3 quality |
| 2.5.3–2.5.6 | 2026-05 | Completed | Security hardening, router-level auth, 12-phase review remediation |
| 2.5.7–2.5.8 | 2026-05–2026-06 | Completed | Golden eval, contextual flags, CRAG-lite validator feedback, subsection YAML |
| **7.0.0** | 2026-12-23 | Completed | Batches 1–3: 8 GB RAM defaults, DOCX 0%-loss chunking, Zero-PyTorch ONNX INT8, BM25S mmap, `llama-server`, Parent-Child & Adaptive Fast-Path |
| **7.1.0** | 2026-12-24 | Completed | Batch 4 (PR #2 merged): runtime/lock fixes, **96.72% Article Hit / 0.8811 MRR** (68 câu), ONNX/CPU turbo, security/Dockerfile Zero-PyTorch, Windows 8 GB deploy verifier |
| Next | TBD | Planned | UI Bearer Auth (`static/*.html`), live Windows LAN 8 GB E2E benchmark run |

---

## Completed Features

### v7.1.0 - Runtime Hardening, 96.7% Accuracy & Deploy Tools (Completed — PR #2)
- [x] Runtime/lock fixes (`resolve_model_profile_target()`, `call_llm_locked()`, `llama_server` preload & URL health checks, `AppState` sync, dim-mismatch guard, Windows mmap eviction).
- [x] Accuracy upgrade trên bộ 68 câu `catalog_v7_extended.json`: **Article Hit `0.9672`**, **MRR `0.8811`**, **Must Contain `0.8852`**, **Not Found `1.0000`**, `P50/P95 2.50/3.75 ms`, `RSS 66.69 MB`.
- [x] ONNX/CPU turbo (dynamic padding, length-sorted micro-batching `batch_size=4`, `ORT_SEQUENTIAL`, `allow_spinning="0"`, `ORT_NUM_THREADS`, `ORT_DISABLE_MEM_ARENA=1`, `cache_prompt: True`).
- [x] Security & Docker Zero-PyTorch (`ALLOW_LEGACY_BM25_PICKLE=0`, `_StreamingSanitizer`, ZIP-bomb real-byte guard, SQLite rate-limit `503`, security headers, SHA-256 constant-time auth, `requirements-zero-torch.txt` Dockerfile).
- [x] Windows 8 GB offline checklist & verifier (`docs/DEPLOY_WINDOWS_8GB_V7.md`, `scripts/verify_v7_deploy.ps1`).

### v7.0.0 - Zero-PyTorch Foundation & Retrieval Upgrades (Completed)
- [x] Đợt 1: DOCX tables/OMML/preamble 0%-loss chunking, 8 GB RAM defaults (`CTX_LEN=4096`, `LLM_N_BATCH=512`, `LLM_USE_MLOCK=False`), `RAGCache` isolation, `nh3` + `DOMPurify 3.5.1`.
- [x] Đợt 2: `core/onnx_embedding.py`, `core/onnx_reranker.py`, `core/bm25_index.py` (mmap no-pickle), `core/llama_server_client.py`, single query encode, streaming `RAGCache`.
- [x] Đợt 3: `core/parent_child_expander.py`, `core/adaptive_fast_path.py`, `scripts/benchmark_v7.py`, `scripts/start_v7_zero_torch.ps1`.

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

## Planned Features (Next)

### Follow-ups sau V7.1
- [ ] **UI Bearer Auth** trong `static/*.html` (backend `require_admin` đã hoàn tất).
- [ ] **Live Windows LAN 8 GB RAM E2E benchmark** (`scripts/benchmark_v7.py --mode full` với `Qwen3.5-2B-Instruct-Q4_K_M.gguf` + ONNX INT8 models + `llama-server.exe`).
- [ ] Cân nhắc LightRAG pilot nếu eval phát sinh nhiều câu hỏi đồ thị liên văn bản (qua gate `experiments/lightrag_pilot/`).

### Đã hoàn tất trước đây (từng nằm trong kế hoạch)
- [x] Bearer Token Auth (`core/auth.py::require_admin`, SHA-256 constant-time).
- [x] IP-based sliding window rate limiting (`core/rate_limit.py`, SQLite locked → `503`).
- [x] Zero-PyTorch ONNX INT8 + `BM25S` mmap không pickle + `llama-server` HTTP sidecar.
- [x] Security headers (`nosniff`, `DENY`, `no-referrer`) + SSRF allowlist + ZIP-bomb guard.

---

## Verified Benchmarks & Performance Targets

### V7.1 Offline Retrieval Benchmark (68 câu — `catalog_v7_extended.json`)

| Metric | Target (Go/No-Go) | Actual (`hybrid_fast_path`) |
|--------|-------------------|-----------------------------|
| `Article Hit` | `>= 0.94` | **`0.9672`** |
| `MRR` | `>= 0.85` | **`0.8811`** |
| `Must Contain` | `>= 0.88` | **`0.8852`** |
| `Not Found Pass` | `1.0000` | **`1.0000`** |
| Retrieval P50 / P95 | `< 50 ms` | **`2.50 / 3.75 ms`** |
| Process RSS (offline) | — | **`66.69 MB`** |

### Windows LAN 8 GB RAM Full-Stack Target
- Tổng RAM đỉnh cả máy (OS + RAG + `llama-server`): `< 6.2 GB` (dư `>= 1.8 GB`); Lite mode (4–6 GB): `~3.8–4.5 GB`.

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
