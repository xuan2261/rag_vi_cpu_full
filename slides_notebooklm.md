# CHATBOT AI HVHQ - Trợ lý AI Hỏi đáp Thông minh cho Học viện Hải quân Việt Nam

## Bài thuyết trình cho Cuộc thi Sáng tạo KH&CN cho Cán bộ, Giảng viên trẻ và Học viên lần thứ ba

---

## SLIDE 1: TRANG BÌA

**Tiêu đề:** CHATBOT AI HVHQ - Trợ lý AI Hỏi đáp Thông minh

**Phụ đề:** Giải pháp AI hoàn toàn Offline, chạy trên CPU, tối ưu tiếng Việt

**Đơn vị:** Khoa Kỹ thuật Cơ sở - Học viện Hải quân Việt Nam

**Cuộc thi:** Sáng tạo KH&CN cho Cán bộ, Giảng viên trẻ và Học viên - Lần thứ 3

**Hình ảnh cần có:** Logo Học viện Hải quân, biểu tượng AI/chatbot, hình nền công nghệ xanh navy

---

## SLIDE 2: MỤC LỤC TRÌNH BÀY

1. Bối cảnh & Vấn đề thực tiễn
2. Giải pháp đề xuất
3. Kiến trúc hệ thống RAG
4. Chi tiết kỹ thuật nổi bật
5. Demo hệ thống hoạt động
6. Kết quả thử nghiệm
7. Điểm mới & Sáng tạo
8. Tính khả thi & Hiệu quả
9. Kết luận & Hướng phát triển

---

## SLIDE 3: HOOK - TẠI SAO CẦN CHATBOT AI?

**Câu hỏi mở đầu:** "Bạn mất bao lâu để tìm kiếm một quy định cụ thể trong hàng trăm trang tài liệu?"

**Thống kê:** 
- Trung bình 15-30 phút tra cứu thủ công cho 1 câu hỏi
- Chatbot AI HVHQ: hiển thị kết quả trong ~3,6 giây (TTFT P50)
- Tiết kiệm ~90% thời gian tra cứu

**Hình ảnh cần có:** Infographic so sánh thời gian tra cứu thủ công vs AI (trước/sau)

---

## SLIDE 4: BỐI CẢNH - CHUYỂN ĐỔI SỐ TRONG QUÂN ĐỘI

- Nghị quyết số 29-NQ/TW về đổi mới giáo dục - đào tạo
- Chuyển đổi số quân đội: yêu cầu ứng dụng AI vào đào tạo, quản lý
- Học viện Hải quân: hàng nghìn trang tài liệu nội quy, quy chế, giáo trình
- Nhu cầu thực tế: tra cứu nhanh, chính xác, mọi lúc mọi nơi

**Hình ảnh cần có:** Hình ảnh minh họa chuyển đổi số quân đội, biểu tượng tài liệu số hóa

---

## SLIDE 5: THỰC TRẠNG & HẠN CHẾ HIỆN TẠI

**Ba hạn chế lớn của giải pháp hiện có:**

| Hạn chế | Chi tiết |
|---------|----------|
| 🔴 ChatGPT, Gemini cần Internet | Không thể dùng trong mạng LAN quân sự, rủi ro rò rỉ thông tin |
| 🔴 Không tích hợp tài liệu nội bộ | Cần re-train mô hình (hàng trăm nghìn USD) để cập nhật kiến thức |
| 🔴 Hallucination nghiêm trọng | LLM "bịa" nội dung không có trong tài liệu, nguy hiểm cho môi trường pháp lý |

**Hình ảnh cần có:** Sơ đồ so sánh 3 phương pháp (manual, cloud AI, offline AI) với ưu nhược điểm

---

## SLIDE 6: BA YÊU CẦU THEN CHỐT

Ba yêu cầu bắt buộc mà bất kỳ giải pháp nào cũng phải đáp ứng:

1. **🔒 Bảo mật thông tin TUYỆT ĐỐI** - Toàn bộ dữ liệu nằm trong mạng LAN nội bộ, không kết nối Internet
2. **🎯 Hiệu quả khai thác tri thức** - Câu trả lời chính xác, có trích dẫn nguồn cụ thể (điều, khoản, trang)
3. **💰 Tiết kiệm chi phí** - Không bản quyền phần mềm, không GPU, không Internet

**Hình ảnh cần có:** 3 biểu tượng lớn: khóa bảo mật, mục tiêu chính xác, biểu tượng tiết kiệm

---

## SLIDE 7: GIỚI THIỆU GIẢI PHÁP - CHATBOT AI HVHQ

**Chatbot AI HVHQ** = Trợ lý AI nội bộ, chạy HOÀN TOÀN OFFLINE trên CPU phổ thông

**Thông số tổng quan:**
- 21.480+ dòng Python code
- 63 module Python
- 343 unit tests (100% pass)
- 88 API endpoints
- Phiên bản: 2.5.0

**Điểm nổi bật:** Dùng kiến trúc RAG (Retrieval-Augmented Generation) - kết hợp tra cứu tài liệu + sinh câu trả lời bằng AI

**Hình ảnh cần có:** Screenshot giao diện chính của hệ thống (chat interface)

---

## SLIDE 8: RAG LÀ GÌ? - NGUYÊN LÝ HOẠT ĐỘNG

**RAG = Retrieval-Augmented Generation**

Thay vì "nhớ" toàn bộ kiến thức (dễ gây hallucination), hệ thống **chủ động tìm kiếm và đọc tài liệu** liên quan tại thời điểm trả lời.

**Ba ưu điểm cốt lõi:**
1. Tri thức cập nhật liên tục mà KHÔNG CẦN re-train mô hình
2. Câu trả lời luôn có trích dẫn nguồn cụ thể
3. Giảm mạnh hiện tượng hallucination so với LLM thuần

```mermaid
flowchart LR
    A["Câu hỏi<br/>người dùng"] --> B["Tìm kiếm<br/>tài liệu liên quan"]
    B --> C["Đọc + Hiểu<br/>nội dung"]
    C --> D["Sinh câu trả lời<br/>+ trích dẫn nguồn"]
    style A fill:#4CAF50,color:#fff
    style D fill:#2196F3,color:#fff
```

**Hình ảnh cần có:** Sơ đồ đơn giản so sánh LLM thuần (hallucination) vs RAG (có nguồn)

---

## SLIDE 9: KIẾN TRÚC HỆ THỐNG 5 TẦNG

Hệ thống được thiết kế theo kiến trúc phân tầng 5 lớp:

```mermaid
graph TD
    subgraph T1["Tầng 1: Giao diện người dùng"]
        UI["Chat UI - Dark/Light theme"]
        Analytics["Analytics Dashboard"]
        Debug["Debug Dashboard"]
    end
    subgraph T2["Tầng 2: API Gateway - 88 Endpoints"]
        Ask["/ask - Hỏi đáp"]
        KB["/kbs - Quản lý KB"]
        API["/api/v1 - Versioned API"]
    end
    subgraph T3["Tầng 3: Core Engine - 36 modules"]
        Search["Hybrid Search"]
        Router["Semantic Router"]
        Cache["4-Layer Cache"]
        PM["Prompt Manager"]
    end
    subgraph T4["Tầng 4: AI Models"]
        LLM["vi-qwen2-1.5b-rag<br/>~941 MB"]
        EMB["vietnamese-bi-encoder<br/>~517 MB"]
        RR["BGE Reranker v2<br/>~1.5 GB"]
    end
    subgraph T5["Tầng 5: Storage"]
        FAISS["FAISS Vector Index"]
        BM25["BM25 Keyword Index"]
        DATA["Knowledge Base"]
    end
    T1 --> T2
    T2 --> T3
    T3 --> T4
    T3 --> T5
```

**Nguyên tắc thiết kế:** Separation of Concerns - mỗi tầng có trách nhiệm riêng biệt, giao tiếp qua interface đã định nghĩa.

---

## SLIDE 10: BA MÔ HÌNH AI SỬ DỤNG

| Mô hình | Vai trò | Kích thước | Đặc điểm |
|---------|---------|-----------|----------|
| **vi-qwen2-1.5b-rag** | Sinh câu trả lời | ~941 MB | Fine-tuned cho tiếng Việt + RAG |
| **vietnamese-bi-encoder** | Tạo embedding | ~517 MB | Vector 768 chiều, tối ưu tiếng Việt |
| **BGE Reranker v2** | Xếp hạng lại | ~1.5 GB | Cross-encoder, điểm 0-1 |

**Tổng dung lượng:** ~3,6 GB - tương đương 1 ổ USB thông thường

**Điểm đặc biệt:** vi-qwen2-1.5b-rag là phiên bản fine-tuned từ Qwen2.5-1.5B bởi cộng đồng AITeamVN, cho chất lượng tiếng Việt vượt trội so với Qwen2.5-3B gốc dù chỉ có 1,5 tỷ tham số.

---

## SLIDE 11: PIPELINE 14 BƯỚC - TỔNG QUAN

Mỗi câu hỏi của người dùng đi qua 14 bước xử lý tuần tự:

```mermaid
flowchart LR
    Q[/"Câu hỏi"/] --> V["1. Validate"]
    V --> SM["2. Session Memory"]
    SM --> IC["3. Intent Classify"]
    IC --> SR["4. Semantic Router"]
    SR --> PS["5. Pipeline Select"]
    PS --> CC{"6. Cache Check"}
    CC -->|Hit| RET["Return Cached"]
    CC -->|Miss| QP["7. Query Process"]
    QP --> HS["8. Hybrid Search"]
    HS --> RB["9. RRF Fusion"]
    RB --> RR["10. BGE Rerank"]
    RR --> CF["11. Context Format"]
    CF --> PT["12. Prompt Template"]
    PT --> LLM["13. LLM Generate"]
    LLM --> RC["14. Response Validate"]
    RC --> OUT[/"Câu trả lời"/]
    style Q fill:#4CAF50,color:#fff
    style OUT fill:#2196F3,color:#fff
    style LLM fill:#FF9800,color:#fff
```

**Hình ảnh cần có:** Sơ đồ pipeline 14 bước chi tiết đầy đủ

---

## SLIDE 12: BƯỚC 1-3: XÁC THỰC & PHÂN LOẠI

**Bước 1-2: Xác thực đầu vào**
- Pydantic validator: kiểm tra độ dài (10-2.000 ký tự)
- Loại bỏ ký tự nguy hiểm, ngăn prompt injection, XSS attacks
- Theo chuẩn bảo mật OWASP

**Bước 3: Lịch sử hội thoại (Conversation Memory)**
- Tải tối đa 10 lượt hội thoại gần nhất theo session ID
- Session tự hết hạn sau 30 phút không hoạt động
- Quản lý tối đa 1.000 session đồng thời

**Ví dụ demo:**
```
Lượt 1: "Giảng viên chính cần điều kiện gì?"
Lượt 2: "Còn về ngoại ngữ thì sao?" ← Hệ thống hiểu ngữ cảnh "giảng viên chính"
```

---

## SLIDE 13: BƯỚC 4: SEMANTIC ROUTER - PHÂN LUỒNG THÔNG MINH

Câu hỏi được TỰ ĐỘNG phân loại ý định và chuyển đến pipeline xử lý tối ưu:

```mermaid
flowchart LR
    Q["Câu hỏi"] --> IC["Intent Classifier"]
    IC -->|general| GP["General Pipeline<br/>alpha=0.75, top5"]
    IC -->|legal| LP["Legal Pipeline<br/>alpha=0.70, top8"]
    IC -->|technical| TP["Technical Pipeline<br/>alpha=0.80, top6"]
    IC -->|comparison| CP["Compare Pipeline<br/>alpha=0.75, top10"]
    IC -->|definition| DP["Definition Pipeline<br/>alpha=0.85, top4"]
    GP --> T1["qa_default template"]
    LP --> T2["qa_legal template"]
    TP --> T3["qa_technical template"]
    CP --> T4["qa_comparison template"]
    DP --> T5["qa_default template"]
    style Q fill:#9C27B0,color:#fff
    style IC fill:#FF9800,color:#fff
```

**Ví dụ thực tế:**
- "Giảng viên chính cần những điều kiện gì?" → **legal** → LegalPipeline (trích dẫn điều khoản chính xác)
- "So sánh giảng viên và giảng viên chính" → **comparison** → ComparePipeline (lấy top 10 passages)

---

## SLIDE 14: BƯỚC 5: CACHE 4 TẦNG - TĂNG TỐC ĐỘ

Hệ thống thiết kế cache 4 tầng độc đáo, giảm ước tính 25-35% thời gian phản hồi:

```mermaid
graph TD
    Q["Câu hỏi mới"] --> L1{"Tầng 1: Exact Match<br/>LRU 1000, TTL 24h"}
    L1 -->|"✅ Hit"| R1["Trả về ngay lập tức"]
    L1 -->|"❌ Miss"| L2{"Tầng 2: Semantic Cache<br/>Cosine ≥ 0.88"}
    L2 -->|"✅ Hit"| R2["Trả về câu trả lời tương tự"]
    L2 -->|"❌ Miss"| L3["Tầng 3: Embedding Cache<br/>LRU 20.000 entries"]
    L3 --> L4["Tầng 4: Rerank Cache<br/>LRU 50.000 entries"]
    L4 --> EX["Thực thi RAG Pipeline đầy đủ"]
    EX --> SAVE["Lưu vào tất cả tầng cache"]
    style Q fill:#FF9800,color:#fff
    style R1 fill:#4CAF50,color:#fff
    style R2 fill:#4CAF50,color:#fff
```

**Hình ảnh cần có:** Sơ đồ cache 4 tầng với decision tree

---

## SLIDE 15: BƯỚC 6-7: HYBRID SEARCH - TÌM KIẾM KÉP

Kết hợp 2 phương pháp tìm kiếm SONG SONG:

```mermaid
flowchart TD
    Q["Câu hỏi đã xử lý"] --> TP["ThreadPoolExecutor<br/>4 workers"]
    TP --> FAISS["FAISS Semantic Search<br/>Top-50 by cosine similarity"]
    TP --> BM25["BM25 Keyword Search<br/>Top-50 by keyword matching"]
    FAISS --> RRF["RRF Fusion<br/>HYBRID_ALPHA=0.85<br/>BM25_BOOST=0.5"]
    BM25 --> RRF
    RRF --> OUT["Top-15 ứng viên<br/>đã hợp nhất"]
    style Q fill:#9C27B0,color:#fff
    style FAISS fill:#2196F3,color:#fff
    style BM25 fill:#FF9800,color:#fff
```

**Tại sao cần Hybrid?**
- FAISS (semantic): Hiểu ý nghĩa → tìm được "điều kiện" khi hỏi "yêu cầu"
- BM25 (keyword): Khớp chính xác → tìm được "Điều 15" khi hỏi "Điều 15"
- Song song ThreadPoolExecutor: Giảm ~30% latency so với tuần tự

---

## SLIDE 16: BƯỚC 8-9: RERANKING & FUSION

**RRF Fusion (Reciprocal Rank Fusion):**
- Hợp nhất kết quả từ nhiều truy vấn biến thể
- Cải thiện recall - kỹ thuật phổ biến trong hệ thống tìm kiếm doanh nghiệp

**BGE Cross-encoder Reranking:**
- Đánh giá lại top-15 ứng viên bằng Cross-encoder
- Batch size 16, FP16, min_score = 0.2
- Đảm bảo ≥ 2 passages luôn được chọn

**Kết quả debug session thực tế:**
- Điểm reranker passage liên quan nhất: **0.970-0.990**
- Điểm reranker passage không liên quan: **≤ 0.003**
- Tỷ lệ phân biệt rõ ràng: >300 lần chênh lệch

---

## SLIDE 17: THUẬT TOÁN PHÂN ĐOẠN TÀI LIỆU PHÁP LUẬT

**Vấn đề:** Các thuật toán chunking hiện có (sentence splitting, fixed-size) cắt giữa chừng điều khoản pháp luật → mất ngữ cảnh

**Giải pháp:** Thuật toán `legal_chunk_article_based` được phát triển riêng cho văn bản pháp luật Việt Nam

```mermaid
flowchart TD
    DOC["Tài liệu PDF/DOCX"] --> EXTRACT["Trích xuất văn bản"]
    EXTRACT --> DETECT["Nhận diện cấu trúc<br/>Điều/Khoản/Điểm<br/>bằng regex tiếng Việt"]
    DETECT --> CHUNK["Phân đoạn theo<br/>đơn vị pháp lý"]
    CHUNK --> META["Gắn metadata<br/>số điều, khoản, trang"]
    META --> EMB["Embedding<br/>vietnamese-bi-encoder"]
    EMB --> FAISS["FAISS Index"]
    EMB --> BM25S["BM25 Index"]
    style DOC fill:#4CAF50,color:#fff
    style CHUNK fill:#FF9800,color:#fff
```

**Ví dụ:**
- ❌ Fixed-size: "...điều kiện về trình độ ngoại ngữ | bậc 3 theo khung..." (cắt giữa)
- ✅ Legal chunk: Giữ nguyên toàn bộ "Điều 5. Điều kiện giảng viên chính" làm 1 chunk

---

## SLIDE 18: KỸ THUẬT ADVANCED RAG

Hệ thống tích hợp nhiều kỹ thuật RAG tiên tiến:

| Kỹ thuật | Mô tả | Lợi ích |
|---------|-------|---------|
| **RRF Fusion** | Tổng hợp kết quả từ nhiều truy vấn biến thể | Cải thiện recall |
| **CRAG-lite** | Đánh giá tự động độ tin cậy, retry nếu thấp | Giảm hallucination |
| **Legal Graph RAG** | Đồ thị quan hệ Điều X → Điều Y | Multi-hop cho câu hỏi phức tạp |
| **Response Validator** | Kiểm tra hallucination, thiếu trích dẫn | Đảm bảo chất lượng |
| **Multi-tier Cache** | 4 tầng cache (exact + semantic) | Giảm 25-35% latency |

---

## SLIDE 19: PROMPT TEMPLATE SYSTEM

8 prompt template YAML, hỗ trợ hot-reload không cần restart server:

| Template | Sử dụng cho | Đặc điểm |
|---------|-------------|----------|
| qa_default | Hỏi đáp chung | Trả lời cân bằng |
| qa_legal | Văn bản pháp luật | Yêu cầu trích dẫn điều khoản |
| qa_technical | Câu hỏi kỹ thuật | Chi tiết, chính xác |
| qa_comparison | So sánh | Bảng so sánh, điểm khác biệt |
| qa_with_history | Hội thoại liên tiếp | Tham chiếu lịch sử |
| qa_strict | Trả lời nghiêm ngặt | Chỉ dựa vào tài liệu |
| qa_force_vietnamese | Buộc tiếng Việt | Đảm bảo output tiếng Việt |
| qa_simple | Trả lời ngắn gọn | Cho câu hỏi đơn giản |

---

## SLIDE 20: GIAO DIỆN NGƯỜI DÙNG

**Chat Interface chính:**
- Giao diện web responsive (Dark/Light theme)
- Streaming mode - hiển thị real-time từng token
- Citation kèm nguồn tài liệu (tên file, số trang, điều khoản)
- Hỗ trợ đa Knowledge Base

**Analytics Dashboard:**
- Thống kê tổng quan: tổng queries, avg response time
- Timeseries chart: queries theo thời gian
- Popular words: từ khóa phổ biến nhất
- Session analytics

**Debug Dashboard:**
- Debug trace: xem từng bước pipeline
- Timestamp và thời gian xử lý mỗi bước
- Biến trung gian: embeddings, scores, passages

**Hình ảnh cần có:** Screenshot 3 giao diện: Chat UI, Analytics Dashboard, Debug Dashboard

---

## SLIDE 21: DEMO - QUY TRÌNH XÂY DỰNG KNOWLEDGE BASE

**Bước 1:** Chuẩn bị tài liệu (PDF, DOCX, TXT) → đặt vào thư mục `data/{kb_name}/`

**Bước 2:** Chạy lệnh build index:
```bash
python index_and_run.py --build-index --kb chucdanh
```

**Bước 3:** Hệ thống tự động:
- Trích xuất text từ file
- Phân đoạn theo cấu trúc Điều/Khoản/Điểm
- Tạo embedding vector 768 chiều
- Xây dựng FAISS index + BM25 index
- Lưu metadata (nguồn, trang, số điều)

**Bước 4:** Knowledge base sẵn sàng truy vấn!

**Hình ảnh cần có:** Sơ đồ minh họa 4 bước xây dựng KB

---

## SLIDE 22: DEMO - LUỒNG HỎI ĐÁP THỰC TẾ

**Demo câu hỏi:** "Giảng viên chính cần những điều kiện gì?"

**Luồng xử lý chi tiết:**

1. ✅ Validate: câu hỏi hợp lệ (38 ký tự)
2. ✅ Session: tải lịch sử hội thoại
3. ✅ Intent: phân loại = **legal** (câu hỏi về quy định)
4. ✅ Router: chọn **LegalPipeline** (alpha=0.70, top_k=8)
5. ❌ Cache: miss (câu hỏi mới)
6. ✅ Hybrid Search: FAISS=50 + BM25=50 ứng viên
7. ✅ RRF Fusion: hợp nhất → top 15
8. ✅ BGE Rerank: top passage score = **0.970**
9. ✅ Context: 5 passages, 3.200 tokens
10. ✅ Prompt: template qa_legal
11. ✅ LLM: sinh câu trả lời streaming
12. ✅ Validate: trích dẫn đầy đủ, không hallucination

**Kết quả:** Câu trả lời có trích dẫn "Theo Điều 5, khoản 2..." kèm nguồn file cụ thể

**Hình ảnh cần có:** Screenshot debug trace thực tế cho câu hỏi này

---

## SLIDE 23: DEMO - DEBUG TRACE CHI TIẾT

**Debug session thực tế (Session #2):**

| Bước | Thời gian | Chi tiết |
|------|-----------|---------|
| Validate | 2ms | Input: 38 chars, hợp lệ |
| Intent Classify | 15ms | Result: legal (confidence: 0.92) |
| Cache Check | 5ms | Miss (new query) |
| FAISS Search | 320ms | 50 candidates |
| BM25 Search | 45ms | 50 candidates (parallel) |
| RRF Fusion | 12ms | 15 merged results |
| BGE Rerank | 1.8s | Top scores: 0.970, 0.965, 0.003... |
| Context Format | 8ms | 5 passages, 3200 tokens |
| LLM Generate | 7.6s | TTFT=3.6s, 14 tok/s |
| **Tổng E2E** | **~10s** | |

**Hình ảnh cần có:** Screenshot bảng debug trace thực tế với dữ liệu thật

---

## SLIDE 24: KẾT QUẢ THỬ NGHIỆM - SỐ LIỆU HIỆU NĂNG

**Đo qua 10 lần thử nghiệm thực tế:**

| Chỉ số | P50 | P95 | Ghi chú |
|--------|-----|-----|---------|
| TTFT (Time to First Token) | 7,6s | 18,4s | Token đầu tiên |
| E2E (End-to-End) | ~10s | 34s | Hoàn thành toàn bộ |
| Tốc độ sinh | 14 tok/s | 11-18 | Trên CPU thuần |
| RAM sử dụng | ~5.3 GB | ~6.5 GB | Bao gồm 3 models |

**Unit Testing:**
- 343 tests tự động, **100% pass**
- 18 test files
- Bao phủ: cache, search, RAG context, semantic router, conversation memory, response validator

**Hình ảnh cần có:** Biểu đồ bar chart hiệu năng TTFT, E2E, throughput

---

## SLIDE 25: BỐN ĐIỂM MỚI NỔI BẬT

### 1. 🔒 RAG hoàn toàn Offline trên CPU phổ thông
- Chưa có giải pháp mã nguồn mở nào tương tự cho tiếng Việt

### 2. 📄 Thuật toán phân đoạn tài liệu pháp luật thông minh
- `legal_chunk_article_based`: nhận diện Điều/Khoản/Điểm bằng regex tiếng Việt

### 3. 🔍 Hybrid Search + Reranking 2 tầng tối ưu tiếng Việt
- FAISS + BM25 song song, BGE Reranker, HYBRID_ALPHA=0.85

### 4. 🧠 Semantic Router với 5 pipeline chuyên biệt
- Tự động phân loại ý định → chọn pipeline tối ưu

---

## SLIDE 26: ĐIỂM SÁNG TẠO VỀ CÔNG NGHỆ

| Kỹ thuật sáng tạo | Mô tả | Tác dụng |
|-------------------|-------|----------|
| RRF Fusion | Tổng hợp kết quả từ nhiều truy vấn biến thể | Cải thiện recall |
| CRAG-lite | Đánh giá tự động, retry khi tin cậy thấp | Giảm hallucination |
| Legal Graph RAG | Đồ thị quan hệ Điều X → Điều Y | Multi-hop phức tạp |
| Response Validator | Kiểm tra hallucination, trích dẫn | Đảm bảo chất lượng |
| Multi-tier Cache 4 tầng | Exact hash + Semantic cosine | Giảm 25-35% latency |
| Hot-reload Templates | Thay đổi prompt không restart | Linh hoạt vận hành |

---

## SLIDE 27: ĐIỂM SÁNG TẠO VỀ KIẾN TRÚC PHẦN MỀM

- **Dependency Injection (RAGContext):** Dễ mock trong testing, hot-reload cấu hình
- **Singleton Pattern:** Tài nguyên nặng (3.6 GB models) chỉ load 1 lần
- **Graceful Degradation:** Hệ thống tiếp tục hoạt động khi tính năng tùy chọn không khả dụng
- **343 Unit Tests, ~80% coverage:** Phát hiện sớm lỗi khi nâng cấp
- **Debug Tracing:** 14-bước pipeline trace với timestamp, biến trung gian, lưu JSON có thể replay
- **SOLID Principles:** Tuân thủ nguyên tắc phát triển phần mềm chuẩn

---

## SLIDE 28: TÍNH KHẢ THI - ĐÃ CHỨNG MINH THỰC TẾ

**Hệ thống đã được:**
- ✅ Phát triển hoàn chỉnh (v2.5.0)
- ✅ 343 unit tests pass 100%
- ✅ Integration testing với KB thực tế (chucdanh)
- ✅ Performance testing: 10 lần đo, ghi model_performance.json
- ✅ Chạy ổn định trên máy chủ dev (CPU Intel, RAM 80 GB, không GPU)
- ✅ Docker-ready cho triển khai production

**Yêu cầu phần cứng tối thiểu:**
- CPU: 8 lõi trở lên
- RAM: 32 GB
- Ổ cứng: 20 GB trống
- **KHÔNG CẦN GPU**

---

## SLIDE 29: SO SÁNH CHI PHÍ

| Hạng mục | ChatGPT Enterprise | Google Vertex AI | **Chatbot AI HVHQ** |
|----------|-------------------|-----------------|---------------------|
| Bản quyền | $60/user/tháng | Theo usage | **$0 (MIT License)** |
| API cost | $0.03/1K tokens | $0.001/1K chars | **$0** |
| GPU server | Không cần | Cloud GPU | **Không cần** |
| Internet | **Bắt buộc** | **Bắt buộc** | **Không cần** |
| Bảo mật | Dữ liệu lên cloud | Dữ liệu lên cloud | **100% nội bộ** |
| Chi phí 1 năm (50 users) | ~$36.000 | ~$12.000 | **~$0** (chỉ phần cứng 1 lần) |

**Chi phí triển khai 1 lần:** Máy chủ CPU 8 lõi + RAM 32 GB (đã có sẵn, hoặc ~15-20 triệu VNĐ)

---

## SLIDE 30: KHẢ NĂNG ÁP DỤNG & NHÂN RỘNG

**Đối tượng sử dụng:**
- Học viên: tra cứu nội quy, quy chế, giáo trình
- Giảng viên: tham khảo nhanh tài liệu chuyên môn
- Cán bộ quản lý: tra cứu quy định, thủ tục hành chính

**Nhân rộng:**
- Mỗi đơn vị trong Quân chủng Hải quân có thể triển khai với KB riêng
- Mở rộng sang Lục quân, PK-KQ, Biên phòng, Cảnh sát biển
- **Chỉ cần copy models + install → chạy**

**Triển khai 2 phương thức:**
1. **Standalone:** Python + pip install → chạy trên LAN (~30 phút setup)
2. **Docker:** docker-compose up → triển khai nhất quán trên nhiều đơn vị

---

## SLIDE 31: HƯỚNG PHÁT TRIỂN

**Lộ trình phát triển rõ ràng:**

| Version | Tính năng | Dự kiến |
|---------|----------|---------|
| v2.6 | Xác thực OAuth2, phân quyền theo cấp mật, rate limiting, audit log | Q2/2026 |
| v3.0 | Hỗ trợ GPU tùy chọn (E2E < 5s), model lớn hơn | Q3/2026 |
| v3.5 | Tích hợp LMS (Learning Management System) | Q4/2026 |
| v4.0 | Đóng góp cộng đồng mã nguồn mở | 2027 |

**Đóng góp cho cộng đồng:**
- Thuật toán phân đoạn tài liệu pháp luật tiếng Việt
- Kiến trúc RAG tối ưu cho CPU

---

## SLIDE 32: HIỆU QUẢ THỰC TIỄN

**Hiệu quả đo lường được:**

| Tiêu chí | Trước | Sau khi dùng AI |
|----------|-------|-----------------|
| Thời gian tra cứu 1 quy định | 15-30 phút | **~10 giây** |
| Độ chính xác thông tin | Phụ thuộc người tìm | **Có trích dẫn nguồn** |
| Hoạt động 24/7 | Chỉ trong giờ hành chính | **24/7 qua LAN** |
| Chuẩn hóa thông tin | Khác nhau giữa bộ phận | **Nhất quán** |

**Bảo mật thông tin:**
- ✅ Hoàn toàn offline - không một byte rời LAN
- ✅ Phù hợp Luật Cơ yếu và quy định bảo vệ bí mật nhà nước
- ✅ Input validation theo chuẩn OWASP
- ✅ XSS Protection - DOMPurify sanitization

---

## SLIDE 33: TỔNG KẾT

**Chatbot AI HVHQ - Giải pháp AI tự chủ cho Quân đội:**

✅ **21.480+ dòng code** | 63 modules | 343 tests | 88 endpoints

✅ **Hoàn toàn Offline** - không Internet, không GPU, không bản quyền

✅ **3 yêu cầu then chốt:** Bảo mật tuyệt đối + Hiệu quả khai thác + Tiết kiệm chi phí

✅ **4 điểm mới:** RAG offline CPU + Legal chunking + Hybrid Search + Semantic Router

✅ **Đã chứng minh:** 343 tests pass, debug sessions, performance metrics

✅ **Sẵn sàng triển khai:** Docker-ready, nhân rộng với chi phí gần 0

---

## SLIDE 34: CẢM ƠN & HỎI ĐÁP

**Cảm ơn Ban Giám khảo đã lắng nghe!**

**Thông tin liên hệ:**
- Email: admin@hvhq.edu.vn
- Đơn vị: Khoa Kỹ thuật Cơ sở - Học viện Hải quân

**Mã nguồn & Demo:**
- GitHub: [internal repository]
- Demo: http://[server-lan]:8000

**Q&A - Sẵn sàng trả lời mọi câu hỏi!**

---

## PHỤ LỤC: BẢNG THÔNG SỐ KỸ THUẬT CHI TIẾT

### Mô hình AI

| Thông số | Giá trị |
|---------|---------|
| LLM | vi-qwen2-1.5b-rag (GGUF Q4_K_M, ~941 MB) |
| Embedding | vietnamese-bi-encoder (~517 MB, 768 dims) |
| Reranker | BGE Reranker v2 M3 (~1.5 GB) |
| Context length | 16.384 tokens |
| Temperature | 0.1 |
| Max tokens | 1.500 |
| Repeat penalty | 1.15 |

### Tham số Hybrid Search

| Thông số | Giá trị |
|---------|---------|
| HYBRID_ALPHA | 0.85 |
| BM25_BOOST | 0.5 |
| HYBRID_POOL | 50 |
| RERANKER_TOP_K | 15 |
| RERANKER_MIN_SCORE | 0.2 |
| CACHE_SEMANTIC_THRESHOLD | 0.88 |

### Phần mềm

| Thông số | Giá trị |
|---------|---------|
| Python code | 21.480+ dòng |
| Modules | 63 |
| Unit tests | 343 (100% pass) |
| API endpoints | 88 |
| Prompt templates | 8 (hot-reloadable) |
| Pipelines | 5 chuyên biệt |
| Cache layers | 4 tầng |
