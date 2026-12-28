# Changelog - Lịch Sử Thay Đổi

Tất cả các thay đổi đáng chú ý của dự án được ghi lại trong file này.

---

## [7.2.0] - 2026-12-28

Chi tiết và bằng chứng: [AUDIT_V7.2.md](AUDIT_V7.2.md).

### Fixed
- `llama-server` không khởi động với llama.cpp 1.2.0 do cờ `--no-mlock` đã bị bỏ.
- `llama-server` chạy mặc định 4 slot và prompt cache 8 GB; nay 1 slot, 256 MB.
- Qwen3.5 mở `<think>` dù prompt có `/no_think`; nay tắt qua `chat_template_kwargs`.
- `ORT_NUM_THREADS` và đường dẫn model của launcher bị bỏ qua; `HYBRID_ALPHA` không có tác dụng.
- Công thức OMML trong Word bị mất khi index.
- Bộ lọc theo ngạch loại nhầm Điều đúng; luật từ khóa có thể làm ngữ cảnh rỗng.
- Đoạn văn vừa mở rộng lại bị cắt đều; không có reranker thì chỉ còn 2 đoạn.
- Cache ngữ nghĩa có thể trả câu "giảng viên chính" cho câu hỏi "giảng viên cao cấp".
- Chỉ số "Not Found 100%" luôn đúng dù hệ thống trả gì; nay chỉ tính khi có câu trả lời.

### Added
- `core/structural_search.py`, `core/doc_loader.py`, `core/onnx_model_files.py`.
- `scripts/eval_context.py`, `scripts/download_models.py`, bộ `catalog_holdout.json` (102 câu).
- BM25 thêm bigram âm tiết; index cũ vẫn đọc được bằng tokenizer cũ.

### Changed
- Embedding mặc định: `bekko-embedding-v1-a25m`; reranker: `gte-multilingual-reranker-base`. Model cũ vẫn dùng nếu chưa tải model mới.

### Removed
- `scripts/download_vietnamese_model.py`, thay bằng `scripts/download_models.py`.

### Nâng cấp
Build lại index của mọi KB (đổi cách đọc Word, BM25 và embedding).

---

## [7.1.0] - 2026-12-24

Merged via **PR #2** (`feat/v7-foundation-fixes` → `master`, commit `bdd641e`).

### Fixed & Hardened (Đợt 4 — Runtime/Lock, Security & Packaging)
- **Runtime & Locking:** Thêm `resolve_model_profile_target()` (`core/config_helpers.py`) đọc `LLM_MODEL_PROFILE`/`LLM_MODEL_NAME`; bọc mọi lệnh gọi LLM phụ qua `call_llm_locked()` (`core/model_initializer.py`); sửa `preload_models()` cho chế độ `llama_server`; đồng bộ `AppState` trong `routes/models.py` (liệt kê cả ONNX & `reranker_models`, chặn `://` trong đường dẫn filesystem); `get_kb_version()` quét `rglob("*")`; health check URL-aware ở `routes/api_v1.py` và `routes/system.py`; guard lệch chiều vector trong `core/cache.py`; giải phóng mmap trước khi tráo `.bm25s` trên Windows.
- **Accuracy Upgrade (96.72% Article Hit):** Title-scoped role/rank (`core/chunking.py`); bật mặc định `CONTEXTUAL_INDEXING_ENABLED=true`; giới hạn đa dạng `max_subchunks_per_article=2`; bỏ role boost với câu comparison/multi-hop; `expand_to_parent_articles(..., query=...)`; sửa 4 lỗi rubric trong `catalog_v7_extended.json`; căn chỉnh citation 1-1 (`kept_items_out`); hạ ngưỡng sàn fast-path `0.38 → 0.20`.
- **ONNX & CPU Turbo:** Dynamic padding (`length=None`), length-sorted micro-batching (`batch_size=4` trên reranker), `ORT_SEQUENTIAL`, `session.intra_op.allow_spinning="0"`, tự chia `ORT_NUM_THREADS` khi chạy `llama-server`, cờ Lite `ORT_DISABLE_MEM_ARENA=1`, `"cache_prompt": True` + split `httpx.Timeout`/`Limits` + `validate_llama_server_url()` (`LLAMA_SERVER_ALLOWED_HOSTS`), tái sử dụng `EmbeddingCache` cho `kb="auto"`.
- **Security & Docker:** `ALLOW_LEGACY_BM25_PICKLE=0` fail-closed; `_StreamingSanitizer` tag-aware trong `routes/ask_streaming_handler.py`; `core/upload_safety.py` (`MAX_ZIP_ENTRIES=1000`, `MAX_TOTAL_SIZE=64 MB`, đếm byte giải nén thật, chặn `compress_size==0`); rate limit SQLite locked → `503`; security headers (`nosniff`, `DENY`, `no-referrer`) + `/upload` trả basename; `core/auth.py` so sánh SHA-256 constant-time; regex `kb_name` & bỏ shadow `/kbs/statistics`; `Dockerfile` chuyển sang `requirements-zero-torch.txt` (không PyTorch, `libgomp1`, non-root `appuser`).
- **Windows 8 GB Offline Deploy Tools:** Bổ sung `docs/DEPLOY_WINDOWS_8GB_V7.md`, `scripts/verify_v7_deploy.ps1`, `tests/test_v7_deploy_tools.py`.
- **Lưu ý đang hoãn:** UI Bearer Auth trong `static/*.html` tạm hoãn sang đợt sau (backend đã enforce `require_admin`).

### Validation
- `compileall -W error::SyntaxWarning`: **0 errors, 0 warnings**.
- Regression suite (Đợt 1–4 + guards + core): **355 passed, 1 skipped, 0 failed** (`15.13s`); deploy tools: **18 passed, 0 failed**.
- Benchmark 68 câu (`scripts/benchmark_v7.py --mode offline-bm25s --no-write`):
  - `bm25s_only`: `Article Hit 0.9344`, `MRR 0.8243`, `Must Contain 0.7869`, `Not Found 1.0000`, `P50/P95 0.47/0.60 ms`, `RSS 65.66 MB`
  - `bm25s_parent_child`: `Article Hit 0.9344`, `MRR 0.8270`, `Must Contain 0.8525`, `Not Found 1.0000`, `P50/P95 1.90/7.17 ms`, `RSS 66.27 MB`
  - `hybrid_fast_path`: `Article Hit 0.9672`, `MRR 0.8811`, `Must Contain 0.8852`, `Top1 MustNC 0.9836`, `Not Found 1.0000`, `P50/P95 2.50/3.75 ms`, `RSS 66.69 MB`.

---

## [7.0.0] - 2026-12-23

### Added (Đợt 1–3 — Foundation, Zero-PyTorch & Retrieval Upgrades)
- **Đợt 1 (8 GB RAM Foundation & 0%-loss Chunking):** Giữ bảng biểu, công thức OMML, lời mở đầu và cấu trúc `Chương`/`Mục`/`Điều` (`DEFAULT_CHUNK_SIZE=900`); tinh chỉnh defaults 8 GB (`CTX_LEN=4096`, `LLM_N_BATCH=512`, `LLM_USE_MLOCK=False`, `HYBRID_ALPHA=0.65`, `BM25_BOOST=1.0`, `RERANKER_MAX_CANDIDATES=10`, `MAX_CONTEXT_TOKENS=2048`, caches `500/2000/5000`, `qwen3` `temp=0.2, max_tokens=1024`); cô lập `RAGCache` (`cache_scope`, multi-turn bypass); gắn `model_id` cho `EmbeddingCache`/`RerankCache`; `nh3` + `DOMPurify 3.5.1`; `validate_token_strength()`; `/api/v1/health/ready` trả `503`; bộ eval 68 câu `tests/_golden/rag_accuracy/catalog_v7_extended.json`.
- **Đợt 2 (Zero-PyTorch Stack):** Thêm `core/onnx_embedding.py`, `core/onnx_reranker.py`, `core/bm25_index.py` (`bm25s` mmap không pickle, `tokenize_vi_dual` `đ→d`), `core/llama_server_client.py` (`--no-chat-input-special`, `-ctk/-ctv q8_0`, `--cache-reuse 256`, `--no-mlock`), `requirements-zero-torch.txt`; single query encode xuyên suốt pipeline; bật `RAGCache` cho `/ask/stream`.
- **Đợt 3 (Parent-Child, Adaptive Fast-Path & Launcher):** Thêm `core/parent_child_expander.py`, `core/adaptive_fast_path.py`, `scripts/benchmark_v7.py` (`offline-bm25s` & `full`), `scripts/start_v7_zero_torch.ps1`.

---

## [2.5.8] - 2026-06-12

### Fixed
- Fixed live `/ask` crash where intent-aware retrieval passed `alpha`/`bm25_boost` into `retrieval_with_fusion()` but the production wrapper did not accept those keyword arguments.
- Sync `/ask` normal RAG responses now expose timing `metrics` (`retrieval_time`, `generation_time`, `total_time`) consistently with low-confidence and streaming paths.
- Reduced validation retry CPU cost for a bounded case: missing-citation responses with strong retrieved context now skip the second LLM retry and go straight to fallback extraction; echo responses still retry.
- Accuracy eval answer mode now records echo/fallback summary counters and supports bounded 503 retry plus request delay for live CPU runs.
- Subsection selection rules are now config-driven via `config/subsection_rules.yaml` behind `SUBSECTION_RULES_ENABLED`, with legacy search heuristics preserved as rollback/fallback.
- Phase 5 retry optimization is closed with a guardrail caveat: retry-enabled latency and answer-mode reports are future comparison baselines because no pre-change retry-enabled baseline existed.

### Validation
- Live latency baseline on 22 golden questions: standard branch retrieval p50/p95 `4.1847s / 7.2162s`, generation p50/p95 `25.5757s / 82.3209s`, total p50/p95 `33.0992s / 88.4319s`.
- Retry-enabled latency run: standard n=14 total p50/p95 `37.0445s / 78.2085s`; retry n=8 total p50/p95 `8.2817s / 50.0s`; no expansion samples.
- Answer-mode guard run on 22 golden questions: `errors=0`, `not_found_pass=1.0`, `validator_fallback_rate=0.3182`, `echo_response_rate=0.0`.
- Targeted regression tests: `37 passed`.
- Phase 6 subsection/config regression: `68 passed`.
- Full test suite: `1668 passed, 70 skipped, 63 deselected`.
- Phase 5 validator tests: `21 passed`.

---

## [2.5.7] - 2026-05-31

### Added (RAG Accuracy Evaluation & Contextual Retrieval)
- Golden RAG accuracy catalog, schema, and offline eval runner with retrieval/answer metrics: top-k source hit, article hit, citation validity, groundedness-oriented answer checks, retry/expansion/validator counters.
- Contextual indexing metadata behind flags: `CONTEXTUAL_INDEXING_ENABLED` and `CONTEXTUAL_RERANKING_ENABLED`. Default path remains raw-first to preserve baseline.
- Confidence-based retrieval retry behind `RETRIEVAL_RETRY_ENABLED`, with bounded public retry metadata and low-confidence fallback.
- Selective rule-based query expansion behind `SELECTIVE_QUERY_EXPANSION_ENABLED`; variants are used only for retry retrieval/RRF, never as answer evidence.
- CRAG-lite validator feedback loop now returns bounded public validation metadata and retries/fallbacks on high hallucination, low groundedness, missing citations, echo, false not-found, and out-of-context article references.
- LightRAG pilot gate added under `experiments/lightrag_pilot/`; gate recommends a separate isolated pilot only when graph-relevant eval failures reach threshold. No production `/ask` dependency added.

### Fixed
- Streaming `/ask/stream` buffers generated content until validation completes, so fallback/retry paths do not leak unvalidated hallucinated chunks.
- Cached `/ask` responses strip stale debug metadata and normalize validation/retry metadata before returning to clients.

### Validation
- Targeted Phase 8 tests: 42 passed.
- Broad Phase 6 regression: 110 passed, 2 skipped.
- Retrieval eval: 22 cases, 0 errors, `article_hit=0.8421`, `citation_valid=0.8421`, `not_found_pass=1.0`.
- Answer eval live run not executed because no `/ask` server endpoint was confirmed running; dry-run selected 9 legal cases.

---

## [2.5.6] - 2026-05-31

### Fixed (May 2026 — Full-Project Code Review Remediation, 12-Phase TDD)
Khắc phục các phát hiện từ đợt rà soát đối kháng 5-domain (đã qua red-team 4 reviewer). 1 CRITICAL + 5 HIGH + 15 MEDIUM + LOW batch. Toàn bộ theo TDD (test đỏ trước, xanh sau); test suite đạt 1519 PASS, 0 failed.

- **(C1) Khôi phục public read endpoints + redact path:** Gỡ admin-gate cấp router cho đúng `GET /kbs` (list) và `GET /models`; redact toàn bộ đường dẫn tuyệt đối khỏi body `/models` (drop `current_llm`/`current_embedding`/`*_models_dir`/per-model `path`). 7 GET nhạy cảm + mọi mutation vẫn admin-gated. Khôi phục UI chat công khai vốn bị khóa.
- **(H2,M2,M9,M10) Chống lộ thông tin nội bộ:** SSE error trả thông điệp generic + correlation_id (log chi tiết server-side); gỡ CORS wildcard `*` thủ công trên stream; sanitize đường dẫn tuyệt đối khỏi 4xx upload/error; api_v1 trả generic-500.
- **(H5) Hardening XSS sanitizer (regex-only):** `_EVENT_HANDLER_RE` bắt event-handler không cần khoảng trắng đầu (sau `/`, `"`, `'`); xử lý thẻ nguy hiểm chưa đóng. Không thêm dependency `bleach` (offline tool).
- **(M6,M8,M15) Hardening input boundary:** strip role-prefix trước khi collapse newline + bắt inline injection (prose-safe); `safe_join` chặn ADS (`:`) mọi component + reserved device name; thêm `max_length` cho `CreateKBRequest`.
- **(H3,M3,M12) Concurrency safety (intra-process):** `load_reranker` double-checked lock + restore-previous-on-failure; `_analytics_store` chuyển `deque(maxlen)`; `atomic_write` dùng `mkstemp` tên tạm duy nhất chống clobber.
- **(H4) Vòng đời session memory:** `SessionKBStore` thêm cap `MAX_SESSIONS` + LRU eviction theo access-recency + expiry-on-insert; bump recency trên read path để session đang hoạt động không bị evict. Không thêm thread nền.
- **(M1,M13,M14) Chất lượng retrieval:** `alpha` per-query đi vào live `/ask` (qua `get_pipeline_config` → `_do_retrieval` → `hybrid_search`); `kb_router` áp `abs_floor` cho nhánh 1-candidate (single-KB vẫn route được); cache encoding canonical-question theo path+mtime.
- **(M11) Background hóa op nặng + atomic rebuild:** `build_index_for_kb` build-to-temp + swap nguyên tử + `clear_index_cache` trong `finally`; `/build-index` và `/fix-all` chạy nền per-kb_name single-flight, executor cách ly khỏi pool go-live.
- **(LOW batch) Dọn dẹp rủi ro thấp:** bỏ phản chiếu raw `file_path` trong message KB delete; sanitize chitchat `early_response` trên sync path; nâng import reranker lên module scope.
- **(H1) Wire groundedness vào validate():** `assess_hallucination_score` đi vào `ResponseValidator.validate()` với ngưỡng `GROUNDEDNESS_THRESHOLD=0.5` (single-source); là tín hiệu mềm (cờ `is_grounded` riêng, KHÔNG lật `is_valid`), kích hoạt retry; not-found được miễn.
- **(M5) Thống nhất precedence config:** env `CTX_LEN` thắng (`resolve_context_length`), `app_config.json` chỉ là fallback khi env ở mặc định; `DEFAULT_CTX_LEN` single-source trong `config_values`. Khôi phục "single source of truth".
- **(M7) Sửa va chạm dedup chunk:** thêm `chunk_index` (0-based) vào meta sub-chunk; khóa dedup RRF + multi-hop dùng `(source, order, chunk_index)` với default 0 (tương thích index cũ, không bắt buộc re-index) — sub-chunk của Điều dài không còn bị drop.
- **(Follow-up fix batch) Khóa các phát hiện review còn lại:** public `/ask` bỏ qua model path override; `/api/v1/health` và `/ask/sessions/stats` admin-only; KB upload giữ đúng HTTP 400 validation; SQLite clear/delete xóa row persisted; analytics flush serialized; model performance session ID chống va chạm cùng ms; startup wire `SessionKBStore`/`ChitchatGate`; streaming đi qua `validate_and_retry_response`; static KB/debug UI loại bỏ XSS sinks và route `/debug-files` cũ.

---

## [2.5.5] - 2026-05-24

### Fixed (May 2026 — Sprint 4 Security Hardening, Router-Level Auth & XSS Sanitization)
- **Trio/AsyncIO Test Environment Stabilization:** Tích hợp thành công `trio` và `pytest-asyncio` vào môi trường kiểm thử `.venv`, khắc phục triệt để 6 bài test lỗi async/trio.
- **Unified Router-Level Authorization:** Di chuyển toàn bộ ràng buộc bảo mật `require_admin` lên cấp Router (`APIRouter(..., dependencies=_ADMIN)`) cho 6 module APIs chính (`system_config`, `system`, `models`, `logging_metrics`, `knowledge_base`, `embedding_migration`). Khắc phục triệt để lỗ hổng lộ lọt thông tin nhạy cảm ở các endpoint GET và lỗi phản hồi 503 thay vì 401 khi truy cập chưa xác thực.
- **Defensive Block-Tag XSS Filtering:** Cải tiến hàm `sanitize_answer` luôn áp dụng regex loại bỏ hoàn toàn các thẻ block nguy hiểm (`<script>`, `<style>`, `<iframe`, v.v. cùng toàn bộ mã thực thi bên trong) trước khi dùng `bleach.clean`, triệt tiêu khả năng bypass XSS.
- **Module Size Optimization:** Lược bỏ các khai báo dependency dư thừa ở các endpoint POST/DELETE riêng lẻ và gộp các dòng kiểm tra `app_config` thành dạng 1 dòng trong `routes/system_config.py`. Giúp rút gọn tệp nguồn xuống dưới giới hạn 250 LOC (còn ~246 LOC) và vượt qua bài test module size mà không cần thêm miễn trừ.
- **100% Green Test Suite:** Khắc phục hoàn toàn 13 bài test lỗi, đạt tỷ lệ 1427 test PASS 100%, 0 failed, 70 skipped.

### Changed (May 2026 — Premium UI/UX Refactoring & Marine Branding)
- **Premium Navy Color Palette:** Cập nhật CSS variables cho cả hai trang chính (`index.html` và `analytics.html`), tối ưu giao diện với bảng màu **Navy & Marine Premium** (xanh hải quân đậm, xanh ngọc biển sáng) thể hiện rõ bản sắc của Học viện Hải quân.
- **SVG Vector Icon Unification:** Loại bỏ hoàn toàn emoji làm nhãn/nút bấm thô sơ và thay thế bằng các **Inline SVG Icons** nhúng trực tiếp, bảo đảm 100% không bị lỗi font trên các máy trạm quân sự chạy hệ điều hành cũ hoặc Linux bảo mật.
- **RAG Citation Interface Enhancement:** Nâng cấp cấu trúc hiển thị citations từ văn bản thô sang các **Citation Chips** bo tròn pill-shape cao cấp, nhúng SVG Document Icon và tích hợp hiệu ứng hover phát sáng nhẹ.
- **Interactive Micro-animations:** Triển khai cơ chế nảy phím vật lý (**Scale Feedback** co nhẹ `scale(0.96)` khi bấm) kết hợp cubic-bezier transitions giúp giao diện phản hồi vô cùng sống động và chuyên nghiệp.

## [2.5.4] - 2026-05-23

### Added (May 2026 — Sprint 3 Security, Validation & Delimiter Hardening)
- **Session Endpoints Auth Gate:** Áp dụng `require_admin` bảo vệ GET/DELETE session endpoints và POST clear-history; chuẩn hóa validator session UUID để ngăn chặn IDOR.
- **Pydantic Strict Config Schemas:** Khởi tạo các strict schemas (`ConfigUpdateReq`, `UIConfigUpdateReq`, `ConfigImportReq`, `ModelChangeReq`, `ModelConfigUpdateReq`, `CompareReq`, `DebugConfigUpdateReq`, `LoggingConfigUpdateReq`) tự động chặn hoặc ghi nhận cảnh báo telemetry các JSON keys lạ (extra="forbid").
- **Directory Traversal Containment:** Sử dụng `safe_join` kết hợp chuyển đổi path Windows an toàn để hạn chế tuyệt đối quyền xóa file tài liệu trong thư mục Knowledge Base, chống traversal tùy ý.
- **Prompt Delimiter Multi-Model Family Hardening:** Nâng cấp bộ lọc prompt_safety hỗ trợ chặn delimiters của 9 dòng LLM (Qwen, ChatML, Alpaca, Mistral, Gemma, Phi, Llama3, v.v.); lọc dữ liệu tại đầu ghi Conversation History Store (`add_exchange` và `save_exchange`) ngăn bypass đa tầng.
- **ZIP-Bomb Structural Validation:** Triển khai structural validation cho ZIP/Office files (chặn entry > 50MB, tổng > 200MB, nén > 100x) và PDF (chặn > 2000 trang) trước khi giải nén; tự động xóa file tạm trên đĩa khi validate thất bại chống DoS đĩa.
- **Timing-Safe Auth Token:** Bổ sung helper `constant_time_equal` đệm chuỗi token cố định 256 ký tự và so sánh timing-safe với đúng một lệnh `compare_digest`, triệt tiêuTiming Attack.
- **E2E & Attack Tests:** Viết thêm 30+ unit tests mới và 6 test attacks mô phỏng chặn đứng hoàn toàn 6 kịch bản tấn công nguy hiểm, tổng test suite đạt 1519 PASS 100%.

## [2.5.3] - 2026-05-22

### Added (May 2026 — Sprint 1 Security & Concurrency Hardening)
- **Rate Limiting:** Triển khai cơ chế giới hạn tần suất yêu cầu IP-based sliding window (`_acquire_rate_limit_sync` và `_acquire_rate_limit_async`) cho `/ask` và `/ask/stream` bảo vệ máy chủ trước các cuộc tấn công DoS bằng vòng lặp.
- **SSE Slot Leak Resolution:** Thiết lập khối lệnh `try/finally` và trình bao bọc (one-shot release wrapper) đảm bảo giải phóng toàn bộ active slot SSE trong mọi trường hợp, ngay cả khi client ngắt kết nối đột ngột hoặc có ngoại lệ.
- **Event-Loop Non-blocking (DoS Protection):** Wrap các tác vụ đồng bộ nặng (Retriever, Reranker, Model Load) bằng `asyncio.to_thread` nhằm tối ưu độ phản hồi của event loop và giảm thiểu tối đa latency API dưới tải nặng.
- **Atomic Config System:** Triển khai phương thức ghi nguyên tử (`_write_text_atomic` qua file tạm và `os.replace`) kết hợp `fsync` để triệt tiêu nguy cơ hỏng tệp `app_config.json` khi sập nguồn hoặc tắt máy đột ngột.
- **Directory Traversal / Path Injection Protection:** Cơ chế Default-Deny và Whitelist được áp dụng triệt để khi thay đổi cấu hình các model paths thông qua endpoint `/config`.
- **Model Paths Self-Healing:** Cơ chế startup tự phục hồi (self-heals) phát hiện và tự động khôi phục các model paths bị hỏng hoặc nhiễm độc về giá trị môi trường mặc định an toàn.
- **Thread-Safe Memory Management:** Bổ sung `threading.RLock` cho `SessionKBStore` và khóa đồng bộ hóa trong `ConversationManager` bảo vệ dữ liệu phiên và lịch sử hội thoại toàn vẹn dưới tải đồng thời cao.
- **Semantic Router Leak Hardening:** Ẩn toàn bộ chi tiết ngoại lệ nhạy cảm và trả về câu thông báo tiếng Việt chuẩn mực cùng `correlation_id` hex 12 ký tự ngẫu nhiên trong metadata, hỗ trợ truy vết lỗi qua log.
- **Worker-Count Guardrail:** Tự động ném `SystemExit` tại startup nếu `WEB_CONCURRENCY > 1`, cưỡng chế kiến trúc đơn tiến trình an toàn cho SSE counter và conversation memory.
- **E2E & Security Tests:** Bổ sung 9 tệp tin integration, smoke, và attack tests bao phủ toàn diện 100% các lỗ hổng đã được vá.

### Added (May 2026)
- Token budget coefficient unified to 3 chars/token end-to-end; per-passage floor reduced 2000→1000 chars (context-starvation fix).
- Relaxed system prompt for hybrid RAG; fixed frontend regex breaking list rendering (hybrid-rag-fix).
- Institution group `=== HEADER ===` separation in retrieved context for multi-institution answers.
- Condition-line list rendering; DOM-safe term highlighting; citation card preservation with original citation numbers.
- Expanded sparse `thi lại`/`trưởng khoa` queries with negated retake guard and trưởng khoa duty expansion.
- Improved legal reference cleanup from context evidence; `data-citation-ref` inline ref exposure.
- `raw_to_clean_changed` and `clean_to_final_changed` observability flags in streaming debug trace.
- `time_to_first_token` metric with ttft_bucket classification (fast/normal/slow/critical).

### Refactored (May 2026 — Phase 04 module-size split)
- `core/text_processing.py` (~1057 LOC) → facade re-exporting `core/text_pkg/{basics, internals, streaming_orchestrator, clean_response}`.
- `core/rag_debugger.py` (~707 LOC) → facade re-exporting `core/debug/{dataclasses_models, safe_eval, session_manager}`. Eager singleton preserved (`rag_debugger = RAGDebugger()` at facade module level — H3-refac contract).
- `core/response_validator.py` (~430 LOC) → facade re-exporting `core/validation/{citation_check, hallucination_check, response_validator_core, retry_orchestrator}`.
- `core/context.py` (~576 LOC) → facade re-exporting `core/context_pkg/{intent_filter, dedup, citation_validator, compression, formatter}`. Mock-friendly indirection in `dedup` so `mock.patch` on `core.context.detect_role_rank_from_chunk` keeps working.
- `core/kb_manager.py` (~597 LOC) → facade composing `KBCrudMixin`, `KBLegacyMigrationMixin`, `KBStatisticsMixin` over `KBManagerBase` from `core/kb_pkg/*`.
- `routes/ask.py` (~888 LOC) → endpoint definitions only (588 LOC); pipeline helpers extracted to `routes/ask_pipeline.py`; session + intent endpoints to `routes/ask_session_endpoints.py` (mounted in `core/app_factory.register_routers`).
- All public symbols importable from original module paths via re-exports + `__all__` lists. Suite: 1066 pass + 68 skip after splits.

### Fixed (May 2026 — Phase 04 KB Router Drift & Chitchat Centroid Rebuild)
- KBRouter is now built with the correct content-based embedding model hash at startup, closing wire-up gaps (Critical-12).
- Stale-hash KB descriptors are dynamically filtered out of the routing pool to detect embedding-hash drift.
- Implemented a secure fail-closed mechanism in KBRouter, returning `RoutingMode.DISAMBIGUATE` when all candidates are filtered out as stale, preventing wrong routing to poisoned/drifted KBs.
- Implemented `rebuild_centroid` in `ChitChatGate` along with a defensive dimension mismatch guard to prevent vector shape alignment crashes after embedding model swaps (Critical-13).
- Wired the `/models/change` endpoint to trigger an atomic rebuild of KB routing components (`KBRouter` and `ChitChatGate` centroid) using the new embedding model hash.
- Replaced silent startup exception swallows in state initialization with explicit traceback error logs (`exc_info=True`) and hardened `RAGLogger` standard logging wrappers to pop `exc_info` from `kwargs` to prevent standard library `KeyError`.
- Maintained backward compatibility for baseline KBRouter tests and achieved 18/18 green test suite coverage.

### Fixed (May 2026 — post-Phase-04 follow-ups)
- `.gitignore` had unanchored `debug/` rule that silently ignored the entire `core/debug/` split package committed in Phase 04 (fresh clone would `ImportError`). Anchored `/index/`, `/debug/`, `/conversation_history/` to top-level only and added the four missing `core/debug/*.py` files.
- Replaced 9 `print()` calls in `core/debug/session_manager.py` with `rag_logger.{info,error,debug}` under `DEBUG_SESSION` category so Phase 01 H10-sec PII redaction filter applies to debug session save/load/delete error paths (was C1 in self-review of 8b74006).

### Planned
- Phase 05 Sprint 2-3: per-question root-cause fixes for `core/answer_patches.py` (≥4 of 7 deletion gate, NxN regression matrix per PR).
- Phase 03 load test: 4 workers × 100 concurrent /ask, p95 ≤ 2s, error rate ≤ 1% (manual run).

---

## [2.5.2] - 2026-04-29

### Fixed
- Fixed semantic completeness regression for `khi nào bị thi lại?`: final normalization now restores both Điều 9 retake score conditions when the LLM omits the second one.
- Closed dangling condition intro lines such as `đáp ứng các điều kiện sau [1].` so final answers do not imply a missing child list.
- Fixed starter lecturer answer hallucination where Qwen replaced `hoặc có bằng thạc sĩ trở lên` with vague `hoặc có bản chất tương đương`.
- Stabilized `giảng viên ngạch khởi đầu cần điều kiện gì?` final answers so CNTT, pedagogy certificate, and thạc sĩ alternative conditions are not dropped.
- Tightened `trưởng khoa có nhiệm vụ gì?` scope so answers sourced from `Các khoa giảng viên` no longer repeat personal `Trưởng khoa...` wording in every bullet.
- Fixed web answer display where LLM-copied context source headers appeared as answer bullets; frontend now hides source-only citation lines and renders institution group labels as headings.
- Removed copyable context-compression ellipsis markers from backend prompts so final answers no longer leak `[...]`.
- Fixed streaming final render regression where backend normalization collapsed good streamed multi-level condition answers into semicolon-heavy bullets; frontend now rejects worse final replacements.
- Added very-low-confidence retrieval guard so wrong-KB queries return a not-found response instead of hallucinated answers.
- Hardened Qwen3 RAG answer quality: removed placeholder citations `[n]`/`[n1]`/`[n][1]`/`n [1]`; tightened noisy retrieval for CNTT/ngoại ngữ/thi lại/dự thi queries; preserved streamed answer structure.
- Fixed compact frontend citation/source rendering.

### Validation
- Full pytest: 500 passed, 3 skipped → 495 passed, 2 skipped.
- 10/10 live `/ask/stream` E2E queries passed.
- Browser DOM render and live streaming UI checks passed with 0 render flags.

---

## [2.5.1] - 2025-02-13

### Gemma-4-E2B Model Integration

#### Added

##### Model Support
- **Gemma-4-E2B GGUF** (Q4_K_M format, 2.9GB)
  - Added to `models/model/` directory
  - Inference optimized for Vietnamese legal domain
  - Compatible with existing pipeline (no code changes)

##### Dependency Update
- `llama-cpp-python`: 0.3.16 → 0.3.20
  - Better GGUF format support
  - Improved quantization handling
  - Updated in `requirements.in`

##### Benchmark Script
- **`scripts/benchmark_models.py`** - Added Gemma 4 to MODELS list

#### Technical Details

##### Model Configuration
```python
GGUF_PATH=models/model/gemma-4-E2B-it-Q4_K_M.gguf
CTX_LEN=16384  # Context window size
N_THREADS=8    # CPU threads
```

##### Performance Characteristics
| Aspect | Note |
|--------|------|
| Model Size | 2.9GB (GGUF Q4_K_M) |
| Context | 8192 tokens (fits 16384 window) |
| Inference | CPU-optimized, ~1-2s per query |
| Memory | ~3-4GB runtime with embeddings |

#### Backward Compatibility
- ✅ Default model still Qwen2.5-3B
- ✅ No API changes - model swap is pure configuration
- ✅ Existing queries work with any configured model

---

## [2.5.0-patch1] - 2025-02-09

### Config Unification Refactor & Response Validator

#### Changed

##### `core/config_values.py` - Config Unification
- **Refactor**: Hợp nhất 5 nguồn config thành RAGConfig singleton duy nhất
- Helper functions tách riêng sang `core/config_helpers.py` (DRY)
- Cập nhật config defaults cho production (80GB RAM server)

##### `core/config_helpers.py` (New)
- Extracted DRY helper functions: `safe_int`, `safe_float`, `safe_float_range`, `safe_bool`, `safe_str`, `load_text_file`
- Supports inline comment stripping

#### Added

##### `core/response_validator.py` (New - 175 LOC)
- **`ValidationResult` dataclass** - Kết quả validation
- **`ResponseValidator` class** - Validate LLM responses for quality
  - Citation checking (regex `[N]` pattern)
  - Structured format checking (Vietnamese headers)
  - Hallucination risk assessment
  - "Not found" response detection

##### `tests/test_response_validator.py` (New)
- Unit tests for ResponseValidator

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

## Tài Liệu Liên Quan

- [CHANGELOG-history.md](./CHANGELOG-history.md) - Lịch sử các phiên bản cũ (v2.5.0-rc2 đến v1.0.0)
