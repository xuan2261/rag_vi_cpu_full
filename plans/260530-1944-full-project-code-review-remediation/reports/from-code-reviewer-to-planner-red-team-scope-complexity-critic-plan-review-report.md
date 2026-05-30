# Red-Team Review — SCOPE & COMPLEXITY CRITIC (Contract Verifier)

**Plan:** `plans/260530-1944-full-project-code-review-remediation/`
**Lens:** YAGNI/KISS — over-engineering, premature abstraction, config-knob creep, missing MVP cuts.
**Reviewer role:** hostile. Mục tiêu: tìm chỗ làm QUÁ TAY so với contract của finding.
**Verified against:** single-worker enforced (`index_and_run.py:17-25`), GIL, FastAPI threadpool.

Mọi finding đều dẫn chứng `file:line` hoặc `phase §`. Không khen. Phase 01 (user-confirmed) KHÔNG bị cắt.

---

## F1 — [HIGH / SCOPE CUT] Phase 06: background sweeper thread là over-engineering. CẮT, giữ lazy eviction.

**Evidence:**
- `SessionKBStore` đã có `self._lock` và `state.last_updated` (verified `session_kb_state.py:152-153` — `cleanup_expired` dùng `last_updated <= cutoff`).
- Phase 06 §Architecture đề xuất BA thứ: (1) background asyncio/daemon sweeper, (2) `app_factory` startup wiring, (3) MAX_SESSIONS LRU cap on insert. Item (3) ĐÃ phải chạm insert path.
- Leak thực tế: mỗi session giữ 1 centroid float32 (~768 floats ≈ 3KB). LAN học viện = vài chục user đồng thời → vài trăm KB, không phải vấn đề bộ nhớ.
- Plan TỰ thừa nhận rủi ro của thread: "Background thread/task must be cancellable on shutdown to avoid hanging tests" (phase-06 §Risk, dòng 55).

**Verdict:** Background thread thêm startup hook + shutdown-cancellation + thread lifecycle trong test — toàn machinery cho một leak 3KB/session trên LAN tool. KISS: sweep-on-insert (piggyback ngay trên path mà LRU cap đã phải sửa). CẮT sweeper thread + `app_factory` wiring. Giữ: MAX_SESSIONS cap + opportunistic expiry-on-insert + `sweep_once()` cho test. Xoá luôn rủi ro test-hang mà plan tự nêu.

---

## F2 — [MEDIUM / SCOPE] Phase 05 M4 (`RAGConfig.reload()` build-then-swap): phần lớn THEORETICAL dưới GIL. Hạ cấp.

**Evidence:**
- `reload()` chỉ chạy khi admin gọi `/config` (rare; verified caller `routes/prompts.py:72`, config endpoints, `tests/test_config_values.py:204`). Không phải hot path.
- Dưới GIL, mỗi phép gán 1 attr là atomic. Torn read CHỈ xảy ra khi reader đọc ≥2 attr phải nhất quán với nhau (vd CHUNK_SIZE + CHUNK_OVERLAP) trong lúc reload đang interleave.
- Plan KHÔNG nêu được một cross-attr invariant cụ thể nào bị vỡ. Đa số config read là single-attr.

**Verdict:** Build-then-swap toàn bộ singleton ~60 attr là nhiều machinery hơn rủi ro torn-read biện minh được. Khuyến nghị: chỉ swap nếu chỉ ra được invariant cross-attr thật; nếu không → docstring note "reload admin-rare, single-attr reads atomic dưới GIL" và bỏ refactor. Đây là lock yếu nhất trong 4 lock của Phase 05.

---

## F3 — [MEDIUM / SCOPE] Phase 05 M12: làm fix `mkstemp` 1 dòng. BỎ bundle "adopt `_atomic_io.py` + xoá duplicate + reroute callers".

**Evidence:**
- 3 caller import `_write_text_atomic` từ `core.atomic_write`: `core/app_config.py:134`, `core/analytics_store.py:28`, `core/model_performance_tracker.py:16` (verified grep).
- Phase 05 §Architecture (dòng 30) LEAD bằng phương án "adopt `_atomic_io.py` (dead code, 0 importer) → reroute callers → xoá duplicate". Đó là DRY refactor chạm hành vi 3 caller, nhét vào phase concurrency.
- Bug thực (`atomic_write.py:5` fixed `.tmp` suffix) được fix trọn bằng `tempfile.mkstemp` trong target dir — KHÔNG cần đụng caller nào.

**Verdict:** Plan có hedge ("nếu API khác thì làm mkstemp tối thiểu") nhưng đặt phương án adopt lên trước. Đảo ưu tiên: mkstemp là MVP. Việc adopt `_atomic_io` + xoá dead code là cleanup riêng (DRY), tách khỏi phase này để tránh behavior-touch trên 3 caller (đặc biệt `model_performance_tracker` ghi thường xuyên).

---

## F4 — [MEDIUM / SCOPE CUT] Phase 09 item #1 (configurable concurrency-cap semaphore trên sync `/ask`): YAGNI.

**Evidence:**
- Finding gốc là LOW (`phase-09` §Overview item 1, P3).
- Single-worker FastAPI threadpool ĐÃ bound concurrency (~40 threads mặc định). "Flood piles up on worker" bị giới hạn sẵn.
- Threat "request flood" không thực tế trên LAN học viện với user đã biết danh tính.
- Plan §Requirements thêm "configurable global concurrency cap" + "make the cap a config value with a generous default" → config knob KHÔNG AI yêu cầu cho một finding LOW.

**Verdict:** CẮT, hoặc nếu giữ thì hardcode hằng số (KHÔNG thêm config setting). Threadpool đã là cái cap. Thêm semaphore + 429 + config key là gold-plating. Các item #2-#5 của Phase 09 (file_path reflection, gate session stats, sanitize chitchat, lift import) là hygiene hợp lệ, giữ.

---

## F5 — [MEDIUM / SCOPE] Phase 03: ưu tiên fix regex-only. BỎ việc thêm dependency `bleach`.

**Evidence:**
- Plan tự verify "bleach NOT in any requirements*.txt" → production chạy regex fallback (phase-03 §Overview).
- Hardening `_EVENT_HANDLER_RE` (`output_safety.py:37-40`) giải quyết H5 mà không cần install mới.
- §Requirements đề xuất "harden regex AND pin bleach as defense-in-depth".

**Verdict:** Trên offline CPU tool, thêm `bleach` là tăng install surface cho 0 coverage bổ sung một khi regex đã vá (cả hai path đều test). Bỏ pin bleach; chỉ harden regex + test cả hai path qua monkeypatch `_BLEACH_AVAILABLE` (plan đã có). Defense-in-depth thật ở đây là DOMPurify phía client, không phải dependency thứ hai cùng lớp server.

---

## F6 — [LOW / FACT-CORRECTION → de-scope a confirm round] Phase 12: nhánh (B) "articles không bị sub-split" là SAI. Sub-chunking ĐÃ xảy ra.

**Evidence (verified):** `core/chunking.py:131-134`:
```python
# Split oversized articles into sub-chunks
sub_texts = _split_article_if_needed(article_text, max_chars)
for sub_idx, sub_text in enumerate(sub_texts):
```
Long Điều CÓ bị chia. `order` gán per-article tại `:111` (`for order, article_text in enumerate(articles)`), trong khi `sub_idx` là biến vòng lặp con — khớp đúng memo recurring-bug #2 (dedup key `(source, order)` collide cho sub-chunk).

**Verdict:** Confirmation gate của Phase 12 hỏi "splitting có thật không / nhánh (B) won't-fix" → nhánh (B) gần như DEAD. Thu hẹp câu hỏi xác nhận xuống: "silent drop có chấp nhận được không + chi phí re-index", KHÔNG phải "splitting có xảy ra không". Tiết kiệm một vòng confirm. M7 là fix THẬT, không phải scope creep.

---

## F7 — [LOW / OBSERVATION] Phase 05 M3: cân nhắc bỏ hẳn `_analytics_store` thay vì lock, do đã dual-write SQLite.

**Evidence:**
- `record_query` dual-write sang `AnalyticsBuffer` (SQLite) tại `analytics.py:73-90`.
- `_analytics_store` (in-memory list) vẫn được đọc tại 6 handler (`analytics.py:101,139,169,197,235,311`) qua `get_analytics_store()` trả về list KHÔNG copy (`:95`). `record_query` append (`:67`) + rebind slice (`:71`) → "list changed size during iteration" thật trên threadpool.

**Verdict:** KHÔNG ép cắt (6 handler đang đọc list). Nhưng flag: nếu SQLite là source of truth, list in-memory + lock của nó là removable (handler đọc từ buffer). Nếu giữ → `deque(maxlen=N)` (phương án KISS trong plan) là fix tối thiểu đúng. Đừng vừa lock vừa giữ redundancy nếu buffer đã thay thế được.

---

## Các phase KHÔNG bị cắt (đã cân nhắc, hợp lệ)

- **Phase 05 H3 (`load_reranker` lock):** GENUINE. Verified gọi per-request `pipeline_executor.py:367` + runtime swap `models.py:234`; warm-cache short-circuit (`model_initializer.py:329`) đọc không lock. Double-checked lock mirror `load_llm`/`load_emb` (`:274`) — đúng pattern, không over-build. KHÔNG phải startup-only.
- **Phase 08 (backgrounding M11):** JUSTIFIED dù P3. Blast radius thật: build-index/fix-all (phút) đóng băng single worker → toàn LAN không serve được `/ask`, không chỉ admin UX. Verified pattern tái dùng tồn tại: `routes/state.py:97` ThreadPoolExecutor + status endpoint `knowledge_base.py:684`. Plan đúng khi "reuse, don't invent" + in-memory registry (không persistence). Giữ. Lưu ý nhỏ: breaking API (sync→job-id) phải flag PR (plan đã nêu).
- **Phase 10/11/12 (gated):** Đều trace tới finding trong consolidated report (H1/M5/M7). KHÔNG phải scope creep beyond mandate. Gating-on-confirm đúng vì đổi observable behavior.
- **Phase 01:** user-confirmed split — không bình luận cắt. Mitigation enumerate mọi mutation route (phase-01 §Risk) đã đủ chặt.

---

## Đánh giá độ granular 12 phase

Không quá vụn. `str(e)` leaks (H2 SSE + M10 api_v1 + M9 paths) ĐÃ được gộp trong Phase 02 — đúng "one pattern, one phase". 12 phase map ~1:1 với cụm finding + khác priority/confirm-gate. KHÔNG khuyến nghị merge thêm.

---

## Tổng kết khuyến nghị (ưu tiên)

| # | Hành động | Loại | Severity |
|---|-----------|------|----------|
| F1 | CẮT background sweeper thread (Phase 06); giữ cap + sweep-on-insert | CUT | High |
| F4 | CẮT/hardcode concurrency-cap semaphore (Phase 09 #1) | CUT | Medium |
| F3 | Đảo về `mkstemp` 1-dòng; tách `_atomic_io` adoption (Phase 05 M12) | DESCOPE | Medium |
| F5 | Regex-only, bỏ dependency `bleach` (Phase 03) | DESCOPE | Medium |
| F2 | Hạ cấp M4 build-then-swap → docstring/minimal (Phase 05) | DOWNGRADE | Medium |
| F6 | Sửa giả định nhánh (B) Phase 12 (sub-split CÓ xảy ra) | FACT-FIX | Low |
| F7 | Cân nhắc bỏ `_analytics_store`, hoặc `deque(maxlen)` (Phase 05 M3) | OBSERVE | Low |

**Trả lời câu hỏi gốc — "lock cả 4 trong Phase 05 có over-kill không?":** H3 + M12 + M3 GENUINE (threadpool race thật). M4 là lock yếu nhất — gần như theoretical dưới GIL với single-attr reads. Không lock nào guard code purely-single-threaded/startup-only.

## Unresolved questions
1. M3: `_analytics_store` còn cần thiết sau khi đã dual-write SQLite `AnalyticsBuffer` chưa? (quyết định cut-vs-deque).
2. M4: có cross-attr config invariant cụ thể nào cần đọc nhất quán không? Nếu không → bỏ build-then-swap.
3. F6: sau khi xác nhận sub-split là thật, re-index có bắt buộc không (chunk meta thêm `chunk_index`)? Cần backward-default `chunk_index=0` cho index cũ.
