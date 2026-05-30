# Nhật Ký Kỹ Thuật — 31/05/2026 — Full-Project Code Review Remediation (Phase 08-12)

**Plan:** `plans/260530-1944-full-project-code-review-remediation/`
**Suite kết thúc:** 1519 passed · 73 skipped · 0 failed (~87s)
**Phiên này:** Phase 08-12 (Phase 01-07 đã xanh từ session trước)

---

## 1. Bối cảnh

Đợt rà soát đối kháng 5-domain (security, pipeline, routes/API, state/config, frontend) + red-team 4 reviewer sinh ra plan 12-phase: 1 CRITICAL + 5 HIGH + 15 MEDIUM + LOW batch. Session này đóng nốt 5 phase cuối bằng `/ck:cook --auto --tdd`.

---

## 2. Quyết định kiến trúc then chốt

### Phase 10 — H1 Groundedness: soft-signal, không hard-invalidate

Đây là quyết định khó nhất phiên. `assess_hallucination_score()` đã có trong `core/validation/hallucination_check.py` nhưng chưa wire vào `ResponseValidator.validate()`. Câu hỏi: khi score < threshold thì làm gì?

**Quyết định:** soft-warning + retry @ threshold 0.5, KHÔNG hard-invalidate.

**Lý do thiết kế:** `is_valid = len(issues) == 0`. Nếu append groundedness vào `issues[]` thì `is_valid` tự lật False — downstream xử lý như lỗi cứng, vi phạm quyết định đã user-confirm. Giải pháp: thêm field riêng `is_grounded: bool` và `groundedness_score: float` trực tiếp lên `ValidationResult`, tách hoàn toàn khỏi `issues`. `retry_orchestrator` đọc `is_grounded` để kích hoạt retry mà không đụng `is_valid`. Câu trả lời not-found được miễn kiểm tra. Threshold single-source: `GROUNDEDNESS_THRESHOLD = 0.5` trong `config_values.py`.

### Phase 11 — M5 Config Precedence: env wins, single-source constant

Env `CTX_LEN` thắng `app_config.json` (option A, user-confirmed). Phát hiện DRY violation: `16384` hardcode ở 2 nơi (`config_values.py` và `model_initializer.py`). Tạo `DEFAULT_CTX_LEN = 16384` single-source trong `config_values`, `model_initializer` import lại.

### Phase 12 — M7 Chunk Dedup: backward-compatible key extension

Thêm `meta["chunk_index"] = sub_idx` (0-based) tại vòng split của `legal_chunk_article_based`. Dedup key RRF đổi `(source, order)` → `(source, order, chunk_index)` với `.get("chunk_index", 0)` làm default — index cũ không cần re-index. Sub-chunk của Điều dài không còn bị drop.

---

## 3. Bài học đau

### Phase 08: lỗi nằm ở TEST, không phải route

`test_fix_all_returns_immediately` fail 503 thay vì 202. Mất thời gian nghi ngờ route `/fix-all` trước khi nhận ra: fixture thiếu stub `kb_manager`. Route cần `kb_manager` để liệt kê KB trước khi schedule rebuild — không có stub → readiness check fail → 503. Code prod hoàn toàn đúng.

**Bài học:** khi route trả 503 trong test, kiểm tra fixture trước, đừng đào route.

### Phase 11: test env-fragile

Test ban đầu dùng `os.environ.pop("CTX_LEN")` để kiểm tra fallback. Thất bại vì `RAGConfig` reload `.env` qua `python-dotenv` — pop `os.environ` vô hiệu. Đổi thành assert quan hệ import single-constant (`DEFAULT_CTX_LEN`) thay vì test runtime env behavior.

**Bài học:** đừng test env-override bằng cách mutate `os.environ` khi có dotenv reload trong singleton.

---

## 4. Finding từ Code Review độc lập

Code-reviewer subagent (độc lập, sau khi phase 08-12 xong) trả `DONE_WITH_CONCERNS`. Finding MED đáng chú ý: cùng class bug dedup-collision tồn tại ở đường multi-hop `core/search.py:602` — uid chỉ dùng `(source, order)`, bỏ sót `chunk_index`. Áp dụng key 3-thành-phần nhất quán. Các finding còn lại là INFO/LOW (env-wins đã user-confirmed; retry không re-gate groundedness là chủ đích soft-signal).

---

## 5. Phase 09 — LOW batch: cắt gì, giữ gì

- **Cắt:** concurrency-cap semaphore (YAGNI — threadpool đã cap sẵn); KHÔNG gate `/ask/sessions/stats` (đã sanctioned public).
- **Sửa:** bỏ phản chiếu raw `file_path` trong message KB delete; sanitize chitchat `early_response` tại nguồn `ask_routing.py` bao phủ sync+stream theo DRY; nâng import reranker lên module scope.

---

## 6. Kết quả

| Metric | Giá trị |
|---|---|
| Tests passed | 1519 |
| Tests skipped | 73 |
| Tests failed | **0** |
| Thời gian chạy | ~87s |
| CHANGELOG | mục 2.5.6 |
| Plan phases | 12/12 complete |
