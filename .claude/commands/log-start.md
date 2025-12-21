<!-- Bắt đầu phiên làm việc, đọc context và log gần nhất -->

Bắt đầu phiên làm việc mới. Thực hiện các bước sau:

## Bước 1: Kiểm tra hệ thống log

Kiểm tra xem đã có `.claude/PROJECT-CONTEXT.md` và `.claude/session-logs/` chưa.
- Nếu CHƯA CÓ: Thông báo "Hệ thống log chưa được khởi tạo. Chạy `/log-init` trước." và DỪNG LẠI.
- Nếu CÓ: Tiếp tục bước 2.

## Bước 2: Đọc Context

Đọc file `.claude/PROJECT-CONTEXT.md` để hiểu:
- Dự án này là gì
- Công nghệ sử dụng
- Trạng thái hiện tại
- Việc cần làm

## Bước 3: Đọc Log gần nhất

Tìm và đọc file log MỚI NHẤT trong `.claude/session-logs/` (theo ngày).
Nắm bắt:
- Phiên làm việc gần nhất làm gì
- Có việc gì còn dang dở
- Có vấn đề gì cần tiếp tục xử lý

## Bước 4: Tóm tắt cho User

Trình bày ngắn gọn:

```
📂 Dự án: [Tên dự án]
📍 Trạng thái: [Trạng thái từ PROJECT-CONTEXT.md]

📝 Phiên trước ([ngày]):
- [Tóm tắt 2-3 điểm chính]

⏳ Việc cần tiếp tục:
- [Liệt kê từ log hoặc PROJECT-CONTEXT]

✅ Sẵn sàng hỗ trợ. Bạn muốn làm gì hôm nay?
```

Nếu không có log trước đó, thông báo đây là phiên đầu tiên.
