# Golden RAG Accuracy Catalog

Thư mục này chứa bộ câu hỏi chuẩn để đo retrieval và answer quality.

## Files

- `schema.json`: schema cho từng golden case.
- `catalog.json`: danh sách câu hỏi, KB, nguồn kỳ vọng và rubric câu trả lời.

## Cách thêm case

1. Thêm object mới vào `catalog.json` với `id` dạng kebab-case hoặc snake_case.
2. Chọn đúng `kb` để runner không đo nhầm knowledge base.
3. Với case có thể trả lời, điền `expected_sources`, `expected_articles`,
   `must_contain`, `must_not_contain`, và `allowed_citations`.
4. Với case không có câu trả lời, đặt `answerable` là `false` và để
   `expected_articles` rỗng.
5. Chạy:

```bash
pytest tests/test_rag_accuracy_golden_schema.py -v
```

Không đưa secrets, đường dẫn máy cá nhân, hoặc đoạn tài liệu dài vào catalog.
