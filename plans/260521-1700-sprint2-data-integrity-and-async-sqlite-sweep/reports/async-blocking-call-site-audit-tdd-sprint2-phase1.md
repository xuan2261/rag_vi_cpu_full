# Báo Cáo Kiểm Tra Cuộc Gọi Đồng Bộ (Blocking Calls) Trong Async Routes - Sprint 2 Phase 1

**Ngày tạo:** 2026-05-23
**Phương pháp:** Quét mã nguồn thủ công kết hợp AST & phân tích tĩnh trên thư mục `routes/` của HVHQ RAG Assistant.
**Mục tiêu:** Xác định tất cả các hàm `async def` trong các router và đánh giá xem chúng có thực hiện các thao tác I/O đồng bộ, tương tác SQLite hoặc ghi file cấu hình gây chặn (stall) event loop của FastAPI hay không.

---

## 1. Kết Quả Tổng Quan

Qua quá trình kiểm tra toàn bộ 18 tệp tin trong thư mục `routes/`, chúng tôi nhận thấy kiến trúc hiện tại phân chia rõ ràng:
- Phần lớn các API router xử lý tải nặng (như thay đổi model, cấu hình hệ thống, di chuyển embedding, analytics dashboard) đều được định nghĩa là **hàm đồng bộ (`def`)**. FastAPI sẽ tự động chạy các hàm này trong thread pool riêng (FastAPI default threadpool) để không gây nghẽn event loop.
- Các hàm bất đồng bộ (`async def`) tập trung chủ yếu ở hai tệp: `routes/ask.py` (hỏi đáp và streaming) và `routes/api_v1.py` (health check, metrics và danh sách tài liệu).

---

## 2. Bảng Phân Tích Chi Tiết Các Điểm Gọi

Dưới đây là danh sách đầy đủ tất cả các hàm `async def` được tìm thấy trong thư mục `routes/`, đánh giá khả năng chặn event loop và hành động khắc phục:

| File | Tên Hàm | Async? | Điểm Gọi Store / Thao Tác Blocking | Đánh Giá & Quyết Định | Hành Động |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `routes/ask.py` | `_acquire_rate_limit_async` | Yes | `_acquire_rate_limit_sync` -> `try_acquire_rate_limit` (SQLite I/O trên `shared_state.db`) | **BLOCKING (SQLite WRITE/fsync)**. Đã được bọc bằng `asyncio.to_thread`. Cần chuyển sang sử dụng `to_thread_safe` với pool giới hạn `SQLITE_IO_EXECUTOR`. | **Wrap (`to_thread_safe`)** |
| `routes/ask.py` | `api_ask_stream` | Yes | Gọi `_acquire_rate_limit_async`, `_build_stream_response` | An toàn, các bước nặng đều đã được bất đồng bộ hóa hoặc bọc thread. | **Không cần wrap** |
| `routes/ask.py` | `_build_stream_response` | Yes | 1. `maybe_resolve_auto_kb`<br>2. `state.get_emb`<br>3. `state.try_canonical_answer`<br>4. `state.get_llm`<br>5. `_do_retrieval` | **BLOCKING (Model loading, FAISS search, file-IO)**. Các cuộc gọi này đã được bọc bằng `asyncio.to_thread`. Cần di chuyển toàn bộ sang sử dụng helper `to_thread_safe` để quản lý luồng tập trung qua `SQLITE_IO_EXECUTOR`. | **Wrap (`to_thread_safe`)** |
| `routes/ask_streaming_handler.py` | `create_streaming_response_generator_async` | Yes | Phục vụ tạo generator cho streaming, bản thân nó chạy generator bất đồng bộ. | An toàn, không chứa trực tiếp các cuộc gọi store đồng bộ chưa được bọc. | **Không cần wrap** |
| `routes/api_v1.py` | `health_check` | Yes | `state.kb_manager.list_kbs()` | Đọc danh sách thư mục KB. Tác vụ đọc rất nhanh, không ghi dữ liệu hoặc fsync. Không gây nghẽn loop đáng kể. | **Không cần wrap** |
| `routes/api_v1.py` | `liveness_probe` | Yes | Trả về thời gian hiện tại. | Pure in-memory / CPU. Hoàn toàn an toàn. | **Không cần wrap** |
| `routes/api_v1.py` | `readiness_probe` | Yes | Đọc trạng thái model trong bộ nhớ. | Pure in-memory / CPU. Hoàn toàn an toàn. | **Không cần wrap** |
| `routes/api_v1.py` | `system_status` | Yes | `state.kb_manager.get_statistics()` | Thống kê số lượng KB. Thao tác đọc metadata nhanh, không ghi file. | **Không cần wrap** |
| `routes/api_v1.py` | `prometheus_metrics` | Yes | `get_metrics()`, `get_system_info()` | Đọc metrics trong bộ nhớ và thông tin CPU/RAM hệ thống qua thư viện `psutil` (rất nhanh). | **Không cần wrap** |
| `routes/api_v1.py` | `metrics_json` | Yes | `get_metrics().get_metrics_dict()` | Pure in-memory / CPU. Hoàn toàn an toàn. | **Không cần wrap** |
| `routes/api_v1.py` | `list_knowledge_bases` | Yes | `state.kb_manager.list_kbs()`, `get_kb_info()` | Đọc thông tin mô tả KB trên disk (chỉ đọc file nhỏ). Không có SQLite hay fsync. | **Không cần wrap** |
| `routes/api_v1.py` | `get_knowledge_base` | Yes | `state.kb_manager.get_kb_info()` | Chỉ đọc thông tin cấu hình KB trong thư mục. | **Không cần wrap** |
| `routes/api_v1.py` | `list_kb_documents` | Yes | `load_docs_for_kb()` | Đọc danh sách file tài liệu. Thao tác I/O đọc nhỏ. | **Không cần wrap** |
| `routes/api_v1.py` | `dashboard_summary` | Yes | `state.kb_manager.list_kbs()`, `get_analytics_store()` | Đọc metadata KB + lấy danh sách analytics từ bộ nhớ đệm `_analytics_store`. Không có SQLite I/O. | **Không cần wrap** |
| `routes/api_v1.py` | `api_info` | Yes | Trả về dữ liệu tĩnh. | Pure in-memory. Hoàn toàn an toàn. | **Không cần wrap** |
| `routes/api_v1.py` | `get_cache_stats` | Yes | `get_all_cache_stats()` | Lấy thông tin thống kê cache trong bộ nhớ. | **Không cần wrap** |
| `routes/api_v1.py` | `clear_cache` | Yes | `cache.invalidate_all()` (Xóa cache) | **Pure in-memory**. `invalidate_all` chỉ dọn dẹp các dictionary/list trong RAM của `RAGCache`, không hề thực hiện SQLite hay File I/O nào. | **Không cần wrap** |

---

## 3. Kết Luận & Kế Hoạch Thực Hiện

1. **Các router đồng bộ (`def`)**: Không chạm vào vì chúng đã được chạy trên thread pool mặc định của FastAPI.
2. **Các cuộc gọi SQLite và I/O tải nặng trong `routes/ask.py`**:
   - `_acquire_rate_limit_async` dùng `asyncio.to_thread` cần chuyển sang dùng `to_thread_safe`.
   - `_build_stream_response` có 5 điểm dùng `asyncio.to_thread` cần chuyển sang `to_thread_safe` để đảm bảo dùng chung pool giới hạn `SQLITE_IO_EXECUTOR(max_workers=16)` nhằm tránh nghẽn thread pool chính khi hệ thống bị quá tải.
3. **Các điểm gọi khác**: Đã được xác nhận an toàn (chỉ đọc RAM hoặc đọc file rất nhỏ, không ghi SQLite/fsync).
