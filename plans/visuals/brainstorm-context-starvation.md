# Báo cáo Brainstorm: Đánh giá Kiến trúc Lỗi Context Starvation

**Mục tiêu:** Phân tích toàn diện và độc lập các phát hiện từ quá trình debug về lỗi "LLM bỏ sót thông tin do Context Starvation", đánh giá tính đúng đắn của giải pháp được đề xuất trong Implementation Plan, và đưa ra quyết định kiến trúc cuối cùng.

## 1. Xác thực các phát hiện Debug (Validation of Findings)

Dựa trên phân tích mã nguồn (`core/search.py` và `core/context.py`) và nhật ký hệ thống (`debug_session_debug_1776667398894.json`), các nhận định trong báo cáo debug trước đó là **Hoàn toàn chính xác**.

### Cơ chế gây lỗi (Failure Mechanism)
Lỗi xảy ra tại hàm `format_context_with_token_limit` ở bước cấp phát ngân sách (budgeting phase):
1. **Dữ liệu đầu vào:** Thuật toán Reranker trả về 3+ passages cực kỳ liên quan. Cấu hình Qwen3 quy định `max_context_tokens = 1200`.
2. **Cấp phát sai lệch:** Hệ thống tính toán `total_char_budget = max_tokens * 4` (tương đương 4800 ký tự). Sau đó chia đều cho 3 items -> 1600 ký tự/item.
3. **Ngưỡng sàn (Floor) cưỡng ép:** Logic áp đặt `dynamic_budget = max(2000, 1600)`, ép buộc `max_passage_chars` phải bằng 2000.
4. **Hậu quả từ việc nén:** Hàm `compress_passage` nén đoạn văn thứ 1 xuống 2000 ký tự.
5. **Kiểm tra Token khắt khe:** Hàm `estimate_tokens` dùng công thức `len(text) // 3`. Với 2000 ký tự, nó ước tính đoạn 1 chiếm **666 tokens**.
6. **Sự kiện Starvation (Đói Context):** Khi chèn đoạn 1 (666 tokens) và định chèn đoạn 2 (thêm 666 tokens), tổng số tokens là 1332 > 1200 (`max_tokens`). Vòng lặp kích hoạt lệnh `break`, **vứt bỏ đoạn 2 và 3 vĩnh viễn**. 

*Kết luận:* LLM Qwen3 trả lời thiếu không phải vì nó suy luận kém, mà vì nó hoàn toàn bị "bịt mắt" khỏi các passage còn lại. Hệ thống cấp 4 ký tự/token nhưng thu phí 3 ký tự/token, kết hợp với ngưỡng sàn 2000 ký tự đã dẫn đến việc phá sản ngân sách ngay sau đoạn đầu tiên.

## 2. Đánh giá Đề xuất Khắc phục (Evaluation of Proposed Solution)

Đề xuất trong Implementation Plan:
```python
total_char_budget = max_tokens * 3  # Đồng bộ với estimate_tokens
dynamic_budget = max(1000, total_char_budget // n_items)  # Hạ ngưỡng sàn
```

### Ưu điểm (Pros)
- **KISS (Keep It Simple, Stupid):** Thay vì viết lại một thuật toán dynamic programming phức tạp để đóng gói knapsack, chỉ cần điều chỉnh 2 hằng số toán học là giải quyết tận gốc nguyên nhân.
- **Mathematical Soundness:** Sự đồng bộ giữa khâu cấp phát (`* 3`) và khâu kiểm tra (`// 3`) đảm bảo ngân sách được chia sẻ công bằng (fair-share allocation).
- **YAGNI (You Aren't Gonna Need It):** Không cần phải tinh chỉnh tokenizer hay thay đổi cấu trúc `compress_passage`.
- Với `max_tokens = 1200` và `n_items = 3`, `dynamic_budget` sẽ là 1200 ký tự. Ba passage, mỗi passage 1200 ký tự (tương đương 400 tokens) sẽ được chèn thành công (3 * 400 = 1200 <= 1200). LLM sẽ nhận đủ 3 góc nhìn.

### Rủi ro / Đánh đổi (Trade-offs & Risks)
- **Nguy cơ mất thông tin cấu trúc:** Khi nén từ 2000 ký tự xuống 1200 ký tự, liệu các gạch đầu dòng (a, b, c, d) có bị cắt cụt không?
  - *Mitigation (Cách giảm thiểu):* Hàm `compress_passage` hiện tại đã có cơ chế "Smart Compression". Nó ưu tiên giữ lại các cấu trúc liệt kê và bỏ qua phần mở bài dài dòng. Với 1200 ký tự (khoảng 200 từ), hệ thống vẫn thừa sức chứa 5-8 gạch đầu dòng (điều kiện văn bằng, ngoại ngữ, tin học, thành tích). Đánh đổi này là hoàn toàn xứng đáng so với việc mất trắng toàn bộ passage 2 và 3.

## 3. Các Phương án Thay thế đã xem xét (Alternative Approaches)

### Phương án A: Tăng ngân sách `max_context_tokens` của Qwen3
- *Mô tả:* Nâng từ 1200 lên 2000 tokens.
- *Phân tích:* Vi phạm yêu cầu phi chức năng (NFR). Tăng context size sẽ làm tăng TTFT (Time To First Token) vượt ngưỡng 6 giây. Thiết bị CPU hiện tại không chịu được. **-> Loại bỏ.**

### Phương án B: Giảm số `max_passages` xuống 2
- *Mô tả:* Ép `max_passages=2` thay vì 3.
- *Phân tích:* Làm mất dữ liệu, vì truy vấn dạng "giảng viên chính" cần ít nhất 3 passages để cover đủ Cao đẳng, Học viện, Đại học. **-> Loại bỏ.**

### Phương án C: Thay đổi logic kiểm tra token (Dùng Tokenizer thật)
- *Mô tả:* Load HuggingFace Tokenizer để đếm số lượng chính xác thay vì dùng `len(text) // 3`.
- *Phân tích:* Gây nghẽn cổ chai hiệu năng nghiêm trọng (Performance bottleneck) trên CPU. Việc đếm token bằng quy tắc chia 3 là một heuristics chấp nhận được nếu được đồng bộ toán học. **-> Loại bỏ.**

## 4. Quyết định Kiến trúc (Architectural Decision)

**Chấp thuận (Approve) phương án đề xuất trong Implementation Plan.**

1. Sửa tham số cấp phát thành `max_tokens * 3`.
2. Hạ ngưỡng `max` xuống `1000` ký tự trong `core/search.py`.
3. Không thay đổi bất kỳ kiến trúc Pipeline hay Reranker nào khác.

## 5. Bước tiếp theo (Next Steps)
Người dùng có thể trực tiếp cấp phép cho agent `/ck:cook` thực thi dựa trên `implementation_plan.md` đã có. Hệ thống sẽ tự động chạy lại bộ test `test_rag_accuracy_phase3.py` để đảm bảo không có tác dụng phụ (side-effects).
