# RAG Pipeline Audit & Upgrade Proposal

**Ngày:** 2026-06-11 | **Phạm vi:** Report-only (chưa code) | **Ràng buộc:** giữ hành vi hiện tại, test-guarded
**Mục tiêu (user):** (1) tăng độ chính xác, (2) giảm độ trễ CPU, (3) dọn nợ/dead-code, (4) thêm năng lực mới

---

## 1. Executive Summary

Hệ có **2 lớp pipeline song song không khớp nhau**:

- **Lớp production thật** (đang chạy): `/ask` & `/ask/stream` → `_do_retrieval` (`routes/ask_pipeline.py`) → `get_pipeline_config` (chỉ phân loại **simple/complex**) → hybrid search → rerank → retrieval-retry + selective query-expansion → adaptive selection → dedup → `format_context` → LLM → validate → sanitize. Đây là engine tinh vi, nhiều tầng phòng vệ.
- **Lớp "tiên tiến" CHẾT**: `core/semantic_router.py` + `pipelines/*.py` (5 pipeline theo intent, mỗi cái có `alpha`/`top_k`/template riêng). **Chỉ xuất hiện trong tests + docs**, KHÔNG được production gọi. `config/intents.yaml` per-intent alpha cũng không được dùng trong answer path.

**Hệ quả chính:**
1. **Docs sai sự thật**: CLAUDE.md/MODULES.md mô tả "Query → semantic_router.route() → pipeline selection" — không đúng với code chạy.
2. **Per-intent tuning bị bỏ phí**: phân biệt legal/technical/comparison/definition (alpha 0.7–0.85, top_k 4–10) đã build + test nhưng không tác động câu trả lời. Production chỉ có nhị phân simple/complex.
3. **Intent classifier vẫn chạy** trong `/ask` nhưng **chỉ gắn metadata hiển thị** (`response["intent"]`), không route.
4. CRAG (`crag_evaluation.py`) chỉ phục vụ **KB routing**, không grade retrieval trong answer path. `legal_graph` ở `experiments/`, tắt mặc định. LangChain adapter không dùng production.

**Khuyến nghị xương sống:** KHÔNG wire `base_pipeline`/`semantic_router` vào production (sẽ regress nặng — xem §5). Thay vào đó **trích per-intent search profile vào trong `_do_retrieval`** (tận dụng intent classifier đã chạy sẵn), rồi **xóa lớp pipeline chết** + sửa docs. Đây là cách lấy lợi ích accuracy mà không gánh rủi ro.

---

## 2. Kiến trúc: Tài liệu vs Thực tế

| Khía cạnh | Docs/CLAUDE.md nói | Code production thực tế |
|---|---|---|
| Routing | `semantic_router.route()` chọn 1/5 pipeline | `get_pipeline_config()` chỉ simple/complex |
| Per-intent alpha | legal=0.7, tech=0.8, def=0.85... | Chỉ simple=0.7 / complex=0.85 |
| Pipeline modules | `pipelines/*.py` thực thi | Dead — chỉ tests/docs import |
| Intent classifier | điều khiển pipeline | chỉ metadata hiển thị |
| CRAG | "retrieval evaluation" | chỉ KB-routing confidence |

→ **Finding F1 (cao):** documentation drift nghiêm trọng. Bất kỳ maintainer mới nào đọc docs sẽ hiểu sai toàn bộ luồng.

---

## 3. Review luồng production thật (theo từng tầng)

Luồng (`api_ask`):

1. **Rate-limit + auto-KB routing** (`maybe_resolve_auto_kb`) → chitchat/disambiguate short-circuit.
2. **Cache lookup** (semantic+exact, keyed theo kb_version).
3. **Canonical QA** (`try_canonical_answer`) → trả lời tức thì nếu khớp.
4. **Retrieval** (`_do_retrieval`):
   - `get_pipeline_config` → top_k + alpha theo simple/complex.
   - hybrid_search (FAISS+BM25, fetch = top_k×3 capped `RERANKER_MAX_CANDIDATES`) → rerank (BGE) → reorder.
   - Nếu điểm yếu (`retry_reason` ≠ high_confidence) → **retry profile** (comparison/legal_exact/semantic_broad) — chạy lại embed+rerank.
   - Nếu khó & bật `SELECTIVE_QUERY_EXPANSION` → sinh ≤2 query variants → RRF fusion → rerank lại.
   - So sánh original vs retry **trên cùng score-field** (đã fix lỗi so lệch thang rerank 0–1 vs rrf ~0.016).
   - `filter_context_by_query_intent` → dedup theo article/topic → cắt top_k → **adaptive_passage_selection** (score-gap).
   - `format_context_with_token_limit`: nén passage, query-aware subsection selection, strip phẩm-chất, budget theo model.
5. **Build prompt** (template theo intent + history nếu có session).
6. **LLM generate** (params per-model).
7. **clean_response_text** → **validate_response_with_feedback** (echo / false-not-found / missing-citations / hallucinated-article / ungrounded / high-hallucination → retry 1 lần với prompt đơn giản → fallback trích key lines từ context).
8. **sanitize_answer** (XSS boundary) → cache → trả về.

**Đánh giá:** engine production khá mạnh và phòng thủ tốt (low-confidence gating, citation/hallucination validation, sanitize). Điểm yếu nằm ở: routing thô (simple/complex), heuristics tiếng Việt cứng nhắc, và chi phí CPU của các tầng retry.

---

## 4. Findings theo 4 mục tiêu

### 4A. Độ chính xác (accuracy)

- **F2 (cao):** Routing nhị phân simple/complex bỏ phí tín hiệu intent. Câu hỏi định nghĩa, so sánh, pháp lý cần alpha/top_k khác nhau — hiện gộp chung. Intent classifier đã chạy sẵn nhưng không dùng để chỉnh retrieval.
- **F3 (trung bình):** `core/search.py` chứa nhiều heuristic tiếng Việt **hard-coded theo corpus HVHQ** (`_select_relevant_subsection`, `_should_skip_for_query`, `_strip_pham_chat_section`). Chính xác cho corpus hiện tại nhưng cực brittle: thêm tài liệu/đổi domain là vỡ; khó test toàn diện; chuỗi match dấu tiếng Việt dễ sai lệch.
- **F4 (trung bình):** Groundedness dùng token-overlap (đã biết unreliable cho câu ngắn → đã có guard `MIN_GROUNDEDNESS_TOKENS`). Vẫn là tín hiệu thô; không có semantic groundedness.
- **F5 (thấp):** `expand_query` (EDU/ROLE expansions) cũng hard-coded từ điển — trùng vai trò với selective expansion, khó bảo trì.

### 4B. Độ trễ CPU (latency)

- **F6 (cao):** **Retry machinery là bội số chi phí.** Với câu hỏi khó, một request có thể chạy: embed+rerank (standard) → embed+rerank (retry) → 2×embed + RRF + rerank (expansion) → LLM gen → **LLM gen lần 2** (validation retry). Reranker (BGE cross-encoder) và LLM generate là 2 chỗ đắt nhất trên CPU. Chuỗi này có thể nhân 2–4× thời gian cho nhánh xấu.
- **F7 (trung bình):** rerank chạy trên `fetch_top_k = top_k×3` candidates mỗi lần. Chưa rõ có early-exit khi standard đã high_confidence trước khi tốn thêm. (Có: retry chỉ chạy khi reason≠high_confidence — tốt. Nhưng expansion lồng trong retry vẫn nhân thêm.)
- **F8 (thấp):** Validation retry gọi LLM lần 2 cho mọi case echo/ungrounded — đáng cân nhắc giới hạn hoặc thay bằng fallback-extract trực tiếp khi context đã mạnh.

### 4C. Nợ kỹ thuật / dead-code

- **F9 (cao):** Lớp `semantic_router` + `pipelines/*.py` (6 file) + per-intent `intents.yaml` alpha = dead trong production. `base_pipeline` còn là retrieval path **thiếu toàn bộ** retry/expansion/adaptive/dedup/validation/sanitize/canonical/cache.
- **F10 (trung bình):** LangChain adapter (`HVHQRetriever`) không dùng production (optional dep). Giữ làm tích hợp ngoài thì OK, nhưng docs đưa lên như feature chính gây hiểu lầm.
- **F11 (thấp):** `legal_graph` experimental disabled — đã cô lập đúng cách, chỉ cần docs nói rõ là experimental.

### 4D. Năng lực mới (đề xuất, chưa cần)

- CRAG-style grading **trong answer path** (không chỉ KB routing): grade từng passage correct/incorrect/ambiguous → quyết định trả lời / từ chối / mở rộng. Tái dùng `crag_evaluation.py` đã có.
- Semantic groundedness bằng embedding (đã có emb model) thay token-overlap.
- Query rewriting có điều kiện bằng LLM cho câu mơ hồ (thay từ điển cứng).

---

## 5. Phân tích đánh đổi: lớp pipeline chết (theo yêu cầu)

### Phương án A — Wire `semantic_router` vào production
- **Lợi:** per-intent alpha/top_k/template granular hơn; code+test đã tồn tại.
- **Hại (nặng):** `base_pipeline.execute_rag_pipeline` là path RIÊNG, **thiếu**: retrieval-retry, selective expansion, adaptive selection, article/topic dedup, low-confidence gating, response validation, `sanitize_answer`, canonical answers, cache integration. Wire thẳng = **regress chất lượng + bảo mật nghiêm trọng**. Để không regress phải port lại toàn bộ tầng đó vào pipelines → công lớn, rủi ro cao, vi phạm ràng buộc "giữ hành vi".
- **Verdict:** ❌ Không nên.

### Phương án B — Xóa sạch, gộp vào luồng hiện tại
- **Lợi:** bỏ ~6 file dead + config thừa; docs khớp thực tế; ít rủi ro; KISS.
- **Hại:** mất routing per-intent (nhưng vốn đang không chạy → không mất gì thực tế); classifier vẫn giữ cho metadata.
- **Verdict:** ✅ An toàn, nhưng bỏ lỡ lợi ích accuracy của intent-aware tuning.

### Phương án C (KHUYẾN NGHỊ) — Trích intent-profile vào `_do_retrieval`, rồi xóa lớp chết
- **Cách:** mở rộng `get_pipeline_config` (hoặc map nhỏ intent→profile) để **đọc intent từ classifier đã chạy sẵn** và set `alpha`/`top_k`/`template` theo legal/technical/comparison/definition/general. Giữ nguyên toàn bộ tầng retry/validation/sanitize hiện có. Sau đó xóa `semantic_router`+`pipelines/` (hoặc giữ `semantic_router` chỉ như classifier facade) + dọn `intents.yaml`.
- **Lợi:** lấy được accuracy của per-intent tuning **bên trong** engine production mạnh; không regress; thay đổi nhỏ, dễ test-guard; dọn được dead-code.
- **Hại:** cần test golden-set để chứng minh không hồi quy khi đổi alpha/top_k theo intent (đây chính là test bảo vệ user yêu cầu).
- **Verdict:** ✅✅ Cân bằng tốt nhất giữa 4 mục tiêu.

---

## 6. Đề xuất nâng cấp xếp theo ROI

| # | Đề xuất | Mục tiêu | Tác động | Công | Rủi ro | Ưu tiên |
|---|---|---|---|---|---|---|
| P1 | **Sửa docs** (CLAUDE.md/MODULES) khớp luồng thật | dọn nợ | cao (hiểu đúng hệ) | thấp | rất thấp | **Ngay** |
| P2 | **Intent-aware retrieval config** trong `_do_retrieval` (Phương án C) | accuracy | cao | TB | TB (cần golden test) | **Cao** |
| P3 | **Xóa lớp pipeline chết** sau khi P2 ổn (giữ classifier) | dọn nợ | TB | thấp | thấp | Cao |
| P4 | **Giảm chi phí retry/expansion CPU**: bỏ validation-LLM-retry-lần-2 khi context mạnh (dùng fallback-extract); cân nhắc skip expansion nếu retry đã đủ | latency | cao cho nhánh xấu | TB | TB | Cao |
| P5 | **Golden-set regression harness** (tập câu hỏi + đáp án kỳ vọng + citation đúng) | accuracy+an toàn | nền tảng cho mọi thay đổi | TB | thấp | Cao (làm trước P2) |
| P6 | **CRAG grading trong answer path** (tái dùng module sẵn) | năng lực mới | TB–cao | cao | TB | TB |
| P7 | **Semantic groundedness** bằng embedding thay token-overlap | accuracy | TB | TB | TB | TB |
| P8 | Giảm phụ thuộc heuristic cứng `search.py` (data-driven/metadata-driven) | accuracy bền vững | cao dài hạn | cao | cao | Thấp (sau) |

**Thứ tự đề xuất triển khai:** P1 → P5 → P2 → P3 → P4 → (P6/P7) → P8.

---

## 7. Rủi ro & chiến lược test bảo vệ

- Mọi thay đổi retrieval (P2/P4) PHẢI có **golden-set** (P5) chạy trước/sau để chứng minh không hồi quy độ chính xác & citation. Đây là điều kiện tiên quyết do ràng buộc "giữ hành vi hiện tại".
- Xóa dead-code (P3): grep toàn repo xác nhận không import ngoài tests/docs; chuyển tests tương ứng sang skip/remove có chủ đích.
- P4 (cắt LLM-retry): đo lại tỉ lệ echo/ungrounded trên golden-set để không tăng câu sai.
- Giữ `sanitize_answer` + low-confidence gating BẤT BIẾN — đây là biên an toàn.

---

## 8. Quyết định (đã chốt với user 2026-06-11)

1. **Latency**: coi là "phòng xa" — **đo p50/p95 trước** (dùng `scripts/run_rag_accuracy_eval.py` ghi `retrieval_time`/`generation_time` nhánh tốt vs retry/expansion) rồi mới quyết ưu tiên P4. Ưu tiên P4 = động theo số liệu.
2. **Golden-set ĐÃ CÓ**: `tests/_golden/rag_accuracy/catalog.json` (22 case: 19 answerable + 3 unanswerable) + runner `scripts/run_rag_accuracy_eval.py` + `tests/test_rag_accuracy_golden_schema.py`. P5 đổi thành **mở rộng** (≥3–5 case/intent, mục tiêu ~40–60) + đặt ngưỡng pass/fail làm **CI regression gate**.
3. **`semantic_router`**: **XÓA** `semantic_router.py` + `pipelines/*.py` (6 file) + dọn per-intent alpha trong `intents.yaml`. **GIỮ** `intent_classifier` (đã dùng cho metadata + sẽ dùng cho P2). KHÔNG đụng `kb_router` (module khác).
4. **LangChain adapter**: GIỮ code (optional dep, cô lập tốt), chỉ **sửa docs** hạ khỏi "feature chính" → "tích hợp ngoài tùy chọn". Gộp vào P1.
5. **Corpus SẼ mở rộng** ngoài quy chế HVHQ → **P8 lên ưu tiên cao**: chuyển heuristic hard-code trong `core/search.py` (`_select_relevant_subsection`, `_should_skip_for_query`, `_strip_pham_chat_section`) sang metadata-driven/data-driven. Không đầu tư thêm heuristic cứng từ giờ.

### Thứ tự triển khai chốt lại
P1 (docs+adapter) → P5 (mở rộng golden-set + gate) → **đo latency baseline** → P2 (intent-aware retrieval) → P3 (xóa dead-code) → P4 (giảm chi phí retry, theo số liệu) → P8 (bỏ heuristic cứng — ưu tiên cao do corpus mở rộng) → P6/P7 (CRAG + semantic groundedness).
