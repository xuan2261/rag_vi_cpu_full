<!-- Hiển thị hướng dẫn sử dụng hệ thống log -->

Hiển thị hướng dẫn sau cho user:

---

# 📚 Hướng dẫn sử dụng Log Commands

## Danh sách lệnh

| Lệnh | Mô tả | Khi nào dùng |
|------|-------|--------------|
| `/log-init` | Khởi tạo hệ thống log | Lần đầu tiên sử dụng trong dự án |
| `/log-start` | Bắt đầu phiên làm việc | Mỗi khi mở dự án/bắt đầu làm việc |
| `/log-end` | Kết thúc và lưu phiên | Trước khi đóng/nghỉ/kết thúc |
| `/log-quick` | Ghi chú nhanh | Giữa phiên, muốn note nhanh |
| `/log-catchup` | Bắt kịp phiên hiện tại | Quên chạy `/log-start` |
| `/log-history` | Xem lịch sử làm việc | Cần xem lại tiến độ |
| `/log-search` | Tìm kiếm trong log | Tìm thông tin cụ thể |
| `/log-update` | Cập nhật context dự án | Sau thay đổi lớn về dự án |
| `/log-help` | Hiển thị hướng dẫn này | Khi cần trợ giúp |

---

## Quy trình sử dụng

### 🚀 Lần đầu tiên (1 lần duy nhất):
```
/log-init
```

### 📅 Mỗi phiên làm việc:
```
1. /log-start      ← Bắt đầu
2. [Làm việc bình thường]
3. /log-end        ← Kết thúc
```

### 😅 Quên chạy /log-start?
```
/log-catchup      ← Bắt kịp mọi thứ
```

### 📝 Muốn ghi nhanh giữa phiên?
```
/log-quick        ← Không cần dừng công việc
```

---

## Cấu trúc thư mục

```
.claude/
├── commands/              # Các lệnh slash
│   ├── log-init.md
│   ├── log-start.md
│   ├── log-end.md
│   ├── log-quick.md
│   ├── log-catchup.md
│   ├── log-history.md
│   ├── log-search.md
│   ├── log-update.md
│   └── log-help.md
├── PROJECT-CONTEXT.md     # Thông tin dự án (tự động tạo)
└── session-logs/          # File log theo ngày
    ├── 2025-12-20.md
    ├── 2025-12-21.md
    └── ...
```

---

## Mẹo sử dụng

1. **Luôn chạy `/log-start`** khi bắt đầu - giúp Claude hiểu context nhanh hơn
2. **Luôn chạy `/log-end`** khi kết thúc - không mất thông tin quan trọng
3. **Dùng `/log-quick`** cho ý tưởng chợt nảy ra
4. **Dùng `/log-history`** khi cần nhìn lại tổng quan

---

## Cần hỗ trợ thêm?

- Xem lịch sử: `/log-history`
- Tìm kiếm: `/log-search`
- Cập nhật thông tin dự án: `/log-update`
