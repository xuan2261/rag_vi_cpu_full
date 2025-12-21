<!-- Bắt kịp log cho phiên đang chạy khi quên /log-start -->

Bắt kịp và ghi log cho phiên hiện tại khi đã quên chạy `/log-start`.

## Bước 1: Kiểm tra hệ thống

Kiểm tra `.claude/PROJECT-CONTEXT.md` và `.claude/session-logs/` có tồn tại không.
- Nếu KHÔNG: Chạy quy trình tương tự `/log-init` trước, sau đó tiếp tục.
- Nếu CÓ: Tiếp tục bước 2.

## Bước 2: Phân tích cuộc trò chuyện

Đọc và phân tích TOÀN BỘ cuộc trò chuyện từ tin nhắn đầu tiên đến hiện tại:
- Các chủ đề đã thảo luận
- Công việc đã làm
- Files đã tạo/sửa
- Quyết định đã đưa ra
- Vấn đề đã gặp

## Bước 3: Tạo log đầy đủ

Tạo hoặc append vào file `.claude/session-logs/[YYYY-MM-DD].md`:

```
---

## Phiên [số] - [Giờ bắt đầu ước tính] đến [Giờ hiện tại] (Catchup)

### Tóm tắt
[Mô tả tổng quan phiên này]

### Chủ đề đã thảo luận
- [Liệt kê đầy đủ]

### Công việc đã hoàn thành
- [Liệt kê tất cả]

### Files đã tạo/sửa đổi
| File | Hành động | Mô tả |
|------|-----------|-------|
| [path] | [action] | [desc] |

### Quyết định kỹ thuật
- [Liệt kê]

### Vấn đề gặp phải
- [Nếu có]

### Việc cần làm tiếp theo
- [ ] [Tasks]

> ⚠️ Log này được tạo bằng /log-catchup (bắt kịp giữa phiên)

---
```

## Bước 4: Cập nhật PROJECT-CONTEXT.md nếu cần

Nếu có thay đổi quan trọng về trạng thái dự án, cập nhật `.claude/PROJECT-CONTEXT.md`.

## Bước 5: Xác nhận

```
✅ Đã bắt kịp log cho phiên hiện tại
📁 File: .claude/session-logs/[YYYY-MM-DD].md
📝 Đã ghi lại [X] chủ đề, [Y] files thay đổi

Tiếp tục làm việc bình thường. Nhớ chạy /log-end khi kết thúc.
```
