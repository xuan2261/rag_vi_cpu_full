<!-- Xem lịch sử làm việc tổng hợp từ các file log -->

Xem và tổng hợp lịch sử làm việc từ hệ thống log.

## Thực hiện:

### Bước 1: Kiểm tra

Kiểm tra thư mục `.claude/session-logs/` có tồn tại và có file không.
- Nếu KHÔNG: Thông báo "Chưa có lịch sử log. Chạy `/log-init` để bắt đầu."
- Nếu CÓ: Tiếp tục.

### Bước 2: Đọc tất cả logs

Đọc tất cả file `.md` trong `.claude/session-logs/` theo thứ tự thời gian.

### Bước 3: Tổng hợp và trình bày

```
# 📊 Lịch sử làm việc

## Thống kê
- 📅 Số ngày làm việc: [X]
- 📝 Tổng số phiên: [Y]
- 📁 Files đã thay đổi: [Z]

## Timeline

### [YYYY-MM-DD] - [Thứ]
- Phiên 1: [Tóm tắt ngắn]
- Phiên 2: [Tóm tắt ngắn]

### [YYYY-MM-DD] - [Thứ]
- Phiên 1: [Tóm tắt ngắn]

## Công việc đã hoàn thành (tổng hợp)
- [Liệt kê các milestone/công việc lớn đã xong]

## Việc còn tồn đọng
- [ ] [Tổng hợp các task chưa hoàn thành từ tất cả logs]

## Files thường xuyên thay đổi
- [file1]: [X lần]
- [file2]: [Y lần]
```

### Bước 4: Hỏi thêm

"Bạn muốn xem chi tiết ngày nào hoặc tìm kiếm gì cụ thể? Dùng `/log-search` để tìm kiếm."
