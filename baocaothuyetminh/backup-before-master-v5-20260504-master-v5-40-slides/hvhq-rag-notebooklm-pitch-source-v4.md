# NotebookLM source - HVHQ RAG Professional Pitch Deck v4

## Mục tiêu

Tạo deck thi giải theo cấu trúc **Main Pitch + Appendix kỹ thuật**, bản v4 tập trung vào minh họa trực quan, demo có bằng chứng, sơ đồ workflow/pipeline, đối chiếu tiêu chí chấm giải và ngôn ngữ trang trọng để trình bày trước hội đồng.

Thông điệp cốt lõi:

- AI nội bộ cho tri thức Học viện Hải quân.
- Hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.
- Sản phẩm phù hợp môi trường bảo mật, không phụ thuộc cloud.
- Trình bày trung thực năng lực model; nhấn vào sự phù hợp, khả thi và khả năng kiểm chứng.

## Cấu trúc deck v4

### Main Pitch 18 slide

1. Cover: AI nội bộ, offline, citation, CPU-only; ảnh demo thật.
2. Luận điểm 30 giây: 1 câu chốt + 3 bằng chứng An toàn, Tin cậy, Khả thi.
3. Vấn đề đau: pipeline nỗi đau từ tài liệu phân tán -> khó kiểm chứng.
4. Before/After: workflow tra cứu thủ công đối chiếu workflow hỏi đáp có căn cứ.
5. Định vị: ma trận bảo mật x hiểu ngữ nghĩa, HVHQ RAG nằm trong vùng phù hợp với môi trường nội bộ.
6. Giải pháp trong một hình: UI, KB, LLM local, citation.
7. Kịch bản demo 6 bước kèm tình huống mẫu.
8. Screenshot demo có callout và zoom citation/source card.
9. Evidence chain: question -> hybrid search -> rerank -> prompt -> answer -> citation.
10. Kiến trúc hệ thống dạng 5 lớp.
11. RAG bằng ngôn ngữ dễ hiểu: tìm, chọn, viết, kiểm chứng.
12. Innovation Stack: offline RAG, legal chunking, hybrid search, router, validator, debug trace.
13. Security: LAN boundary, tài liệu/model/index/log nằm nội bộ, không phụ thuộc cloud/API ngoài.
14. Economic value: không API cloud, không GPU bắt buộc.
15. Judging scorecard: mỗi tiêu chí có bằng chứng cụ thể.
16. Pilot plan 4-6 tuần.
17. Risk matrix: rủi ro, mức ưu tiên, kiểm soát.
18. Kết luận: An toàn, Tin cậy, Khả thi + đề xuất pilot 4-6 tuần.

### Appendix kỹ thuật 9 slide

19. Appendix separator.
20. A1 Kiến trúc 5 tầng chi tiết.
21. A2 Pipeline Knowledge Base.
22. A3 Hybrid Search + Reranking dạng funnel FAISS/BM25 -> RRF -> reranker -> context.
23. A4 Semantic Router 5 pipeline kèm decision tree ngắn.
24. A5 Cache 4 tầng dạng pyramid.
25. A6 Model stack local.
26. A7 QA/tests/debug/logging dạng badge dashboard.
27. A8 API và triển khai.
28. A9 Câu hỏi phản biện nhanh.

## Các chỉnh sửa trực quan và ngôn ngữ quan trọng trong v4

- Slide 2: giảm chữ, đưa 3 bằng chứng lớn: An toàn, Tin cậy, Khả thi.
- Slide 3: chuyển từ card rời sang pipeline vấn đề, dễ kể chuyện hơn.
- Slide 4: dùng workflow trước/sau, nhấn giá trị rút ngắn đường đi từ câu hỏi đến căn cứ.
- Slide 5: dùng ma trận định vị để giải thích vì sao giải pháp phù hợp hơn, không cần nói quá.
- Slide 8: thêm zoom citation/source card vì đây là điểm thuyết phục nhất.
- Slide 10: kiến trúc 5 lớp thay cho nhiều hộp kỹ thuật rời.
- Slide 13: thêm LAN boundary và đường chặn cloud/API ngoài.
- Slide 15: scorecard tiêu chí chấm giải, mỗi tiêu chí có bằng chứng.
- Slide 17: risk matrix giúp tăng độ tin cậy khi phản biện.
- Slide 22-24: pipeline/funnel/router/cache trực quan hơn cho appendix.
- Loại bỏ các câu mang tính ghi chú nội bộ trên slide; chỉ giữ câu chữ phù hợp với báo cáo chính thức.

## Hình ảnh cần có

| Hình | File |
|---|---|
| Logo | static/logo.png |
| Screenshot home dark | plans/reports/ui-test-260114-1951/01-home.png |
| Demo chat | baocaothuyetminh/_extracted_report/media/image4.png |
| Debug dashboard | baocaothuyetminh/_extracted_report/media/image6.png |
| Kiến trúc 5 tầng | baocaothuyetminh/_extracted_report/media/image2.png |
| KB build | baocaothuyetminh/_extracted_report/media/image3.png |
| Semantic router | baocaothuyetminh/_extracted_report/media/image7.png |

## Số liệu nên dùng

- 88 route endpoints trong routes/.
- 497 test functions trong 33 test files.
- 2 KB hiện có: chucdanh, daotao.
- TTFT P50 khoảng 7,6s; P95 khoảng 18,4s theo báo cáo.
- E2E debug đơn giản khoảng 17,62s; phức tạp khoảng 38,20s.
- Token generation trình bày thận trọng: khoảng ~11-14 tok/s trên CPU.
- Cache hit ước tính 25-35%.
- Reranker top score 0.97-0.99 ở debug sessions.

## Mermaid diagram gợi ý cho NotebookLM

```mermaid
flowchart LR
  U[Người dùng trong LAN] --> UI[Web UI]
  UI --> API[FastAPI]
  API --> RAG[RAG Engine]
  RAG --> S[FAISS + BM25]
  S --> B[BGE Reranker]
  B --> L[LLM local CPU]
  L --> A[Câu trả lời + citation]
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
  API-->>UI: Sources + metadata
```

```mermaid
flowchart LR
  Q[Câu hỏi tiếng Việt] --> F[FAISS semantic]
  Q --> B[BM25 keyword]
  F --> RRF[RRF fusion]
  B --> RRF
  RRF --> RR[BGE reranker]
  RR --> C[Top context]
  C --> L[LLM local]
  L --> A[Answer + citation]
```

```mermaid
flowchart TD
  Q[Câu hỏi] --> I{Intent?}
  I --> G[general]
  I --> L[legal]
  I --> T[technical]
  I --> C[comparison]
  I --> D[definition]
  G --> P[Pipeline phù hợp]
  L --> P
  T --> P
  C --> P
  D --> P
```

## Demo script gợi ý

1. Mở giao diện web trong LAN.
2. Chọn Knowledge Base: chucdanh hoặc daotao.
3. Nhập câu hỏi demo: "Khi nào được miễn điều kiện ngoại ngữ? Trích nguồn giúp tôi."
4. Cho thấy streaming answer trực tiếp trên giao diện.
5. Chỉ vào source card/citation.
6. Mở debug trace để chứng minh pipeline không phải hộp đen.

## Gợi ý lời dẫn khi thuyết trình

- "Chúng tôi không cố chứng minh model nhỏ mạnh hơn cloud AI. Chúng tôi chứng minh giải pháp này phù hợp hơn với môi trường tài liệu nội bộ cần bảo mật."
- "Điểm khác biệt là câu trả lời có đường kiểm chứng: câu hỏi, passage, prompt, answer và citation đều có thể truy vết."
- "Mỗi đơn vị có thể nhân rộng bằng cách thay Knowledge Base và rebuild index, không cần viết lại core."
- "Rủi ro production đã được nêu thẳng: authentication, RBAC, rate limiting và audit log là bước tiếp theo."

## Lưu ý thuyết trình

- Main deck không sa vào tham số như HYBRID_ALPHA quá sớm.
- Dùng appendix khi có câu hỏi kỹ thuật chuyên sâu.
- Trình bày trung thực: nói sản phẩm phù hợp hơn với môi trường nội bộ, không nói mạnh hơn cloud LLM.
- Minh bạch rủi ro: authentication/RBAC/rate limiting là hạng mục production tiếp theo.
- Khi còn ít thời gian, ưu tiên slide 2, 5, 8, 13, 15, 18.
