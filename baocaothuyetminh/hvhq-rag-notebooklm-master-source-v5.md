# Nguồn NotebookLM - HVHQ RAG Assistant v5

## Mục tiêu

Tạo bộ slide dự thi 40 slide, kết hợp mạch trình bày ngắn gọn với nội dung báo cáo kỹ thuật đầy đủ từ `create-hvhq-rag-competition-slides.js`. Bản v5 giữ ngôn ngữ trang trọng, tăng font chữ ở mức an toàn, tối ưu khoảng trống trên slide và đã nhúng speaker notes để hỗ trợ thuyết trình.

## Thông điệp cốt lõi

- AI nội bộ cho tri thức Học viện Hải quân.
- Hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.
- Sản phẩm phù hợp môi trường bảo mật, không phụ thuộc cloud.
- Có bằng chứng chạy thật: UI, API, Knowledge Base, debug trace, monitoring, tests.
- Trình bày trung thực: nhấn vào phù hợp, khả thi, kiểm chứng; không phóng đại năng lực model.

## Cấu trúc deck v5 - 40 slide

### Main deck 30 slide

1. Cover: AI nội bộ, offline, citation, CPU-only.
2. Tóm tắt giá trị đề tài: An toàn, Tin cậy, Khả thi.
3. Nội dung báo cáo.
4. Bài toán thực tế: tri thức có sẵn nhưng khó khai thác.
5. Trước và sau khi áp dụng hệ thống.
6. Định vị sản phẩm trong môi trường nội bộ bảo mật.
7. Tổng quan giải pháp: UI, Knowledge Base, LLM local, citation.
8. Đối tượng sử dụng và phạm vi áp dụng.
9. Ba giá trị cốt lõi.
10. Mô hình áp dụng theo Knowledge Base.
11. Quy trình người dùng.
12. Kịch bản minh họa 6 bước.
13. Minh chứng giao diện có callout.
14. Chuỗi bằng chứng và debug trace.
15. Kiến trúc hệ thống 5 lớp.
16. RAG giải thích dễ hiểu.
17. RAG pipeline.
18. Knowledge Base pipeline.
19. Chuỗi năng lực tích hợp.
20. Ranh giới bảo mật LAN/offline.
21. Hiệu quả kinh tế.
22. Mức độ đáp ứng các tiêu chí đánh giá.
23. Kế hoạch thử nghiệm.
24. Ma trận rủi ro.
25. API và triển khai.
26. Monitoring/logging.
27. Minh chứng hiệu năng.
28. Khả năng mở rộng/Multi-KB.
29. Kế hoạch phát triển sau cuộc thi.
30. Kết luận.

### Phụ lục kỹ thuật 10 slide

31. Trang chuyển phần phụ lục kỹ thuật.
32. A1 Kiến trúc 5 tầng chi tiết.
33. A2 Pipeline Knowledge Base.
34. A3 Hybrid Search + Reranking.
35. A4 Semantic Router 5 pipeline.
36. A5 Cache 4 tầng.
37. A6 Model stack local.
38. A7 Chất lượng phần mềm và kiểm chứng.
39. A8 API và triển khai.
40. A9 Câu hỏi trao đổi nhanh.

## Prompt NotebookLM đề xuất

Hãy tạo bộ slide tiếng Việt chuyên nghiệp cho cuộc thi Sáng tạo KH&CN. Giữ văn phong trang trọng, trực tiếp, ngắn gọn. Mỗi slide có một thông điệp chính, không quá 4 cụm nội dung, có hình ảnh hoặc sơ đồ. Không đưa lời dẫn sân khấu hoặc ghi chú nội bộ lên mặt slide. Ưu tiên minh chứng từ hệ thống hiện có: ảnh UI, pipeline RAG, pipeline Knowledge Base, API, monitoring, debug trace, số liệu test và hiệu năng.

## Brief chi tiết theo cụm slide

### Cụm 1 - Mở vấn đề và định vị sản phẩm

- Slide 1 Cover: đặt sản phẩm ở trung tâm. Visual: logo Học viện, nền navy, 3 nhãn An toàn - Tin cậy - Khả thi.
- Slide 2 Tóm tắt giá trị đề tài: nêu 3 giá trị chính. Visual: 3 stat/card lớn, nhấn offline CPU, citation, triển khai nội bộ.
- Slide 3 Nội dung báo cáo: 4 phần: bài toán, cách hệ thống hoạt động, minh chứng sản phẩm, giá trị và triển khai.
- Slide 4 Bài toán thực tế: mô tả tri thức nằm trong nhiều văn bản, người dùng mất thời gian tra cứu, khó kiểm chứng nguồn.
- Slide 5 Trước và sau: so sánh tra cứu thủ công với hỏi đáp có căn cứ. Visual: bảng 2 cột hoặc mũi tên chuyển đổi.
- Slide 6 Định vị sản phẩm: nhấn phù hợp môi trường nội bộ bảo mật, không cần cloud, có thể chạy trong LAN.

### Cụm 2 - Sản phẩm và người dùng

- Slide 7 Tổng quan giải pháp: trình bày 4 thành phần: Web UI, Knowledge Base, LLM local, Citation.
- Slide 8 Đối tượng sử dụng: cán bộ quản lý, giảng viên, học viên, đơn vị chuyên môn. Visual: 4 card theo nhóm người dùng.
- Slide 9 Giá trị cốt lõi: nhanh hơn, tin cậy hơn, an toàn hơn. Visual: 3 card lớn và một câu kết luận ngắn.
- Slide 10 Mô hình áp dụng: mỗi đơn vị là một Knowledge Base riêng, dùng chung core hệ thống. Visual: workflow đơn vị -> chuẩn hóa -> build index -> sử dụng.
- Slide 11 Quy trình người dùng: chọn KB, nhập câu hỏi, nhận trả lời, kiểm chứng, theo dõi. Visual: pipeline ngang kèm 2 ảnh giao diện.

### Cụm 3 - Demo hệ thống hoạt động

- Slide 12 Kịch bản minh họa: 6 bước demo từ chọn KB đến kiểm chứng câu trả lời.
- Slide 13 Demo UI: dùng screenshot giao diện chat. Thêm callout vào khu vực chọn KB, câu hỏi, answer streaming, source cards.
- Slide 14 Chuỗi bằng chứng: trình bày evidence gồm query, retrieved passages, rerank score, generated answer, citations, trace JSON.
- Kịch bản demo nên dùng câu hỏi cụ thể: "Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi."
- Khi demo, nhấn ba điểm: câu trả lời tiếng Việt, có nguồn đối chiếu, có debug trace để truy vết.

### Cụm 4 - Kiến trúc và pipeline

- Slide 15 Kiến trúc 5 lớp: UI, API, RAG Engine, Core Engine, Data/Index/Logs. Visual: sơ đồ tầng từ báo cáo.
- Slide 16 RAG dễ hiểu: chia thành Tìm, Chọn, Viết, Kiểm chứng để người không chuyên vẫn hiểu.
- Slide 17 RAG pipeline: Question -> Router -> Retrieve -> Rerank -> Generate -> Cite. Visual: các node nối mũi tên.
- Slide 18 Knowledge Base pipeline: tài liệu -> parse -> chunk -> embed -> index -> API. Visual: sơ đồ KB build và 3 card Legal chunking, Metadata, Rebuild KB.
- Slide 19 Chuỗi năng lực tích hợp: nhấn sáng tạo ở tích hợp đúng bài toán, không chỉ ở một thuật toán riêng lẻ.

### Cụm 5 - An toàn, giá trị và triển khai

- Slide 20 Bảo mật: offline, LAN, local model, local index, không phụ thuộc cloud. Visual: boundary diagram LAN.
- Slide 21 Hiệu quả kinh tế: tiết kiệm thời gian tra cứu, tái sử dụng tri thức, giảm phụ thuộc hạ tầng ngoài.
- Slide 22 Mức độ đáp ứng tiêu chí: tính mới, tính hiệu quả, khả năng áp dụng, mức hoàn thiện sản phẩm.
- Slide 23 Kế hoạch thử nghiệm: 4-6 tuần theo giai đoạn: chuẩn hóa KB, chạy pilot, đo hiệu quả, mở rộng.
- Slide 24 Ma trận rủi ro: nêu rủi ro trung thực và hướng xử lý: authentication, RBAC, rate limiting, audit log.
- Slide 25 API/deployment: trình bày các endpoint chính, standalone mode, Docker, yêu cầu phần cứng.
- Slide 26 Monitoring/logging: ảnh dashboard, metrics CPU/RAM/retrieval/LLM, trace export.
- Slide 27 Minh chứng hiệu năng: TTFT P50/P95, E2E time, token/s, cache hit; ghi rõ đây là số liệu đo trong điều kiện CPU/local.
- Slide 28 Khả năng mở rộng: Multi-KB, model thay thế, API-first, observability.
- Slide 29 Kế hoạch phát triển: 4 giai đoạn sau cuộc thi, từ pilot 4-6 tuần đến mở rộng nhiều KB.
- Slide 30 Kết luận: khép lại bằng ba giá trị An toàn - Tin cậy - Khả thi.

### Phụ lục kỹ thuật

- A1 Kiến trúc 5 tầng chi tiết: dùng khi cần giải thích module.
- A2 Pipeline Knowledge Base: dùng khi hỏi cách cập nhật tài liệu.
- A3 Hybrid Search + Reranking: giải thích vì sao kết hợp FAISS và BM25.
- A4 Semantic Router: 5 pipeline theo intent general/legal/technical/comparison/definition.
- A5 Cache 4 tầng: exact hash, semantic cache, embedding LRU, rerank LRU.
- A6 Model stack local: LLM GGUF, embedding, reranker, config.
- A7 Chất lượng phần mềm: tests, routes, DOMPurify, Docker, regression.
- A8 API/deployment: endpoint, install, Docker, hardware.
- A9 Câu hỏi trao đổi nhanh: dùng làm trang dự phòng khi trao đổi sâu.

## Visual checklist cho NotebookLM

- Bắt buộc có ít nhất 1 visual mỗi slide: screenshot, diagram, stat card, process flow, matrix hoặc icon card.
- Không dùng slide chỉ có bullet text.
- Hạn chế chữ: mỗi slide tối đa 1 câu headline, 3-4 ý phụ, 1 kết luận nhỏ nếu cần.
- Dùng palette navy/teal/gold/blue trên nền sáng để tạo cảm giác công nghệ nhưng trang trọng.
- Font an toàn: title lớn, card title rõ, body không quá nhỏ; nếu chữ dài thì chia card thay vì ép một dòng.
- Hình ảnh ưu tiên: UI thật, dashboard thật, sơ đồ pipeline thật, không dùng stock image chung chung.

## Nguyên tắc thiết kế v5

- Tăng font an toàn: title 27pt mặc định; body/card/stat tăng nhẹ 5-8%.
- Tận dụng khoảng trống bằng card lớn, stat lớn, workflow ngang, bảng ngắn.
- Dùng `fit: shrink` cho text dài để tránh overflow.
- Không đưa speaker notes lên mặt slide.
- Không dùng các cụm ghi chú nội bộ hoặc khẩu ngữ trên mặt slide.
- Main deck đủ trình bày; phụ lục chỉ dùng khi cần trao đổi kỹ thuật sâu.
- Speaker notes đã được nhúng trong PPTX; mỗi slide có 2-3 ý dẫn để người trình bày dễ đi đúng mạch.

## Hình ảnh dùng trong deck

| Hình | File |
|---|---|
| Logo | static/logo.png |
| Screenshot home dark | plans/reports/ui-test-260114-1951/01-home.png |
| Analytics dashboard | plans/reports/ui-test-260114-1951/02-analytics.png |
| Demo chat | baocaothuyetminh/_extracted_report/media/image4.png |
| Debug dashboard | baocaothuyetminh/_extracted_report/media/image6.png |
| Kiến trúc 5 tầng | baocaothuyetminh/_extracted_report/media/image2.png |
| KB build | baocaothuyetminh/_extracted_report/media/image3.png |
| Semantic router | baocaothuyetminh/_extracted_report/media/image7.png |

## Số liệu nên trình bày

- 88 route endpoints trong routes/.
- 497 test functions trong 33 test files.
- 2 KB hiện có: chucdanh, daotao.
- TTFT P50 khoảng 7,6s; P95 khoảng 18,4s theo báo cáo.
- E2E debug đơn giản khoảng 17,62s; phức tạp khoảng 38,20s.
- Token generation trình bày thận trọng: khoảng ~11-14 tok/s trên CPU.
- Cache hit ước tính 25-35%.
- Reranker top score 0.97-0.99 ở debug sessions.

## Mermaid diagram gợi ý

```mermaid
flowchart LR
  User[Người dùng trong LAN] --> UI[Web UI]
  UI --> API[FastAPI]
  API --> RAG[RAG Engine]
  RAG --> Search[FAISS + BM25]
  Search --> Rerank[BGE Reranker]
  Rerank --> LLM[LLM local CPU]
  LLM --> Answer[Câu trả lời + citation]
```

```mermaid
flowchart LR
  Doc[Tài liệu nội bộ] --> Parse[Parse]
  Parse --> Chunk[Chunk theo Điều/Khoản/Điểm]
  Chunk --> Embed[Embedding tiếng Việt]
  Embed --> Index[FAISS + BM25 + metadata]
  Index --> KB[Knowledge Base truy vấn]
```

```mermaid
sequenceDiagram
  participant User as Người dùng
  participant UI as Web UI
  participant API as /ask/stream
  participant Search as Hybrid Search
  participant LLM as LLM local
  User->>UI: Hỏi bằng tiếng Việt
  UI->>API: POST câu hỏi + KB
  API->>Search: Tìm passage liên quan
  Search->>LLM: Context + prompt
  LLM-->>UI: Streaming answer
  API-->>UI: Sources + debug metadata
```

## Demo script gợi ý

1. Mở giao diện web trong LAN.
2. Chọn Knowledge Base: chucdanh hoặc daotao.
3. Nhập câu hỏi: "Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi."
4. Cho thấy streaming answer.
5. Chỉ rõ source card/citation.
6. Mở debug trace để chứng minh pipeline có truy vết.
7. Kết thúc bằng tiêu chí: an toàn, tin cậy, khả thi, nhân rộng.

## Lời dẫn ngắn

- "Sản phẩm không thay thế trách nhiệm kiểm tra văn bản; sản phẩm rút ngắn đường đi từ câu hỏi đến căn cứ."
- "Điểm khác biệt là câu trả lời có nguồn, có trace và chạy trong môi trường nội bộ."
- "Mỗi đơn vị có thể mở rộng bằng Knowledge Base riêng, không cần viết lại core hệ thống."
- "Rủi ro production đã được nêu rõ: authentication/RBAC/rate limiting/audit log là bước tiếp theo."

## Ưu tiên nếu thiếu thời gian

- 10 phút: slide 1-7, 12-15, 20-24, 30.
- 15 phút: thêm slide 8-11, 17-19, 25-29.
- Hỏi sâu kỹ thuật: dùng phụ lục 31-40.
