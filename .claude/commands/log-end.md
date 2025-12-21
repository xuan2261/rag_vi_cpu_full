<!-- Kết thúc phiên làm việc, lưu toàn bộ vào log -->

Kết thúc phiên làm việc và lưu log. Thực hiện các bước sau:

## Bước 1: Kiểm tra hệ thống log

Kiểm tra `.claude/session-logs/` có tồn tại không.
- Nếu KHÔNG: Tạo thư mục và thông báo.
- Nếu CÓ: Tiếp tục.

## Bước 2: Xác định file log

- Tên file: `.claude/session-logs/[YYYY-MM-DD].md` với ngày hôm nay
- Nếu file ĐÃ TỒN TẠI: Đọc để xác định số phiên tiếp theo
- Nếu file CHƯA CÓ: Tạo mới với header

## Bước 3: Tổng hợp phiên làm việc

Dựa vào TOÀN BỘ cuộc trò chuyện từ đầu đến giờ, tổng hợp:

### Nội dung cần ghi:

```
---

## Phiên [số] - [HH:MM]

### Tóm tắt
[1-2 câu mô tả tổng quan phiên này làm gì]

### Chủ đề đã thảo luận
- [Liệt kê các chủ đề chính đã trao đổi]

### Công việc đã hoàn thành
- [Liệt kê cụ thể những gì đã làm xong]

### Files đã tạo/sửa đổi
| File | Hành động | Mô tả |
|------|-----------|-------|
| [path/to/file] | Tạo mới/Sửa/Xóa | [Mô tả ngắn] |

### Code quan trọng
[Nếu có đoạn code quan trọng, ghi lại tóm tắt hoặc reference]

### Quyết định kỹ thuật
- [Các quyết định quan trọng đã đưa ra và lý do]

### Vấn đề gặp phải
- [Lỗi, bugs, khó khăn - nếu có]
- [Cách đã giải quyết hoặc còn tồn đọng]

### Việc cần làm tiếp theo
- [ ] [Task 1]
- [ ] [Task 2]
- [ ] [Task 3]

---
```

## Bước 4: Ghi vào file

- Nếu file đã tồn tại: APPEND vào cuối, KHÔNG xóa nội dung cũ
- Nếu file mới: Thêm header `# Conversation Log - [YYYY-MM-DD]` ở đầu

## Bước 5: Xác nhận

Thông báo:
```
✅ Đã lưu log phiên làm việc
📁 File: .claude/session-logs/[YYYY-MM-DD].md
📝 Phiên số: [X]

Hẹn gặp lại! Nhớ chạy /log-start khi quay lại.
```
