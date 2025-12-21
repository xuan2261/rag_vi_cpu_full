<!-- Tìm kiếm thông tin trong lịch sử log -->

Tìm kiếm trong lịch sử log.

## Thực hiện:

### Bước 1: Hỏi từ khóa

Hỏi user: "🔍 Bạn muốn tìm kiếm gì trong lịch sử log?"

Chờ user nhập từ khóa hoặc mô tả.

### Bước 2: Tìm kiếm

Đọc tất cả files trong `.claude/session-logs/` và tìm:
- Nội dung chứa từ khóa (không phân biệt hoa thường)
- Tên file, ngày tháng liên quan
- Context xung quanh kết quả

### Bước 3: Trình bày kết quả

```
# 🔍 Kết quả tìm kiếm: "[từ khóa]"

## Tìm thấy [X] kết quả trong [Y] files

### 📄 [YYYY-MM-DD].md
**Phiên [số]:**
> [Trích dẫn đoạn text chứa từ khóa với context]

**Liên quan đến:**
- [Chủ đề]
- [Files]

---

### 📄 [YYYY-MM-DD].md
**Phiên [số]:**
> [Trích dẫn]

---
```

### Bước 4: Gợi ý

Nếu không tìm thấy: "Không tìm thấy kết quả. Thử từ khóa khác?"
Nếu có kết quả: "Bạn muốn xem chi tiết phần nào?"
