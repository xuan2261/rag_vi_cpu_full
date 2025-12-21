<!-- Khởi tạo hệ thống log lần đầu tiên cho dự án -->

Khởi tạo hệ thống log cho dự án này. Thực hiện các bước sau:

## Bước 1: Kiểm tra và tạo cấu trúc thư mục

Kiểm tra và tạo nếu chưa có:
- Thư mục `.claude/`
- Thư mục `.claude/session-logs/`

## Bước 2: Tạo file PROJECT-CONTEXT.md

Tạo file `.claude/PROJECT-CONTEXT.md` với nội dung:

```
# Project Context

## Thông tin dự án
- **Tên:** [Lấy từ tên thư mục hiện tại]
- **Đường dẫn:** [Đường dẫn đầy đủ của dự án]
- **Mô tả:** [Hỏi user hoặc phân tích từ README nếu có]
- **Ngày khởi tạo log:** [Ngày hôm nay]

## Công nghệ sử dụng
[Phân tích từ package.json, requirements.txt, hoặc các file config. Nếu không có, hỏi user]

## Cấu trúc dự án
[Liệt kê cấu trúc thư mục chính của dự án]

## Quy tắc và Convention
- [Hỏi user hoặc để trống]

## Trạng thái hiện tại
- Mới khởi tạo hệ thống log

## Việc cần làm tiếp theo
- [ ] [Hỏi user có task nào cần làm không]
```

## Bước 3: Tạo file log đầu tiên

Tạo file `.claude/session-logs/[YYYY-MM-DD].md` với ngày hôm nay:

```
# Conversation Log - [Ngày hôm nay]

---

## Phiên 1 - [Giờ hiện tại]

### Tóm tắt
Khởi tạo hệ thống log cho dự án.

### Công việc đã hoàn thành
- Tạo cấu trúc thư mục .claude/
- Tạo file PROJECT-CONTEXT.md
- Tạo file log đầu tiên

### Việc cần làm tiếp theo
- [ ] [Từ user input]

---
```

## Bước 4: Xác nhận và hướng dẫn

Sau khi hoàn tất, thông báo:
- Đã khởi tạo thành công
- Hướng dẫn sử dụng: `/log-start` khi bắt đầu, `/log-end` khi kết thúc
- Gợi ý chạy `/log-help` để xem đầy đủ hướng dẫn
