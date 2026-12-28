# Audit V7.1 và nâng cấp V7.2

Ngày 28/12/2026. Mỗi lỗi dưới đây đều được chạy lại để xác nhận, trừ chỗ ghi rõ là đọc từ mã nguồn hoặc tài liệu.

## Kết luận

Bản V7.1 không chạy được theo đúng hướng dẫn cài đặt: `llama-server` thoát ngay khi khởi động, và model embedding mặc định không có `tokenizer.json` mà backend ONNX bắt buộc. Con số 96,7% đo bằng một bản mô phỏng riêng, không đi qua luồng `/ask`.

## Lỗi chặn triển khai

| Lỗi | Bằng chứng | Đã sửa |
|---|---|---|
| Launcher truyền `--no-mlock`, llama.cpp 1.2.0 đã bỏ cờ này | Build llama-server và chạy đúng lệnh cũ: `error: invalid argument: --no-mlock`, thoát mã 1 | Bỏ cờ; script kiểm tra đủ các cờ |
| `vietnamese-bi-encoder` không có `tokenizer.json`, và cần tách từ trước khi mã hóa | Trang model trên Hugging Face | Đổi model mặc định; model PhoBERT tự tách từ nếu có `pyvi`, thiếu thì cảnh báo |
| 4 slot và prompt cache tối đa 8192 MB trên máy 8 GB | Log server (`n_slots = 4`) và `common/common.h` | `--parallel 1 --cache-ram 256 --ctx-checkpoints 4` |
| Qwen3.5 vẫn mở `<think>` dù có `/no_think` | `/apply-template` với template Qwen3.5-4B | `enable_thinking: false` trong từng request |

## Lỗi làm sai kết quả

| Lỗi | Hậu quả |
|---|---|
| Công thức OMML bị bỏ khi đọc Word | Mất công thức điểm tốt nghiệp B (Điều 30) |
| Bộ lọc ngạch đọc cả nội dung, không chỉ tiêu đề | Hỏi "Biên tập viên chính" nhưng Điều 68 bị loại |
| Mở rộng Điều tới 2400 ký tự rồi cắt đều cho các đoạn | Đáp án bị cắt khỏi ngữ cảnh |
| Không có reranker thì chỉ giữ 2 đoạn | Chế độ Lite mất ngữ cảnh |
| Cache ngữ nghĩa chỉ so độ giống vector | Có thể trả nhầm câu của ngạch khác |
| Chỉ số "Not Found" so với danh sách rỗng | Luôn 100%, không đo được gì |
| Launcher đổi `-EmbModelDir` nhưng app dùng đường dẫn đã lưu | Tưởng đã đổi model nhưng chưa |

## Kết quả

Đáp án có trong ngữ cảnh gửi LLM, chưa dùng model thật:

| Bộ câu hỏi | V7.1 | V7.2 |
|---|--:|--:|
| Holdout `test` (47 câu, chỉ xem một lần sau khi chỉnh xong) | 53,2% | 85,1% |
| Holdout `dev` (47 câu) | 70,2% | 87,2% |
| Golden (61 câu) | 73,8% | 88,5% |

Bộ holdout do người audit soạn từ hai văn bản, chưa được giảng viên hay học viên kiểm tra.

## Chưa kiểm chứng

- Chất lượng với embedding, reranker và LLM thật. Máy audit không vào được Hugging Face. Luồng đầy đủ đã chạy qua HTTP, nhưng với một model ngẫu nhiên siêu nhỏ.
- `scripts/download_models.py` mới test bằng danh sách file giả.
- Hai script PowerShell chưa chạy trên Windows.
- RAM và tốc độ trên máy 8 GB thật.

## Model đề xuất thử

| Vai trò | Mặc định | Lý do | Ứng viên so sánh |
|---|---|---|---|
| Embedding | bekko-embedding-v1-a25m (123M, MIT) | Có sẵn ONNX, chạy nhanh trên CPU, không cần tiền tố | bge-m3 (568M); EmbeddingGemma 300M (giấy phép Gemma) |
| Reranker | gte-multilingual-reranker-base (306M) | Khoảng một nửa bge-reranker-v2-m3 (568M) | Không dùng reranker |
| LLM | Qwen3.5-2B Q4_K_M | Khoảng 3,2 GB RAM ở ngữ cảnh 4096 theo benchmark bên thứ ba | LFM3-1.7B (nhẹ hơn, có tiếng Việt, giấy phép riêng) |

Chưa có số đo tiếng Việt đáng tin cho bekko và gte, nên phải chạy `eval_context.py` với model thật trước khi chốt.

## Việc cần người quyết định

1. **Công thức điểm trung bình học tập A (Điều 12) là ảnh.** Gõ lại bằng công cụ Equation của Word rồi build lại index. Hiện hệ thống chỉ ghi "công thức dạng ảnh".
2. **Repo clone được mà không cần đăng nhập** và chứa quy chế nội bộ, log phiên làm việc (`.claude/`), khoảng 160 ảnh slide. Kiểm tra lại chế độ công khai.
