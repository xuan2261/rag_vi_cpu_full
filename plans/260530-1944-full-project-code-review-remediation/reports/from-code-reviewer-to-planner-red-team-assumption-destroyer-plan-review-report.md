# Red-Team (Assumption Destroyer) — Plan Review

Date: 2026-05-30 | Lens: ASSUMPTION DESTROYER / Scope Auditor | Target: `plans/260530-1944-full-project-code-review-remediation/`
Method: spot-check mọi file:line trong phase files vs code thật (grep/read). Báo cáo nguồn viết từ snapshot — line có thể trôi.

Verdict: **2 sai-tiền-đề nghiêm trọng (Phase 07), 1 thiếu-scope (Phase 01), + 3 gaps.** Plan KHÔNG ship được Phase 07 như viết.

---

## CRITICAL

### C-RT1 — Phase 07 (M1): đường LIVE KHÔNG có nguồn `alpha` per-intent để truyền. Tiền đề sai.
Phase 07 (§Architecture, §Related Code Files) khẳng định: *"`_do_retrieval` (live) must pass the intent's alpha; `base_pipeline` must pass `config.get('alpha')`"*.

Verify:
- `routes/ask_pipeline.py:142-143` → `_do_retrieval` lấy config qua `get_pipeline_config(req.question)`.
- `core/query.py:325-338` → `get_pipeline_config` trả về **CHỈ** `{top_k, max_tokens, use_reranker, complexity}`. **KHÔNG có key `alpha`.** Đây là routing simple/complex, KHÁC hoàn toàn semantic_router per-intent (legal .7/tech .8/def .85).
- `routes/ask_pipeline.py:161` → `state.hybrid_search(...)` gọi KHÔNG truyền alpha và cũng KHÔNG có nguồn intent-alpha trong scope hàm.

→ Trên live path, intent-alpha **không tồn tại để mà "truyền"**. Muốn fix M1 ở live path phải TRƯỚC tiên wire semantic_router intent → `_do_retrieval` (lấy alpha từ đâu, ánh xạ intent→alpha ở đâu). Plan bỏ qua hoàn toàn bước này, coi như alpha đã sẵn sàng ở call site. Effort 4-5h là under-scoped: đây là một tích hợp mới, không phải "thread 1 tham số".

Impact: nếu impl theo plan, dev thêm `alpha=` vào call site rồi truyền `None`/HYBRID_ALPHA mặc định → test `test_alpha_changes_fused_scores` vẫn xanh (test gọi `hybrid_search` trực tiếp với alpha=0.7 vs 0.85), nhưng **live path không đổi gì** — đúng pattern "passes CI, no-ops in prod" mà chính report cảnh báo.

---

## HIGH

### H-RT1 — Phase 07 (M1): trỏ SAI hàm. `calculate_hybrid_score` KHÔNG nằm trên live path; `hybrid_search` ĐÃ nhận `alpha`.
Phase 07 §Requirements + §Architecture: *"alpha flows → `calculate_hybrid_score` (`core/search.py:455`)"* và liệt kê modify `core/search.py (hybrid_search signature + calculate_hybrid_score:455) — accept/apply alpha`.

Verify:
- `core/search.py` **KHÔNG có** `hybrid_search` (grep: chỉ `pipeline_executor.py:120`, `rag_context.py:218`, `state.py:260`). Hàm `hybrid_search` thật ở `core/pipeline_executor.py:120` và **đã có sẵn `alpha=None` → `HYBRID_ALPHA`** (`:122,:131-132`). Không cần "thêm signature".
- `core/pipeline_executor.py:16-19` chỉ import từ `core.search`: `format_context_with_token_limit`, `reorder_context` (và `normalize_scores` tại :226). **KHÔNG import `calculate_hybrid_score`.**
- `calculate_hybrid_score` (`core/search.py:452`) chỉ xuất hiện ở def + `tests/test_search.py` (grep). Fusion thật tính inline tại `pipeline_executor.py:231` (`alpha * fa + (1-alpha) * bm25_boost * bm`).

→ "Thread alpha vào `calculate_hybrid_score:455`" tác động số 0 lên prod (hàm dead trên retrieval path). Đúng target là: truyền alpha tại CALL SITE (`pipeline_executor.py:120` đã sẵn param; `ask_pipeline.py:161`, `base_pipeline.py:57` là nơi cần truyền). Plan §Related Code Files sai cả tên file (`search.py` thay vì `pipeline_executor.py`) lẫn hàm.

### H-RT2 — Phase 01: scope thiếu. `static/index.html` gọi 3 GET admin-gated KHÁC, không token. Plan chỉ un-gate 2.
Phase 01 §Overview/§Scope guard: *"ONLY these two list-reads become public ... `static/index.html` calls `/kbs`,`/models` with no Authorization header"*.

Verify (index.html, no auth header, cùng UI):
- `static/index.html:4506` → `GET /kbs/{kbName}` (showKBInfo) → route `knowledge_base.py:141` — **vẫn router-level gated**.
- `static/index.html:4646` → `GET /kbs/{id}/documents` (loadKbDocuments) → route `knowledge_base.py:411` — gated.
- `static/index.html:4848` → `GET /kbs/{id}/documents/analyze` (loadKbAnalysis) → route `knowledge_base.py:528` — gated.

→ Chat core (`getKbs`/`/models`/`/ask`) sống lại sau Phase 01, nhưng **các panel KB-management trong CÙNG index.html sẽ 401/503 lặng lẽ** (frontend zero-token). Plan không hề thừa nhận điều này. Cần QUYẾT trong phase: (a) các panel này là admin-only → chấp nhận hỏng khi không token (ghi rõ vào Success Criteria), hay (b) un-gate cả 3 read → mở rộng scope + contract test. Hiện contract test chỉ assert 2 endpoint → "UI restored" là tuyên bố sai một phần.

---

## MEDIUM

### M-RT1 — `static/analytics.html` cũng hỏng (10/11 fetch gated), KHÔNG phase nào xử lý — C1 song song bị bỏ sót.
`static/analytics.html` gọi 11 endpoint; chỉ `/api/analytics/overview` (`analytics.py:98`) public, 10 còn lại gated (`analytics.py:133,166,194,232,308` + routing/* tại `:768-805` qua router default). analytics.html không có token handling. Nếu trang này thuộc UI "công khai", nó hỏng y hệt C1 nhưng **không nằm trong Phase 01 lẫn bất kỳ phase nào**. Plan cần tuyên bố rõ analytics.html là admin-only (cần token → ngoài scope) hay phải sửa. Hiện đang là giả định ngầm chưa verify.

### M-RT2 — Phase 05 (M12): `core/_atomic_io.py` KHÔNG phải dead code — có 2 test importer; "delete the duplicate" sẽ vỡ test + signature lệch.
Plan §Architecture/§Todo: *"adopt `core/_atomic_io.py` (currently dead code — 0 importers) and delete the duplicate"*. Report nói "0 importer ngoài test".

Verify:
- `tests/test_atomic_io_write_text_atomic_basic.py:3` và `tests/test_atomic_io_replaces_target_no_partial_on_crash.py:4` đều `from core._atomic_io import _write_text_atomic`. Xóa file → 2 test này vỡ. Plan không liệt kê cập nhật/xóa chúng.
- Signature LỆCH: `core/atomic_write.py:4` `_write_text_atomic(path, content)` vs `core/_atomic_io.py:4` `_write_text_atomic(path, text, *, encoding="utf-8")`. "Confirm API parity first" có hedge, nhưng todo "delete the duplicate" mâu thuẫn với thực tế còn importer. Khuyến nghị: giữ phương án `mkstemp` tối thiểu cho `atomic_write.py`, KHÔNG xóa `_atomic_io.py` trong phase này.

### M-RT3 — Phase 06 (H4): background sweeper giả định có startup/lifespan hook + hủy được khi shutdown — chưa verify.
Phase 06 §Architecture/§Related: *"start the background sweep on app startup (mirror existing startup hooks)"*, *"Background thread/task must be cancellable on shutdown"*. Plan KHÔNG cite dòng lifespan/startup cụ thể trong `core/app_factory.py` (chỉ "startup/lifespan section"). Nếu app_factory không có lifespan async hook sẵn, thêm daemon thread + hủy-khi-shutdown là scope phụ chưa tính trong 3-4h. `cleanup_expired` (`core/session_kb_state.py:148`) xác nhận chỉ test gọi (grep) → finding H4 đúng; nhưng cơ chế attach sweeper là giả định chưa kiểm. Cần verify app_factory có hook trước khi cam kết effort.

---

## Đã verify ĐÚNG (không phải finding — chốt để khỏi đào lại)
- Phase 02 H2: `routes/ask_streaming_handler.py:350-356` — `except Exception as e` (:350) → `str(e)` (:354) → `yield` (:356). Khớp.
- Phase 02 M2: `routes/ask.py:177,310,346` đều có ACAO `*`. Khớp (lưu ý :346 còn `Access-Control-Allow-Headers: Cache-Control` — sửa nên xử lý nhất quán cả header này).
- Phase 10 H1: `assess_hallucination_score` chỉ ở facade `response_validator.py`, def `hallucination_check.py:72`, và tests — **KHÔNG** xuất hiện trong `response_validator_core.py`. Tiền đề "unwired" ĐÚNG.
- Phase 07 M13: `core/kb_router.py:222` nhánh `len(scored)==1` trả `RoutingMode.SILENT` với `confidence=top.similarity`, KHÔNG check `abs_floor`. Khớp.

---

## Unresolved Questions (cho planner/user)
1. **Phase 07 (C-RT1):** Live path lấy intent-alpha từ đâu? Có ý định wire semantic_router intent → `_do_retrieval` không, hay M1 chỉ áp dụng cho đường `pipelines/` phụ? Quyết định này đổi scope Phase 07 từ "thread param" → "tích hợp routing".
2. **Phase 01 (H-RT2):** Panel KB-management trong index.html là admin-only (chấp nhận hỏng khi không token) hay phải un-gate `/kbs/{id}`, `/kbs/{id}/documents`, `/kbs/{id}/documents/analyze`?
3. **analytics.html (M-RT1):** trang này admin-only hay public? Nếu public → cần phase riêng (Phase 01 không cover).
4. **Phase 05 (M-RT2):** giữ `_atomic_io.py` (còn 2 test importer) hay xóa + cập nhật test? Mặc định khuyến nghị: KHÔNG xóa, chỉ vá `mkstemp`.
