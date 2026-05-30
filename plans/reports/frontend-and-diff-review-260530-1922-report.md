# Đánh giá Adversarial: Frontend + Diff chưa commit (HVHQ RAG)

Ngày: 2026-05-30 | Reviewer: code-reviewer | Phạm vi: static/index.html, static/analytics.html + 9 file diff backend

## Tóm tắt theo mức độ

| Mức | Số lượng | Tiêu đề ngắn |
|-----|----------|--------------|
| CRITICAL | 1 | Auth router-level chặn cả GET công khai `/kbs`, `/models`, `/config/ui` mà UI chat gọi không token |
| HIGH | 1 | Mutation KB trong index.html (POST/DELETE/upload) không gửi auth, không có ô nhập token → hỏng sau diff |
| MEDIUM | 4 | Sink innerHTML chèn dữ liệu server thô; `formatInlineContent` dead-code XSS; SSE mất token; thiếu try/catch |
| LOW | 3 | Collapse one-liner style; emoji→SVG thiếu aria-label; getKbs không bắt lỗi |

Đánh giá chung: Diff backend phần lớn an toàn (fix `output_safety.py` đúng), nhưng thay đổi auth từ per-route lên router-level gây regression nghiêm trọng cho UI công khai. Đường render markdown chính ĐÃ sanitize đúng (marked → DOMPurify → thao tác DOM-API), nhưng còn vài sink innerHTML phụ chèn dữ liệu thô.

---

## PART B — Diff findings

### [CRITICAL] Auth router-level chặn cả endpoint GET công khai mà UI chat phụ thuộc
File: `routes/knowledge_base.py:23`, `routes/models.py:20`, `routes/system_config.py:20`, `routes/system.py:19`, `routes/logging_metrics_routes.py:18`, `routes/embedding_migration_routes.py:18`

Diff chuyển `dependencies=_ADMIN` từ từng route POST/DELETE lên cấp router:
```python
router = APIRouter(tags=["Knowledge Base"], dependencies=_ADMIN)  # gate TẤT CẢ route
```
Hệ quả: mọi GET trên các router này giờ yêu cầu admin token, gồm:
- `GET /kbs`, `GET /kbs/{kb}`, `GET /kbs/{kb}/documents`, `GET /kbs/statistics`
- `GET /models`, `GET /config/models`, `GET /performance/models`
- `GET /config`, `GET /config/ui`, `GET /config/export`
- `GET /system/status`, `GET /logging/config`, `GET /migration/status`...

UI chat công khai (`static/index.html`) gọi các GET này KHÔNG kèm header Authorization:
- `getKbs()` → `fetch("/kbs")` tại **index.html:3305**
- `getModels()` → `fetch("/models")` tại **index.html:3319**
- `showKBInfo()` → `fetch("/kbs/${kbName}")` tại **index.html:4506**
- `loadKbDocuments()` → `fetch("/kbs/${currentKbName}/documents")` tại **index.html:4646**

Không hề tồn tại cơ chế admin token trong index.html (grep `Authorization|Bearer` → 0 kết quả).

Thất bại cụ thể:
- Nếu `HVHQ_ADMIN_TOKEN` set: các GET trả 401 → dropdown KB chỉ còn `["default"]` (fallback line 3309), dropdown model chỉ còn "Mặc định". Chọn KB/model từ UI hỏng.
- Nếu token chưa set: trả 503 ("Admin endpoints disabled") → cùng hậu quả.

Mâu thuẫn hợp đồng: docstring `core/auth.py:7-8` ghi rõ "Public read endpoints ... explicitly opt out by NOT including this dependency" — tức GET reads đáng lẽ công khai. Diff đã đảo ngược hợp đồng này.

Cần xác nhận chủ đích. Nếu mục tiêu là siết bảo mật read (`/system/status` lộ đường dẫn file, model path — siết là tốt), thì phải tách 2 router: 1 router GET công khai + 1 router mutation gắn `_ADMIN`. Nếu không, giữ `dependencies=_ADMIN` per-route như cũ cho mutation, để GET công khai.

Fix đề xuất:
```python
public_router = APIRouter(tags=["Knowledge Base"])          # GET reads
admin_router  = APIRouter(tags=["Knowledge Base"], dependencies=_ADMIN)  # POST/DELETE
# mount cả hai trong app_factory
```

### [HIGH] Mutation KB trong index.html không gửi auth → hỏng sau diff
File: `static/index.html:4359` (`fetch("/upload")`), `:4973` (`DELETE /kbs/${kbName}`), `:5032` (`POST "/kbs"`)

Các nút quản lý KB (tạo/xóa/upload tài liệu) trong UI chat gọi endpoint mutation admin-gated nhưng không kèm Bearer token, và UI không có ô nhập token. Trước diff các route này cũng đã `_ADMIN`, nên về lý thuyết đã hỏng từ trước — nhưng diff không khắc phục mà còn mở rộng phạm vi (reads cũng hỏng theo). Kết quả: toàn bộ panel quản lý KB trong index.html không hoạt động khi auth bật. Cần hoặc thêm cơ chế nhập/lưu token (lưu ý XSS với localStorage), hoặc tách UI quản trị ra trang riêng.

### [LOW] Collapse if/return một dòng — chỉ style, không lỗi
File: `routes/system_config.py:105,157,...` — `if app_config is None: return error_response(...)` gộp 1 dòng. Vi phạm PEP8 + khó đọc, nhưng hành vi y hệt. Không phải bug. Đề xuất giữ format 2 dòng để dễ debug.

### [POSITIVE] Fix `output_safety.py` đúng và là cải tiến thật
File: `core/output_safety.py:61-65`

Chuyển regex strip block-tag (script/iframe/style/svg) lên TRƯỚC khi gọi `bleach.clean(strip=True)`. Lý do đúng: `bleach` với `strip=True` xóa tag nhưng GIỮ text bên trong → `<script>alert(1)</script>` thành `alert(1)`. Strip block-tag kèm nội dung (`_BLOCK_TAG_RE` có `.*?</\1>`) trước sẽ loại bỏ cả nội dung script. Edge case script không đóng tag: `_SELF_CLOSING_BLOCK_RE` xóa tag mở, để lại `alert(1)` dạng text vô hại. Defense-in-depth phía server, đúng hướng.

### [INFO] app_config.json — chỉ đổi timestamp
File: `app_config.json:4` — chỉ `updated_at` đổi giá trị. model_settings (Arcee-VyLinh.Q4_K_M.gguf, vietnamese-bi-encoder) không đổi. Không có mâu thuẫn với code đọc config.

---

## PART A — Frontend findings

### [POSITIVE] Đường render câu trả lời markdown ĐÃ sanitize đúng
File: `static/index.html:2968-3046`

`marked.parse()` → `DOMPurify.sanitize()` với ALLOWED_TAGS/ALLOWED_ATTR hạn chế (line 2972). Xử lý hậu-sanitize (`decorateCitationRefsInHtml` 2483, `decorateTermsInHtml` 2686, `removeOrphanCitationParagraphsInHtml` 2612) dùng `<template>` + TreeWalker + `textContent`/`setAttribute` — thao tác DOM-API, KHÔNG nối chuỗi dữ liệu thô. `onclick="highlightCitation(${citationNum})"` an toàn vì citationNum là `Number(rawNum)` từ regex `\d+`. Các regex bọc span (`Điều \d+`, terms) chạy trên HTML đã sanitize, `$1` là text đã trung hòa. `renderCitationCards` (2419) dùng `escapeHtml()` cho citationText. Đường chính sạch.

### [MEDIUM] Sink innerHTML chèn dữ liệu server thô (DOM XSS tiềm ẩn)
1. `showNotification(message)` — **index.html:3234** đặt `<span ...>${message}</span>` qua innerHTML. Caller chèn `data.error` từ server thô: **:4731**, **:4787**, **:4658** (`Lỗi: ${data.error}`). Nếu server echo HTML do attacker kiểm soát (vd tên file/kb_name độc trong message lỗi) → XSS. Fix: dùng `textContent` cho message.
2. `displayKBInfo` — **index.html:4536-4552** chèn thô `${kbInfo.name}`, `${metadata.display_name}`, `${metadata.description}`, `${metadata.embedding_model_name}` vào innerHTML. Metadata KB có thể chứa HTML → XSS. Fix: `escapeHtml()` từng giá trị.
3. KB card — **index.html:4473-4491** chèn `onclick="selectKB('${kb.name}')"` và `${kb.display_name || kb.name}` thô. kb.name chứa `'` hoặc `<img onerror>` → phá onclick / chèn HTML. Fix: escape + dùng data-attribute thay vì nội suy vào onclick.

Mức độ MEDIUM vì dữ liệu chủ yếu do admin tạo (KB name/metadata), nhưng display_name/description có thể đến từ metadata tài liệu upload. Không escape ở mọi sink là rủi ro thật.

### [MEDIUM] `formatInlineContent` — nối HTML thô bỏ qua DOMPurify (dead code)
File: `static/index.html:3054-3171`

`processedText.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")` và line **3086** `title="${citation.title}"` nối thô, KHÔNG qua DOMPurify. Nếu được gọi với text LLM/citation độc → XSS toàn phần. Grep `formatInlineContent\(` chỉ thấy định nghĩa (line 3054), KHÔNG có caller → hiện là dead code. Rủi ro tiềm ẩn: ai đó dùng lại hàm này tương lai sẽ mở lỗ XSS. Fix: xóa hàm hoặc viết lại bằng DOM-API + escape.

### [MEDIUM] SSE parsing không buffer cross-chunk → mất token
File: `static/index.html:3999-4093`

```js
const chunk = decoder.decode(value, { stream: true });
const lines = chunk.split("\n");          // KHÔNG có buffer dòng dở
for (const line of lines) {
  if (line.startsWith("data: ")) {
    try { JSON.parse(line.slice(6)); }
    catch (parseErr) { /* nuốt lỗi */ }   // line 4089
  }
}
```
Một sự kiện `data: {...}` bị cắt ngang giữa 2 lần `reader.read()` sẽ: nửa đầu fail JSON.parse (bị nuốt), nửa sau không bắt đầu bằng "data: " → bỏ. Token bị MẤT tại ranh giới chunk. Tự lành một phần NẾU server gửi sự kiện `complete`/`done` chứa full answer (line 4060 thay `fullAnswer`). Nếu chỉ dựa token tăng dần → mất chữ. Fix: giữ buffer dòng dở giữa các lần đọc:
```js
let buf = "";
buf += chunk; const lines = buf.split("\n"); buf = lines.pop();
```

### [LOW] `getKbs()` không có try/catch
File: `static/index.html:3304-3315` — không bắt lỗi fetch/json. Lỗi mạng → unhandled rejection. `getModels()` (3317) có try/catch. Nên thống nhất bọc try/catch.

### [LOW] Emoji→inline SVG thiếu aria-label (a11y)
File: `static/analytics.html` (header/stat-icon), `static/index.html` (KB card SVG). SVG trang trí không có `aria-hidden="true"` hoặc `role="img"`+`title`. Screen reader mất ngữ nghĩa so với emoji cũ. Diff analytics.html thuần cosmetic (theme navy + SVG), không có rủi ro XSS/logic.

---

## Unresolved questions

1. Thay đổi auth router-level (gate cả GET reads) là CHỦ ĐÍCH hay vô tình? Nếu chủ đích, UI chat công khai dự kiến hoạt động ra sao khi `/kbs`,`/models` cần token mà không có ô nhập? → Cần xác nhận trước khi vá.
2. Trang index.html có được đặt sau auth proxy/mạng nội bộ riêng không? Nếu mọi người dùng đều là admin, cần cơ chế truyền token (và cân nhắc rủi ro localStorage XSS).
3. `data.error` từ error_response server có bao giờ chứa input do người dùng/attacker kiểm soát (tên file, kb_name) không? → quyết định mức ưu tiên fix sink showNotification.
4. Server có luôn gửi sự kiện `complete`/`done` chứa full answer cho mọi câu trả lời streaming không? Nếu không, lỗi mất token SSE thành HIGH thay vì MEDIUM.
