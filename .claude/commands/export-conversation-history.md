# Export Conversation History

Lưu lại conversation history của phiên Claude Code hiện tại.

## Hướng dẫn Export trong Zed

### Bước 1: Mở thread hiện tại dưới dạng Markdown

Sử dụng Command Palette (`Cmd+Shift+P` / `Ctrl+Shift+P`) và chạy:
```
agent: open active thread as markdown
```

### Bước 2: Save file

Lưu file markdown vào thư mục `conversation_history/` với tên theo format:
```
conversation_history/YYYY-MM-DD_HH-MM_[mô-tả-ngắn].md
```

**Ví dụ:** `conversation_history/2025-12-21_11-30_fix-dashboard-bugs.md`

### Phím tắt hữu ích trong Zed

| Phím tắt | Chức năng |
|----------|-----------|
| `Cmd/Ctrl + Shift + J` | Xem/chuyển thread gần đây |
| `Cmd/Ctrl + Shift + H` | Xem toàn bộ lịch sử (View All) |

## Tự động tạo file placeholder

Khi chạy command này, Claude sẽ tạo một file placeholder với timestamp hiện tại.

---

**Lưu ý:** 
- Zed chưa hỗ trợ đầy đủ resuming threads / editing past messages cho external agents như Claude Code
- Workflow "mở ra markdown rồi save" là cách ổn định nhất để lưu trữ
- Nhớ commit các file conversation history vào git nếu muốn backup

$ARGUMENTS: description - Mô tả ngắn cho file (không bắt buộc)
