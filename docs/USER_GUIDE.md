# Hướng Dẫn Sử Dụng - HVHQ RAG Assistant

Tài liệu hướng dẫn chi tiết cách sử dụng hệ thống trợ lý AI hỏi đáp nội bộ Học viện Hải quân.

---

## Mục Lục

1. [Giới Thiệu](#1-giới-thiệu)
2. [Truy Cập Hệ Thống](#2-truy-cập-hệ-thống)
3. [Giao Diện Chính](#3-giao-diện-chính)
4. [Cách Đặt Câu Hỏi](#4-cách-đặt-câu-hỏi)
5. [Cài Đặt & Tùy Chỉnh](#5-cài-đặt--tùy-chỉnh)
6. [Quản Lý Knowledge Base](#6-quản-lý-knowledge-base)
7. [Analytics Dashboard](#7-analytics-dashboard)
8. [Mẹo Sử Dụng Hiệu Quả](#8-mẹo-sử-dụng-hiệu-quả)
9. [Câu Hỏi Thường Gặp](#9-câu-hỏi-thường-gặp)
10. [Xử Lý Sự Cố](#10-xử-lý-sự-cố)

---

## 1. Giới Thiệu

### 1.1 HVHQ RAG Assistant là gì?

HVHQ RAG Assistant là hệ thống trợ lý AI thông minh, được thiết kế để:

- **Tra cứu thông tin** từ các văn bản, quy định nội bộ
- **Trả lời câu hỏi** dựa trên cơ sở tri thức đã được đào tạo
- **Hỗ trợ cán bộ, giảng viên** tìm kiếm thông tin nhanh chóng
- **Hoạt động offline** - không cần kết nối internet

### 1.2 Các Tính Năng Chính

| Tính năng | Mô tả |
|-----------|-------|
| 💬 Hỏi đáp thông minh | Trả lời câu hỏi bằng tiếng Việt tự nhiên |
| 📚 Multi-KB | Hỗ trợ nhiều cơ sở tri thức khác nhau |
| 🔍 Hybrid Search | Kết hợp tìm kiếm ngữ nghĩa và từ khóa |
| ⚡ Streaming | Hiển thị câu trả lời theo thời gian thực |
| 📊 Analytics | Thống kê sử dụng và phân tích |
| 🌙 Dark/Light Mode | Giao diện tối/sáng tùy chọn |

### 1.3 Điểm Mới Ở Bản V7.1

| Tính năng | Mô tả |
|-----------|-------|
| **Đọc đủ bảng biểu & công thức DOCX** | Không còn bỏ sót bảng biểu, công thức OMML hay lời mở đầu khi nạp quy chế |
| **Ngữ cảnh Điều gốc đầy đủ** | Tự mở rộng các đoạn con về đúng Điều liên quan (Parent-Child) giúp câu trả lời đủ ý |
| **Phản hồi nhanh hơn trên CPU 8 GB RAM** | Chạy Zero-PyTorch ONNX INT8 + `BM25S` + `llama-server`, bỏ qua rerank dư thừa ở câu rõ ràng (Adaptive Fast-Path) và có cache cho streaming |
| **An toàn hiển thị hơn** | Lọc XSS hai lớp (`nh3` + `DOMPurify 3.5.1`) cả khi streaming |
| **Prompt Templates / Memory / Intent** | 9 templates hot-reload, hội thoại đa lượt qua `session_id`, tự chọn cấu hình tìm kiếm theo loại câu hỏi |

---

## 2. Truy Cập Hệ Thống

### 2.1 Địa Chỉ Truy Cập

Mở trình duyệt web và truy cập:

```
http://localhost:8000
```

*(Mặc định cổng `8000`; quản trị viên có thể đổi qua biến `PORT` trong `.env`.)*

Hoặc nếu server được cấu hình với IP cụ thể trong mạng LAN:

```
http://<IP-SERVER>:8000
```

### 2.2 Yêu Cầu Trình Duyệt

- Google Chrome 80+
- Mozilla Firefox 75+
- Microsoft Edge 80+
- Safari 13+

**Lưu ý:** Khuyến nghị sử dụng Chrome hoặc Firefox để có trải nghiệm tốt nhất.

---

## 3. Giao Diện Chính

### 3.1 Bố Cục Màn Hình

```
┌─────────────────────────────────────────────────────────────┐
│                        HEADER                                │
│  📊 Analytics Dashboard    🔍 RAG Debug Dashboard           │
├──────────────┬──────────────────────────────────────────────┤
│   SIDEBAR    │              CHAT AREA                       │
│              │                                              │
│  ⚙️ Cài đặt  │    👋 Chào mừng đến với HVHQ RAG            │
│  📚 KB       │                                              │
│  🔧 Quản lý  │    [Các câu hỏi mẫu]                        │
│              │                                              │
│              ├──────────────────────────────────────────────┤
│              │  [Ô nhập câu hỏi]              [Gửi]         │
└──────────────┴──────────────────────────────────────────────┘
```

Links nhanh:
- Main UI: `http://localhost:8000/`
- Analytics: `http://localhost:8000/analytics.html`
- Debug Dashboard: `http://localhost:8000/enhanced_debug_dashboard.html`

### 3.2 Các Thành Phần

| Vùng | Chức năng |
|------|-----------|
| **Header** | Tiêu đề, links đến Dashboard |
| **Sidebar** | Cài đặt, quản lý KB, thông tin hệ thống |
| **Chat Area** | Vùng hội thoại chính |
| **Input Area** | Ô nhập câu hỏi |

### 3.3 Chuyển Đổi Giao Diện (Theme)

Click nút **🌙/☀️** ở góc trên sidebar để chuyển đổi:

- **🌙 Dark Mode** (mặc định) - Giao diện tối, dễ nhìn trong môi trường ánh sáng yếu
- **☀️ Light Mode** - Giao diện sáng, phù hợp môi trường nhiều ánh sáng

---

## 4. Cách Đặt Câu Hỏi

### 4.1 Bước Cơ Bản

1. **Chọn Knowledge Base** phù hợp trong sidebar (nếu có nhiều KB)
2. **Nhập câu hỏi** vào ô "Nhập câu hỏi tại đây..."
3. **Nhấn nút Gửi** hoặc **Enter** để gửi
4. **Đợi câu trả lời** hiển thị

### 4.2 Ví Dụ Câu Hỏi Tốt

```
✅ "Điều kiện để được xét nâng ngạch giảng viên chính là gì?"

✅ "Quy định về thời gian nghỉ phép năm của cán bộ?"

✅ "Tiêu chuẩn chức danh Phó giáo sư theo quy định hiện hành?"

✅ "Sinh viên không đạt một học phần thì xử lý như thế nào?"
```

### 4.3 Ví Dụ Câu Hỏi Cần Cải Thiện

```
❌ "Nghỉ phép" → Quá ngắn, không rõ ý

✅ Sửa: "Quy định về thời gian và điều kiện nghỉ phép năm?"

---

❌ "Giảng viên" → Không rõ muốn hỏi gì

✅ Sửa: "Tiêu chuẩn để trở thành giảng viên chính?"

---

❌ "Làm sao để..." → Câu hỏi chung chung

✅ Sửa: "Quy trình nộp hồ sơ xét nâng ngạch gồm những bước nào?"
```

### 4.4 Hiểu Câu Trả Lời

Mỗi câu trả lời bao gồm:

1. **Nội dung chính** - Câu trả lời được format với:
   - **In đậm** cho từ khóa quan trọng
   - Danh sách có đánh số hoặc bullet
   - Tham chiếu điều khoản (VD: `Điều 5`)

2. **Citations** - Nguồn tham khảo:
   ```
   [1] Điều 5 - Quy chế đào tạo
   [2] Phụ lục II - Tiêu chuẩn chức danh
   ```
   Click vào citation để highlight nguồn.

3. **Metadata** - Thông tin bổ sung:
   - Thời gian trả lời
   - Knowledge Base được sử dụng

---

## 5. Cài Đặt & Tùy Chỉnh

### 5.1 Cài Đặt Cơ Bản (Sidebar)

#### Knowledge Base
Chọn cơ sở tri thức để tra cứu:
- `default` - KB mặc định
- Các KB khác tùy theo cấu hình

#### LLM Model
Chọn mô hình ngôn ngữ:
- Mặc định: Model được cấu hình sẵn
- Có thể đổi model nếu có nhiều lựa chọn

#### Embedding Model
Chọn mô hình embedding cho tìm kiếm:
- Mặc định: Model được cấu hình sẵn

#### Top-K Results
Số lượng kết quả tìm kiếm (1-15):
- Mặc định: 5
- Tăng để có nhiều nguồn hơn
- Giảm để câu trả lời ngắn gọn hơn

### 5.2 Tùy Chọn Nâng Cao

| Tùy chọn | Mô tả | Mặc định |
|----------|-------|----------|
| **Luôn trả lời tiếng Việt** | Bắt buộc trả lời bằng tiếng Việt | ❌ Tắt |
| **Multi-hop (nâng cao)** | Tìm kiếm đa bước cho câu hỏi phức tạp | ❌ Tắt |
| **Streaming (real-time)** | Hiển thị từng từ khi trả lời | ✅ Bật |

### 5.3 Lưu Cài Đặt

Hệ thống **tự động lưu** cài đặt vào trình duyệt. Lần sau truy cập, cài đặt sẽ được khôi phục.

---

## 6. Quản Lý Knowledge Base

### 6.1 Xem Danh Sách KB

Trong sidebar, phần **Knowledge Base** hiển thị:

```
📚 default          ✓ Indexed
   125 chunks • 15 docs

📋 quy_che          ✓ Indexed
   89 chunks • 8 docs

📖 huong_dan        ⚠ Building
   0 chunks • 3 docs
```

### 6.2 Tạo KB Mới

1. Click **➕ Tạo KB mới**
2. Điền thông tin:
   - **Tên KB (ID)**: vd `chucdanh`, `quydinh`
   - **Tên hiển thị**: vd "Quy định Chức danh"
   - **Mô tả**: Mô tả ngắn gọn
3. Click **Tạo KB**

### 6.3 Tải Tài Liệu

1. Click **📁 Tải tài liệu** hoặc vào KB cụ thể
2. Chọn file (PDF, DOCX, TXT)
3. Đợi upload hoàn thành
4. Click **🔄 Xây lại chỉ mục** để cập nhật

### 6.4 Xem Thông Tin Chi Tiết KB

Click vào icon **ℹ️** bên cạnh tên KB để xem:

- **Thông tin cơ bản**: Tên, mô tả, ngày tạo/cập nhật
- **Thống kê**: Số tài liệu, số chunks, kích thước
- **Chất lượng Index**: Điểm đánh giá, chunks trống/trùng
- **Danh sách tài liệu**: Các file đã upload

### 6.5 Rebuild Index

Sau khi thêm/xóa tài liệu, cần rebuild:

1. Click **🔄** bên cạnh KB
2. Hoặc click **🔄 Xây lại chỉ mục** trong sidebar
3. Đợi quá trình hoàn thành (có thể mất vài phút)

---

## 7. Analytics Dashboard

### 7.1 Truy Cập Dashboard

Click **📊 Logging Dashboard** ở header hoặc truy cập:

```
http://localhost:8000/analytics.html
```

### 7.2 Các Thống Kê

| Metric | Mô tả |
|--------|-------|
| **Tổng số queries** | Tổng câu hỏi đã xử lý |
| **Thời gian TB** | Thời gian phản hồi trung bình |
| **Hôm nay** | Số queries trong ngày |
| **Nguồn TB/query** | Số nguồn tham khảo trung bình |

### 7.3 Biểu Đồ

- **Queries theo thời gian**: Xu hướng sử dụng
- **Phân bổ thời gian phản hồi**: Hiệu suất hệ thống
- **Queries theo KB**: Phân bố theo cơ sở tri thức

### 7.4 Export Dữ Liệu

Click **📥 Export CSV** để tải xuống dữ liệu analytics.

---

## 8. Mẹo Sử Dụng Hiệu Quả

### 8.1 Đặt Câu Hỏi Hiệu Quả

1. **Cụ thể và rõ ràng**
   ```
   ❌ "Quy định nghỉ phép"
   ✅ "Cán bộ được nghỉ phép năm bao nhiêu ngày theo quy định?"
   ```

2. **Nêu ngữ cảnh**
   ```
   ❌ "Điều kiện nâng ngạch"
   ✅ "Điều kiện nâng ngạch từ giảng viên lên giảng viên chính?"
   ```

3. **Một câu hỏi tại một thời điểm**
   ```
   ❌ "Điều kiện và quy trình nâng ngạch, thời gian xét duyệt?"
   ✅ Hỏi từng phần riêng biệt
   ```

### 8.2 Sử Dụng Citations

- Click vào **[1], [2]...** trong câu trả lời để xem nguồn
- Hover để xem tên file nguồn
- Kiểm tra nguồn để xác nhận thông tin

### 8.3 Khi Câu Trả Lời Không Đủ

1. **Tăng Top-K**: Để có thêm nguồn tham khảo
2. **Bật Multi-hop**: Cho câu hỏi phức tạp
3. **Đổi KB**: Thử knowledge base khác
4. **Đặt lại câu hỏi**: Dùng từ khóa khác

### 8.4 Phím Tắt

| Phím | Chức năng |
|------|-----------|
| **Enter** | Gửi câu hỏi |
| **Shift + Enter** | Xuống dòng (không gửi) |

---

## 9. Câu Hỏi Thường Gặp

### Q: Tại sao câu trả lời không chính xác?

**A:** Có thể do:
- Knowledge base chưa có thông tin liên quan
- Câu hỏi quá chung chung
- Cần rebuild index sau khi thêm tài liệu mới

**Giải pháp:**
1. Đặt câu hỏi cụ thể hơn
2. Kiểm tra KB đã có tài liệu liên quan chưa
3. Liên hệ admin để cập nhật KB

### Q: Hệ thống phản hồi chậm?

**A:** Thời gian phản hồi phụ thuộc vào:
- Độ phức tạp câu hỏi
- Kích thước KB
- Tài nguyên server

**Giải pháp:**
1. Giảm Top-K
2. Tắt Multi-hop nếu không cần thiết
3. Liên hệ admin nếu quá chậm thường xuyên

### Q: Không tìm thấy thông tin trong KB?

**A:** 
1. Kiểm tra KB đã được chọn đúng chưa
2. Thử từ khóa khác
3. Xác nhận tài liệu đã được upload và index

### Q: Cài đặt bị mất sau khi đóng trình duyệt?

**A:** Kiểm tra:
1. Trình duyệt có bật chế độ ẩn danh không
2. LocalStorage có bị chặn không
3. Clear cache có thể xóa cài đặt

### Q: Làm sao để xóa lịch sử hội thoại?

**A:** Click **🗑️ Xóa lịch sử** trong sidebar.

---

## 10. Xử Lý Sự Cố

### 10.1 Không Kết Nối Được Server

**Triệu chứng:** Trang web không load, hiển thị lỗi kết nối

**Giải pháp:**
1. Kiểm tra server đang chạy
2. Kiểm tra đúng địa chỉ IP/port
3. Kiểm tra firewall không chặn port 8000
4. Liên hệ admin hệ thống

### 10.2 Lỗi "Model không tải được"

**Triệu chứng:** Thông báo lỗi khi đổi model

**Giải pháp:**
1. Đợi vài giây và thử lại
2. Refresh trang (F5)
3. Kiểm tra model file tồn tại
4. Liên hệ admin

### 10.3 Câu Trả Lời Bị Cắt Ngang

**Triệu chứng:** Câu trả lời không hoàn chỉnh

**Giải pháp:**
1. Đặt lại câu hỏi ngắn gọn hơn
2. Tắt Streaming và thử lại
3. Liên hệ admin để kiểm tra cấu hình MAX_TOKENS

### 10.4 Giao Diện Hiển Thị Lỗi

**Triệu chứng:** Layout bị vỡ, CSS không load

**Giải pháp:**
1. Clear cache trình duyệt (Ctrl+Shift+Delete)
2. Thử trình duyệt khác
3. Kiểm tra console (F12) để xem lỗi cụ thể

### 10.5 Lưu Ý Quyền Quản Trị & Liên Hệ Hỗ Trợ

- Các thao tác quản trị (tạo/xóa KB, upload tài liệu, đổi model, rebuild index) được bảo vệ bằng Bearer Token ở phía backend (`HVHQ_ADMIN_TOKEN`); giao diện nhập token trực tiếp trên web (`static/*.html`) tạm hoãn sang đợt sau.
- Quản trị viên triển khai máy Windows LAN 8 GB RAM xem thêm: [DEPLOY_WINDOWS_8GB_V7.md](./DEPLOY_WINDOWS_8GB_V7.md).

Nếu gặp vấn đề không thể tự giải quyết:

- **Email:** [admin@hvhq.edu.vn]
- **Điện thoại:** [Số nội bộ]
- **Khoa Kỹ thuật Cơ sở** - Học viện Hải quân

---

## Phụ Lục

### A. Thuật Ngữ

| Thuật ngữ | Giải thích |
|-----------|------------|
| **KB (Knowledge Base)** | Cơ sở tri thức - tập hợp tài liệu đã được xử lý |
| **Chunk** | Đoạn văn bản nhỏ được chia từ tài liệu gốc |
| **Index** | Chỉ mục tìm kiếm (`.faiss` + `.bm25s`), giúp tra cứu nhanh |
| **Embedding** | Biểu diễn số học của văn bản (ONNX INT8 hoặc SentenceTransformer) |
| **LLM** | Large Language Model - mô hình ngôn ngữ lớn (chạy qua `llama-server` hoặc `llama_cpp`) |
| **RAG** | Retrieval-Augmented Generation - sinh câu trả lời dựa trên tìm kiếm |
| **Streaming** | Hiển thị kết quả theo thời gian thực từng phần |
| **Multi-hop** | Tìm kiếm đa bước cho câu hỏi phức tạp |

### B. Shortcuts Keyboard

| Phím tắt | Chức năng |
|----------|-----------|
| `Enter` | Gửi câu hỏi |
| `Shift + Enter` | Xuống dòng |
| `F5` | Refresh trang |
| `Ctrl + Shift + Delete` | Mở clear cache |
| `F12` | Mở Developer Tools |

---

*Tài liệu được cập nhật: 2026-12-24*
*Phiên bản: V7.1*
*Khoa Kỹ thuật Cơ sở - Học viện Hải quân*
