# Code Review hợp nhất — Toàn dự án (Adversarial, 5 domain song song)

Date: 2026-05-30 19:44 | Scope: toàn bộ application code (core/, routes/, pipelines/, adapters/, static/) + uncommitted diff
Method: 5 code-reviewer song song (adversarial) + lead adjudication có verify code trực tiếp.

## Quyết định môi trường (verified — chốt severity)

- **Single-worker bắt buộc**: `index_and_run.py:17-24` raise FATAL nếu `WEB_CONCURRENCY>1`; `uvicorn.run(app)` không workers. → Mọi rủi ro "multi-worker desync/corruption" KHÔNG xảy ra trong deploy hợp lệ. Race còn lại chỉ trong-process (threadpool).
- **bleach KHÔNG có trong requirements*.txt** (verified, grep exit 1): đường XSS server thực tế = regex fallback, không phải bleach.
- **`core/_atomic_io.py` (bản tmp-unique an toàn) là dead code** (verified: 0 importer ngoài test).
- Đường `/ask` live dùng `routes/ask_pipeline._do_retrieval` (gọi thẳng `state.hybrid_search`), KHÔNG qua `pipelines/`. `pipelines/` là đường phụ.

## Tổng hợp severity (sau adjudication)

| # | Severity | Finding | File:line | Verdict |
|---|---|---|---|---|
| C1 | **CRITICAL** | Diff chưa-commit dời `_ADMIN` lên router-level → khóa cả GET reads; UI chat công khai gọi `/kbs`,`/models` không token → hỏng | knowledge_base.py:23, models.py:20, system_config.py:20, system.py, logging_metrics:15, embedding_migration:15 | ACCEPT (verified) — cần user quyết chủ đích |
| H1 | HIGH | Groundedness check chết: `validate()` chỉ gọi hedging-counter; `assess_hallucination_score` (token-overlap, có test) không wire → câu bịa tự tin pass | validation/response_validator_core.py:69 + hallucination_check.py:61 | ACCEPT (verified) |
| H2 | HIGH | SSE yield `str(e)` thô ra client (public endpoint) → rò path/model nội bộ, bỏ qua sanitizer | ask_streaming_handler.py:350-356 | ACCEPT |
| H3 | HIGH | `load_reranker` không lock (khác load_llm/load_emb) → double-load model multi-GB (OOM) / reader đọc None | model_initializer.py:321-384 | ACCEPT |
| H4 | HIGH | `SessionKBStore` phình vô hạn: `cleanup_expired()` không được prod gọi, không max-cap; mỗi session giữ embedding float32 tới restart | session_kb_state.py:148 | ACCEPT |
| H5 | HIGH | XSS server boundary yếu khi thiếu bleach: regex fallback bỏ lọt `<img src=x/onerror=...>` (event-handler regex cần `\s+on`) | output_safety.py:16-21,37-40 | ACCEPT (defense-in-depth: frontend DOMPurify còn chặn) |
| M1 | MEDIUM | `alpha` per-intent (legal .7/tech .8/def .85) đọc nhưng không truyền vào hybrid_search ở CẢ 2 đường → fusion tuning là no-op | base_pipeline.py:44,57 + ask_pipeline._do_retrieval:161 | ACCEPT (hạ từ HIGH: suy giảm chất lượng, không crash) |
| M2 | MEDIUM | CORS wildcard `*` hardcoded trên stream → phá deny-by-default; bất nhất với sync /ask | ask.py:177,310,346 | ACCEPT |
| M3 | MEDIUM | Race `_analytics_store` (list global không lock) append+slice vs iterate trên threadpool → "list changed size"/mất record | analytics.py:42,67-71 | ACCEPT (intra-process, thật) |
| M4 | MEDIUM | `RAGConfig.reload()` gán ~60 attr không lock → reader đọc config nửa cũ nửa mới | config_values.py:222-226 | ACCEPT |
| M5 | MEDIUM | `n_ctx` lấy từ app_config.json, không phải `CTX_LEN` → mâu thuẫn "single source of truth"; sửa .env+reload vô tác dụng | model_initializer.py:146-149 | ACCEPT |
| M6 | MEDIUM | prompt_safety collapse newline TRƯỚC regex role-prefix (MULTILINE) → `^` chỉ khớp đầu chuỗi, inject `System:` giữa câu sống sót | prompt_safety.py:65-76 | ACCEPT |
| M7 | MEDIUM | RRF/dedup: sub-chunk cùng Điều chia sẻ `order` key → phần sau bị âm thầm bỏ | rrf_fusion.py:127 + chunking.py:111 | ACCEPT (cần confirm) |
| M8 | MEDIUM | `safe_join` thiếu check ADS(`:`)/reserved-device dù docstring khẳng định; knowledge_base.py:478 `file_path` không qua safe_filename | path_safety.py:88-134 | ACCEPT (admin-gated, MEDIUM) |
| M9 | MEDIUM | upload 4xx detail rò path tuyệt đối (OSError str); error_handlers cho 4xx detail qua nguyên văn | upload_safety.py:149 + error_handlers.py:98 | ACCEPT |
| M10 | MEDIUM | `str(e)` lọt ra client ở api_v1 (admin-only) — bất nhất generic-500 | api_v1.py:290,357,504,525 | ACCEPT |
| M11 | MEDIUM | Heavy sync ops block worker không timeout: /build-index, /embedding/.../fix-all (rebuild ALL KB) | knowledge_base.py:209 + embedding_migration:92 | ACCEPT (admin) |
| M12 | MEDIUM | atomic_write tmp tên cố định `.tmp`: 2 thread ghi cùng file JSON → đè tmp. (Multi-worker bị guard chặn; còn lại intra-process) | atomic_write.py:5 | ACCEPT (hạ từ CRITICAL nhờ single-worker guard) |
| M13 | MEDIUM | `kb_router` nhánh 1-candidate bỏ qua `abs_floor` → query vô nghĩa vẫn auto-route tự tin | kb_router.py:222 | ACCEPT |
| M14 | MEDIUM | `re-encode` toàn bộ canonical questions (CSV) mỗi request trên CPU | qa.py:23-33 | ACCEPT (perf) |
| M15 | MEDIUM | `CreateKBRequest` thiếu max_length/charset ở Pydantic | knowledge_base.py:55-60 | ACCEPT (admin) |

LOW (gộp): sync /ask không global concurrency cap (ask.py:362); reflect file_path vào message (knowledge_base.py:485); /ask/sessions/stats public lộ counts; chitchat early_response sync không qua sanitize_answer; reranker dynamic import trong handler (models.py:231); per-process cooldowns (chấp nhận do single-worker).

## Điểm tích cực (verified)

- **Auth gating mutation toàn diện & đúng**: mọi POST/PUT/DELETE đổi-trạng-thái đều gated (router-level hoặc per-route). 0 mutation endpoint hở. Token compare constant-time, fail-closed 503 khi unset.
- `path_safety` xử lý kỹ Windows (UNC, device, NFC, zero-width, percent-encoding, junction/symlink) cho `safe_filename`.
- Đường render markdown chính frontend (marked → DOMPurify → DOM API) sạch.
- SSE disconnect: poll is_disconnected + sync_gen.close() + double-release guard.
- error_handlers sanitize 5xx + correlation_id + chống log-injection (trừ SSE in-band — H2).
- Single-worker guard chủ động (index_and_run.py:17) thể hiện nhận thức rõ về giới hạn concurrency.

## Mâu thuẫn giữa reviewer — đã adjudicate

Agent routes/API báo "reads công khai OK", agent frontend báo CRITICAL khóa reads. **Không thực sự mâu thuẫn**: agent routes/API chỉ được giao soi *mutation* endpoint (đúng phạm vi — mọi mutation gated), không xét hệ quả router-level dependency lên GET. Agent frontend lần fetch UI nên bắt được. Verified: diff dời `_ADMIN` lên `APIRouter(dependencies=...)`, frontend grep `Authorization`=0. → C1 đứng vững.

## Câu hỏi chưa giải đáp (cần user quyết — KHÔNG tự đảo ngược)

1. **C1**: dời `_ADMIN` lên router-level (khóa reads) là **hardening chủ đích** (→ cần thêm cơ chế Bearer token vào frontend) hay **regression** (→ revert reads về public, chỉ giữ mutation gated)? Working tree hiện HỎNG UI chat dù theo hướng nào.
2. **H1**: groundedness để off có chủ đích (sợ false-positive loại bỏ câu đúng) hay quên wire? Wiring lại sẽ đổi hành vi validation.
3. **H5**: bleach có chắc được cài trong môi trường prod không? Nếu không → cần đưa vào requirements.txt chính HOẶC làm cứng regex fallback.
4. **M7**: sub-chunk order-collision là regression hay chunking cố ý không tách Điều dài?
