# NotebookLM source - HVHQ RAG Pitch Deck v2

## Mục tiêu

Tạo deck thi giải theo cấu trúc **Main Pitch + Appendix kỹ thuật**.

Thông điệp cần giữ:

- AI nội bộ cho tri thức Học viện Hải quân.
- Hỏi bằng tiếng Việt, trả lời có nguồn, chạy offline trên CPU.
- Sản phẩm phù hợp môi trường bảo mật, không phụ thuộc cloud.

## Cấu trúc deck mới

### Main Pitch 18 slide

1. Cover: AI nội bộ, offline, citation, CPU-only.
2. Luận điểm 30 giây: kho tài liệu -> trợ lý hỏi đáp có căn cứ.
3. Vấn đề đau: tài liệu phân tán, Ctrl+F yếu, AI cloud không phù hợp.
4. Before/After: tra cứu thủ công -> hỏi đáp có nguồn.
5. Định vị: HVHQ RAG phù hợp hơn cloud AI/keyword/RAG GPU.
6. Giải pháp trong một hình: UI, KB, LLM local, citation.
7. Demo storyboard 6 bước.
8. Screenshot demo có callout.
9. Evidence chain: question -> passage -> prompt -> answer -> citation.
10. Kiến trúc đơn giản: Web UI -> FastAPI -> RAG Engine -> Models/Index.
11. RAG bằng ngôn ngữ dễ hiểu: tìm, chọn, viết, kiểm chứng.
12. Điểm sáng tạo: offline RAG, legal chunking, hybrid search, router, validator, debug.
13. Security: dữ liệu nằm trong LAN, không phụ thuộc cloud.
14. Economic value: không API cloud, không GPU bắt buộc.
15. Đối chiếu tiêu chí chấm giải.
16. Pilot plan 4-6 tuần.
17. Rủi ro và kiểm soát.
18. Kết luận: An toàn, Tin cậy, Khả thi.

### Appendix kỹ thuật 9 slide

19. Appendix separator.
20. A1 Kiến trúc 5 tầng chi tiết.
21. A2 Pipeline Knowledge Base.
22. A3 Hybrid Search + Reranking.
23. A4 Semantic Router.
24. A5 Cache 4 tầng.
25. A6 Model stack local.
26. A7 QA/tests/debug/logging.
27. A8 API và triển khai.
28. A9 Câu hỏi phản biện nhanh.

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

## Mermaid diagram gợi ý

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

## Lưu ý thuyết trình

- Main deck không sa vào tham số như HYBRID_ALPHA quá sớm.
- Dùng appendix khi ban giám khảo hỏi sâu.
- Không phóng đại: nói sản phẩm phù hợp hơn với môi trường nội bộ, không nói mạnh hơn cloud LLM.
- Minh bạch rủi ro: authentication/RBAC/rate limiting là hạng mục production tiếp theo.
