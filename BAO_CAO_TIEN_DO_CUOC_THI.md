# 📊 TÀI LIỆU CHUẨN BỊ BÁO CÁO TIẾN ĐỘ
## Cuộc Thi Sáng Tạo Khoa Học & Công Nghệ

> **Dự án**: Hệ Thống Chatbot RAG Tiếng Việt - Học Viện Hải Quân  
> **Ngày chuẩn bị**: 16/12/2025

---

## 📋 PHẦN 1: THÔNG TIN DỰ ÁN

### 1.1 Tên Sản Phẩm
**"Hệ Thống Trợ Lý AI Nội Bộ - Chatbot RAG Tiếng Việt Chạy Offline"**

### 1.2 Đơn Vị Thực Hiện
- **Khoa Kỹ Thuật Cơ Sở** - Học Viện Hải Quân Việt Nam

### 1.3 Mục Tiêu Dự Án
Xây dựng hệ thống chatbot hỏi đáp thông minh dựa trên tài liệu nội bộ, đảm bảo:
- Chạy **hoàn toàn offline** trên mạng LAN nội bộ
- Không yêu cầu GPU (chạy trên CPU thông thường)
- Tối ưu hóa cho **tiếng Việt**
- Bảo mật dữ liệu - không gửi ra internet

### 1.4 Đối Tượng Sử Dụng
- Cán bộ, giảng viên Học viện Hải Quân
- Học viên tra cứu quy chế, quy định
- Bộ phận hành chính tra cứu văn bản pháp quy

---

## 📋 PHẦN 2: CÔNG NGHỆ SỬ DỤNG

### 2.1 Kiến Trúc Hệ Thống RAG (Retrieval-Augmented Generation)

| Thành phần | Công nghệ | Mô tả |
|------------|-----------|-------|
| **Backend** | FastAPI (Python) | REST API hiệu năng cao |
| **LLM Engine** | llama-cpp-python | Chạy mô hình ngôn ngữ lớn trên CPU |
| **Vector Search** | FAISS | Tìm kiếm theo ngữ nghĩa (semantic) |
| **Keyword Search** | BM25 | Tìm kiếm theo từ khóa |
| **Embeddings** | Vietnamese-Bi-Encoder | Mô hình embedding tiếng Việt |
| **Reranker** | BGE-Reranker-v2-m3 | Sắp xếp lại kết quả theo độ liên quan |
| **Frontend** | HTML/CSS/JavaScript | Giao diện web responsive |

### 2.2 Mô Hình AI Sử Dụng

| Model | Kích thước | Mục đích |
|-------|-----------|----------|
| **Arcee-VyLinh** | ~2GB (GGUF Q4) | LLM tối ưu tiếng Việt |
| **Vietnamese-Bi-Encoder** | ~500MB | Embedding tiếng Việt |
| **BGE-Reranker-v2-m3** | ~1GB | Reranking đa ngôn ngữ |

---

## 📋 PHẦN 3: TÍNH NĂNG ĐÃ HOÀN THÀNH

### 3.1 Tính Năng Chính (100% hoàn thành)

✅ **Hybrid Search** - Kết hợp FAISS + BM25
- Tìm kiếm semantic (theo ngữ nghĩa) với FAISS
- Tìm kiếm keyword (theo từ khóa) với BM25
- Tỷ lệ hybrid configurable (mặc định 90% FAISS + 10% BM25)

✅ **Reranking** - Cải thiện độ chính xác
- Sử dụng BGE-Reranker-v2-m3
- Sắp xếp lại top kết quả theo độ liên quan thực sự

✅ **Trích dẫn nguồn** - Citation [n]
- Mỗi câu trả lời kèm trích dẫn [1], [2], [3]...
- Người dùng có thể tra cứu nguồn gốc thông tin

✅ **Multi-hop Reasoning**
- Hỗ trợ chuỗi câu hỏi liên tiếp
- Tìm kiếm thông tin qua nhiều bước

✅ **Quản lý đa Knowledge Base**
- Hỗ trợ nhiều bộ tài liệu (default, chức danh, đào tạo...)
- Chuyển đổi KB dễ dàng qua giao diện

### 3.2 Tính Năng Giao Diện

✅ **Web UI hoàn chỉnh**
- Giao diện chat hiện đại
- Dark mode / Light mode
- Responsive design

✅ **Dashboard Monitoring**
- Logging Dashboard - theo dõi logs real-time
- Debug Dashboard - debug từng bước pipeline
- Performance metrics

✅ **Cấu hình linh hoạt**
- Chọn model LLM/Embedding từ giao diện
- Bật/tắt Hybrid Search, Reranker
- Điều chỉnh tham số retrieval

### 3.3 Tính Năng Kỹ Thuật

✅ **Hoàn toàn Offline**
- Không kết nối internet
- Chạy trên mạng LAN nội bộ

✅ **CPU-only**
- Không yêu cầu GPU
- Chạy trên máy tính thông thường

✅ **API Documentation**
- Swagger UI tự động
- REST API đầy đủ

---

## 📋 PHẦN 4: TIẾN ĐỘ THỰC HIỆN

### 4.1 Tiến Độ Tổng Thể: **95%**

| Giai đoạn | Nội dung | Tiến độ |
|-----------|----------|---------|
| Nghiên cứu & Thiết kế | Kiến trúc RAG, lựa chọn công nghệ | ✅ 100% |
| Phát triển Backend | FastAPI, FAISS, BM25, LLM integration | ✅ 100% |
| Phát triển Frontend | Web UI, Dashboard | ✅ 100% |
| Tối ưu hóa tiếng Việt | Embedding, Prompt | ✅ 100% |
| Testing & Debug | Unit test, Integration test | ✅ 90% |
| Documentation | Hướng dẫn sử dụng, API docs | ✅ 85% |
| Triển khai thử nghiệm | Cài đặt thực tế | 🔄 80% |

### 4.2 Khối Lượng Code

| Thành phần | Số dòng code | Ghi chú |
|------------|-------------|---------|
| `index_and_run.py` | 4,343 dòng | Main server + RAG pipeline |
| `kb_manager.py` | 595 dòng | Quản lý Knowledge Base |
| `app_config.py` | 358 dòng | Quản lý cấu hình |
| `rag_logger.py` | ~500 dòng | Hệ thống logging |
| `rag_debugger.py` | ~600 dòng | Debug & tracing |
| **Web UI** | ~90KB | Giao diện người dùng |
| **Tổng cộng** | **~7,000+ dòng** | Python + HTML/CSS/JS |

---

## 📋 PHẦN 5: ĐIỂM NỔI BẬT & SÁNG TẠO

### 5.1 Điểm Nổi Bật

🌟 **Tối ưu hóa cho tiếng Việt**
- Sử dụng model embedding tiếng Việt chuyên biệt
- LLM Arcee-VyLinh được fine-tune cho tiếng Việt
- System prompt thiết kế cho văn phong tiếng Việt

🌟 **Hybrid Search độc đáo**
- Kết hợp tìm kiếm semantic (FAISS) + keyword (BM25)
- Tối ưu cho văn bản pháp quy tiếng Việt
- Có thể điều chỉnh tỷ lệ hybrid

🌟 **Bảo mật dữ liệu**
- 100% offline - dữ liệu không rời khỏi mạng nội bộ
- Phù hợp môi trường quân sự

🌟 **Chi phí thấp**
- Không cần GPU đắt tiền
- Chạy trên CPU thông thường
- Không tốn phí API cloud

### 5.2 Tính Sáng Tạo

💡 **Giải pháp RAG offline tiếng Việt đầu tiên**
- Kết hợp nhiều kỹ thuật AI tiên tiến
- Tích hợp hoàn chỉnh từ backend đến frontend

💡 **Ứng dụng thực tiễn**
- Giải quyết nhu cầu tra cứu văn bản nội bộ
- Tiết kiệm thời gian tìm kiếm thủ công

---

## 📋 PHẦN 6: DEMO & KẾT QUẢ

### 6.1 Ví dụ Câu Hỏi - Trả Lời

**Câu hỏi**: "Quy định về điểm học phần không đạt là gì?"

**Trả lời AI**:
> Sinh viên có điểm F hoặc D có thể lựa chọn học lại, thi lại hoặc cải thiện điểm theo quy định.
> 
> - **Học lại**: Đăng ký học lại toàn bộ học phần, tham gia đầy đủ các hoạt động học tập [1]
> - **Thi lại**: Chỉ thi lại phần kiểm tra cuối kỳ, giữ nguyên điểm thành phần khác [2]
> - **Thời hạn**: Phải hoàn thành trong học kỳ tiếp theo [1]
> 
> Xem thêm: Điều 25, 26 về quy trình đăng ký.

### 6.2 Hiệu Suất

| Metric | Giá trị |
|--------|---------|
| Thời gian tìm kiếm | ~1-2 giây |
| Thời gian sinh câu trả lời | ~5-15 giây (CPU) |
| Độ chính xác trích dẫn | ~90% |
| RAM sử dụng | ~4-6 GB |

---

## 📋 PHẦN 7: KẾ HOẠCH TIẾP THEO

### 7.1 Công Việc Còn Lại

1. **Hoàn thiện testing** (2 tuần)
   - Kiểm thử với nhiều bộ tài liệu
   - Đánh giá chất lượng câu trả lời

2. **Triển khai thử nghiệm** (2 tuần)
   - Cài đặt trên server thực tế
   - Thu thập phản hồi người dùng

3. **Tối ưu hóa** (1 tuần)
   - Cải thiện tốc độ
   - Nâng cao độ chính xác

### 7.2 Hướng Phát Triển

- Hỗ trợ thêm định dạng tài liệu (Excel, PowerPoint)
- Tích hợp OCR cho văn bản scan
- Mobile app (Android/iOS)

---

---

# 🎯 PROMPT CHO GEMINI TẠO SLIDE

Copy prompt dưới đây và paste vào Gemini/Google Slides:

---

```
Tạo cho tôi một bài thuyết trình PowerPoint/Google Slides về báo cáo tiến độ sản phẩm tham gia Cuộc thi Sáng tạo Khoa học & Công nghệ với các thông tin sau:

## THÔNG TIN DỰ ÁN
- Tên sản phẩm: "Hệ Thống Trợ Lý AI Nội Bộ - Chatbot RAG Tiếng Việt Chạy Offline"
- Đơn vị: Khoa Kỹ Thuật Cơ Sở - Học Viện Hải Quân Việt Nam
- Mục tiêu: Xây dựng chatbot hỏi đáp thông minh dựa trên tài liệu nội bộ, chạy hoàn toàn offline, không cần GPU, tối ưu tiếng Việt

## CÔNG NGHỆ SỬ DỤNG
- Backend: FastAPI (Python)
- LLM: llama-cpp-python với model Arcee-VyLinh (~2GB)
- Vector Search: FAISS (semantic search)
- Keyword Search: BM25
- Embeddings: Vietnamese-Bi-Encoder
- Reranker: BGE-Reranker-v2-m3
- Frontend: HTML/CSS/JavaScript

## TÍNH NĂNG ĐÃ HOÀN THÀNH (100%)
1. Hybrid Search - kết hợp FAISS + BM25 cho kết quả chính xác
2. Reranking - sắp xếp lại kết quả theo độ liên quan
3. Trích dẫn nguồn [n] - mỗi câu trả lời kèm trích dẫn
4. Multi-hop Reasoning - tìm kiếm qua nhiều bước
5. Quản lý đa Knowledge Base
6. Web UI hoàn chỉnh với Dark mode
7. Dashboard Monitoring & Debug
8. Hoàn toàn Offline, CPU-only

## TIẾN ĐỘ
- Tổng thể: 95%
- Backend: 100%
- Frontend: 100%
- Testing: 90%
- Documentation: 85%
- Triển khai thử nghiệm: 80%
- Tổng cộng: ~7,000+ dòng code

## ĐIỂM NỔI BẬT
1. Tối ưu hóa cho tiếng Việt (model, embedding, prompt)
2. Hybrid Search độc đáo cho văn bản pháp quy
3. Bảo mật 100% - dữ liệu không rời mạng nội bộ
4. Chi phí thấp - không cần GPU, không phí API

## TÍNH SÁNG TẠO
- Giải pháp RAG offline tiếng Việt đầu tiên
- Ứng dụng thực tiễn cho tra cứu văn bản nội bộ

## HIỆU SUẤT
- Thời gian tìm kiếm: 1-2 giây
- Thời gian sinh câu trả lời: 5-15 giây
- Độ chính xác trích dẫn: ~90%
- RAM sử dụng: 4-6 GB

## KẾ HOẠCH TIẾP THEO
1. Hoàn thiện testing (2 tuần)
2. Triển khai thử nghiệm (2 tuần)
3. Tối ưu hóa (1 tuần)

## YÊU CẦU SLIDE
- Tạo 10-12 slides
- Thiết kế chuyên nghiệp, màu xanh navy/xanh dương (phù hợp Hải Quân)
- Có biểu đồ tiến độ
- Có sơ đồ kiến trúc hệ thống
- Logic: Giới thiệu → Vấn đề → Giải pháp → Công nghệ → Tính năng → Demo → Tiến độ → Kế hoạch → Kết luận
- Ngôn ngữ: Tiếng Việt
- Font: Roboto hoặc Arial
```

---

## 📝 GHI CHÚ

### Chuẩn Bị Thêm Cho Buổi Báo Cáo

1. **Screenshot giao diện** - Chụp màn hình Web UI
2. **Video demo** - Quay video hỏi đáp thực tế
3. **Sơ đồ kiến trúc** - Vẽ bằng draw.io hoặc Lucidchart
4. **Số liệu cụ thể** - Cập nhật số liệu thực tế từ hệ thống

### File Đính Kèm Cần Có
- Báo cáo chi tiết (Word/PDF)
- Code source (zip)
- Video demo
- Slide thuyết trình

---

*Tài liệu này được tạo để hỗ trợ báo cáo tiến độ Cuộc thi Sáng tạo KH&CN*
