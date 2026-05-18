# Brainstorm: Cải tiến Slides Cuộc thi KH&CN

## Đánh giá hiện trạng

**Điểm mạnh đã có:**
- 28 slides đầy đủ nội dung, bám sát báo cáo thuyết minh
- Bảng màu Navy/Teal/Gold phù hợp môi trường quân sự
- 7 hình ảnh thực tế từ dự án (screenshot UI, sơ đồ pipeline)
- Stat cards, quote bands, process steps tạo đa dạng layout
- Speaker notes chuẩn bị sẵn

---

## ❌ VẤN ĐỀ PHÁT HIỆN

### P1 — Hình ảnh sơ đồ quá nhỏ và mờ khi chiếu
- `image1.png` (pipeline RAG): **1024×228 px** — rất mỏng, ngang, chữ nhỏ. Khi đặt vào slide widescreen → bị thu nhỏ, BGK ngồi xa không đọc được
- `image3.png` (KB build): **1224×264 px** — tương tự, quá mỏng
- `image7.png` (router): **908×356 px** — tạm được nhưng chữ vẫn nhỏ
- **Tác động:** 3 slide quan trọng nhất (pipeline, KB, router) bị yếu trực quan

### P2 — Lặp layout quá nhiều
- 15/28 slides dùng cùng pattern "card grid" (rounded rect + badge + title + body)
- BGK xem liên tục → mất sự chú ý, cảm giác "AI-generated"
- Cần vary layout: half-bleed image, full diagram, big quote, timeline, before/after

### P3 — Thiếu slide "Before → After" tạo ấn tượng mạnh
- Không có slide minh hoạ kịch bản cũ (mở từng PDF, Ctrl+F) vs kịch bản mới (hỏi chatbot → nhận trả lời có nguồn)
- Đây là slide thuyết phục nhất cho BGK phi kỹ thuật

### P4 — Slide demo (17-20) nặng text, thiếu annotation trên screenshot
- image4.png (chat demo) rất tốt nhưng BGK không biết nhìn vào đâu
- Cần mũi tên/vòng tròn highlight: "câu hỏi ở đây", "citation ở đây", "nguồn tài liệu ở đây"

### P5 — 28 slides có thể quá nhiều cho 15-20 phút
- Cuộc thi thường 15 phút trình bày + 5 phút phản biện
- 28 slides = ~32 giây/slide → không kịp giải thích
- Cần gộp hoặc đưa vào backup appendix

### P6 — Thiếu biểu đồ so sánh hiệu năng (bar/column chart)
- Slide 21 dùng stat cards + bảng text → không trực quan
- Biểu đồ cột "Tra cứu thủ công (15-30 phút) vs Chatbot AI (10-34 giây)" sẽ ấn tượng hơn 100x

### P7 — Quote band lặp đi lặp lại ở gần như mọi slide
- Trở thành "noise" — BGK không còn chú ý
- Chỉ nên giữ ở 3-4 slide quan trọng nhất

### P8 — image5.png (Logging) hiển thị "No performance data available"
- BGK sẽ thấy dashboard trống → phản tác dụng
- Cần chụp lại khi có dữ liệu hoặc bỏ slide này

---

## ✅ ĐỀ XUẤT CẢI TIẾN (Theo thứ tự ưu tiên)

### 1. 🔴 Tạo lại sơ đồ pipeline/KB/router bằng generate_image (HIGH)
**Vấn đề:** image1, image3, image7 quá nhỏ, chữ mờ
**Giải pháp:** Dùng AI generate hình sơ đồ mới chất lượng cao, resolution lớn, font to, phối màu Navy/Teal/Gold matching deck
- **RAG Pipeline**: Sơ đồ dọc hoặc zigzag, mỗi bước là 1 box lớn có icon
- **KB Build Pipeline**: Sơ đồ ngang với icon file/chunk/vector/index
- **Semantic Router**: Tree diagram rõ ràng, 5 nhánh có màu riêng

### 2. 🔴 Thêm slide "Before vs After" (HIGH)
**Vị trí:** Sau slide 3 (Problem), trước slide 4
**Layout:** Split slide — trái "TRƯỚC" (đỏ), phải "SAU" (xanh)
- Trái: Icon thư mục → mở từng file → Ctrl+F → "15-30 phút, không có nguồn"
- Phải: Icon chat → hỏi tự nhiên → "10-34 giây, có citation"
- Tạo contrast mạnh cho BGK phi kỹ thuật

### 3. 🔴 Thêm annotation arrows lên screenshot demo (HIGH)
**Slide 18 (chat demo):** Vẽ callout boxes trên image4.png:
- Mũi tên 1: "Câu hỏi tiếng Việt tự nhiên" → ô input
- Mũi tên 2: "Trả lời theo Điều 7" → phần câu trả lời
- Mũi tên 3: "Nguồn trích dẫn kiểm chứng" → source cards dưới cùng
**Cách làm:** Generate hình mới overlay annotations lên image4.png

### 4. 🟡 Gộp slides để giảm xuống ~22-24 slides (MEDIUM)
Đề xuất gộp:
- Slide 15 (Models) + Slide 16 (Engineering) → 1 slide "Nền tảng kỹ thuật"
- Slide 19 (Debug) + Slide 20 (Logging) → 1 slide "Monitoring & Debug"
- Slide 24 (Feasibility) + Slide 25 (Scalability) → 1 slide "Triển khai & Nhân rộng"
- Slide 22 (Innovations) → gộp vào từng slide liên quan, bỏ slide riêng

### 5. 🟡 Thêm biểu đồ cột so sánh thời gian (MEDIUM)
**Slide mới hoặc thay thế slide 21:**
- Biểu đồ cột: "Tra cứu thủ công" (30 phút = thanh đỏ dài) vs "Chatbot AI HVHQ" (34 giây = thanh xanh rất ngắn)
- Tỷ lệ 53:1 → rất ấn tượng trực quan
- Dùng pptxgenjs chart hoặc generate_image

### 6. 🟡 Thay image5.png (Logging dashboard trống) (MEDIUM)
**Lựa chọn:**
- A: Chạy hệ thống, tạo traffic, chụp lại dashboard khi có data
- B: Nếu không chạy được → bỏ slide 20, gộp vào debug slide
- C: Generate hình mockup logging dashboard có data mẫu

### 7. 🟢 Giảm quote band xuống 4-5 slide quan trọng (LOW)
Chỉ giữ ở:
- Slide 2 (Agenda) — set context
- Slide 5 (Solution) — thông điệp chính
- Slide 9 (Pipeline) — phân biệt RAG
- Slide 22 (Innovation) — tóm tắt sáng tạo
- Bỏ ở tất cả slide khác

### 8. 🟢 Vary layout cho một số slides (LOW)
- Slide 6 (3 giá trị): Thay card grid → 3 icon tròn lớn + text dưới
- Slide 13 (Cache): Thay cards → funnel/waterfall diagram
- Slide 14 (Security): Thay 2 box → shield icon giữa + items xung quanh

---

## Tóm tắt ưu tiên

| # | Cải tiến | Ưu tiên | Effort | Impact |
|---|----------|---------|--------|--------|
| 1 | Tạo lại sơ đồ pipeline/KB/router HD | 🔴 HIGH | Trung bình | Rất cao |
| 2 | Slide Before vs After | 🔴 HIGH | Thấp | Rất cao |
| 3 | Annotation trên screenshot demo | 🔴 HIGH | Thấp | Cao |
| 4 | Gộp slides xuống 22-24 | 🟡 MED | Trung bình | Cao |
| 5 | Biểu đồ cột so sánh thời gian | 🟡 MED | Thấp | Cao |
| 6 | Thay screenshot logging có data | 🟡 MED | Tuỳ | Trung bình |
| 7 | Giảm quote band | 🟢 LOW | Rất thấp | Thấp |
| 8 | Vary layout | 🟢 LOW | Trung bình | Trung bình |
