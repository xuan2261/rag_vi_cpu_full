<!-- Cập nhật thông tin context dự án -->

Cập nhật file `.claude/PROJECT-CONTEXT.md` với thông tin mới.

## Thực hiện:

### Bước 1: Đọc CONTEXT hiện tại

Đọc file `.claude/PROJECT-CONTEXT.md` hiện tại.
- Nếu KHÔNG tồn tại: Thông báo và hỏi có muốn chạy `/log-init` không.

### Bước 2: Phân tích phiên hiện tại

Dựa vào cuộc trò chuyện hiện tại, xác định những thay đổi:
- Công nghệ mới được thêm?
- Cấu trúc dự án thay đổi?
- Trạng thái dự án khác?
- Task mới hoặc task hoàn thành?

### Bước 3: Cập nhật PROJECT-CONTEXT.md

Cập nhật các phần sau (giữ nguyên format):

```
## Công nghệ sử dụng
[Thêm công nghệ mới nếu có]

## Cấu trúc dự án
[Cập nhật nếu có thư mục/file mới quan trọng]

## Trạng thái hiện tại
[Cập nhật trạng thái mới nhất]

## Việc cần làm tiếp theo
- [x] [Task đã hoàn thành - đánh dấu]
- [ ] [Task mới]
- [ ] [Task còn lại]
```

### Bước 4: Xác nhận thay đổi

```
✅ Đã cập nhật PROJECT-CONTEXT.md

Các thay đổi:
- [Liệt kê những gì đã thay đổi]

Xem file: .claude/PROJECT-CONTEXT.md
```
