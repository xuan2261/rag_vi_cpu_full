# Product Owner Sign-off: Analytics Retry Budget & Telemetry SLO

**Ngày phê duyệt:** 2026-05-21  
**Tham chiếu:** Sprint 2 Overview - Validation Log Session 1 Q1  
**Người quyết định:** Ban dự án HVHQ RAG & Product Owner  

---

## 1. Bối Cảnh
Telemetry/Analytics là các dữ liệu theo dõi hiệu năng và hành vi hỏi đáp của người dùng (không chứa thông tin nhạy cảm PII). 
Trong trường hợp database bị khóa (lock timeout) hoặc xảy ra sự cố I/O nghiêm trọng, việc tiếp tục lưu giữ dữ liệu telemetry trong bộ nhớ vô hạn sẽ gây tràn RAM (Out of Memory) của tiến trình worker. 
Do đó, chúng tôi cần thiết lập một **Ngân sách Retry (Retry Budget)** và chính sách loại bỏ sự kiện (Drop Policy) rõ ràng đã được Product Owner phê duyệt.

---

## 2. Cấu Hình Phê Duyệt (SLO Parameters)

Ban dự án đã thống nhất lựa chọn **Phương án 1 (Drop-with-counter + Alarming)** với cấu hình chi tiết như sau:

| Tham số | Giá trị | Mô tả |
| :--- | :--- | :--- |
| **Số lần Retry (`MAX_RETRIES`)** | `3` lần | Tổng số lần cố gắng flush lại dữ liệu trước khi quyết định drop. |
| **Lịch trình Trì hoãn (`BACKOFF_MS`)** | `[0, 50, 200, 800]` ms | Khoảng cách trì hoãn lũy thừa tăng dần giữa các lần retry. Tổng thời gian retry tối đa khoảng ~1.05 giây. |
| **Sức chứa bộ đệm (`BUFFER_MAXLEN`)** | `10,000` sự kiện | Giới hạn dung lượng hàng đợi `deque` để tránh phình to bộ nhớ (dung lượng RAM tối đa ~5MB). |
| **Chính sách Overflow** | Drop oldest | Khi hàng đợi vượt quá 10,000 sự kiện, sự kiện cũ nhất sẽ bị đẩy ra (evict) và ghi nhận vào bộ đếm. |
| **Ngưỡng Cảnh Báo (Alarming)** | `_dropped_count > 0` | Hệ thống sẽ ghi log `WARNING` (throttled 1 lần/phút) và đẩy cảnh báo nếu có bất kỳ sự kiện nào bị bỏ rơi trong vòng 5 phút. |

---

## 3. Phân Tích Rủi Ro & Đánh Giá
- **Tải đỉnh điểm:** Với tần suất 50 RPS liên tục trong lúc database bị khóa hoàn toàn trong 1 giờ, số lượng sự kiện bị mất tối đa là 180,000 sự kiện. Rủi ro này được đánh giá là **Chấp nhận được** đối với dữ liệu telemetry.
- **An toàn hệ thống:** Việc cap bộ đệm 10,000 sự kiện giúp loại bỏ hoàn toàn nguy cơ worker bị crash do OOM.
- **Tính khả thi:** Tránh được việc tạo thêm bảng tạm phức tạp `_pending_failed` trong SQLite, thu hẹp phạm vi ảnh hưởng và giảm thiểu I/O overhead cho CPU.

---

## 4. Quyết Định Ký Duyệt
Đồng ý triển khai cơ chế **Drop-with-counter** theo các tham số trên cho Sprint 2.
Việc nghiên cứu bảng tạm bền vững `_pending_failed` sẽ được hoãn lại sang Sprint 3 nếu dữ liệu giám sát sản xuất cho thấy tần suất rớt sự kiện thực tế vượt quá mức chịu lỗi của hệ thống.
