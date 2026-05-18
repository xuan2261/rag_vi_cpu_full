# Content Quality Review - 260505 Final

## Evidence
- Live regression: `live-e2e-stream-results-260505-semantic-quality-final-r5.md`
- Browser DOM/screenshot: `browser-live-ui-semantic-quality-final-r5.json`, `browser-live-ui-semantic-quality-final-r5.png`
- Full tests: `509 passed, 3 skipped`

## Overall
- Mechanical/UI quality: đạt. Không còn prompt-copy, source title leak, placeholder citation, out-of-range citation, collapsed alpha, hoặc replacement char trong run cuối.
- Semantic checker mới: đạt 10/10 câu ở các lỗi đã mã hóa: thi lại đủ 2 điều kiện, dự thi đủ 3 điều kiện phủ định, miễn ngoại ngữ/CNTT đủ ý, starter lecturer không thiếu CNTT/chứng chỉ/thạc sĩ alternative, trưởng khoa đúng scope.
- Semantic completeness thủ công: đa số đạt đúng ý; riêng Q1 và Q4 vẫn là mức tóm tắt, chưa phải bản liệt kê pháp lý đầy đủ từng tiểu điều kiện.

## Per Question Assessment
| # | Câu hỏi | Đánh giá | Nhận xét nội dung |
|---|---|---|---|
| 1 | giảng viên chính cần điều kiện gì? | Cần cải thiện nếu yêu cầu full legal | Đúng nhóm nguồn và các trục chính: bằng cấp, thời gian giữ ngạch, ngoại ngữ, thành tích. Đã sửa dòng dangling thành `đáp ứng quy định`. Nhưng chưa liệt kê đủ chứng chỉ nghiệp vụ sư phạm, trường hợp chưa đủ 06 năm, và các tiểu điều kiện thành tích. |
| 2 | khi nào được miễn điều kiện ngoại ngữ? | Đạt | Đủ 5 trường hợp: bằng ngoại ngữ, bằng ở nước ngoài, đào tạo bằng tiếng nước ngoài tại Việt Nam, GS/PGS, ngưỡng tuổi 52 nam/47 nữ. |
| 3 | giảng viên ngạch khởi đầu cần điều kiện gì? | Đạt sau fix | Đã rewrite ổn định từ context cho 3 nhóm: Trường SQ/ĐH, HV chuyên ngành, Trường CĐ. Có đủ bằng cấp/chứng chỉ sư phạm, thời gian hoặc thạc sĩ, ngoại ngữ, CNTT. Không còn hallucination `bản chất...`. |
| 4 | kỹ sư chính cần điều kiện gì? | Khá, tóm tắt đúng | Nêu đúng bằng cấp, 09 năm, 02 năm cuối, ngoại ngữ bậc 3, thành tích chính, điều kiện bổ sung nếu chưa đủ thời gian. Chưa liệt kê đủ mọi ngoại lệ như chuyển từ ngạch khác và phương án điểm quy đổi 3,0. |
| 5 | khi nào thì tôi không cần điều kiện về CNTT? | Đạt | Đúng điều kiện miễn: có bằng tốt nghiệp trung cấp CNTT hoặc trung cấp tin học trở lên. |
| 6 | điều kiện được miễn CNTT là gì? | Đạt, cần polish câu chữ | Nội dung đúng. Câu trả lời bắt đầu chữ thường; không sai nghĩa nhưng nên polish UI/LLM style sau. |
| 7 | khi nào bị thi lại? | Đạt sau fix | Đủ 2 điều kiện: điểm đánh giá học phần dưới 5,0; hoặc điểm đánh giá từ 5,0 trở lên nhưng điểm thi kết thúc học phần dưới 5,0. Có regression guard. |
| 8 | khi nào không đủ điều kiện dự thi kết thúc học phần? | Đạt | Đủ 3 điều kiện phủ định từ Điều 9.3a: dưới 80%, không đủ kiểm tra, điểm quá trình dưới 5,0. |
| 9 | giảng viên có nhiệm vụ gì? | Đạt | Đủ 8 nhiệm vụ tại Điều 49 mục Giảng viên, đúng ý hỏi. |
| 10 | trưởng khoa có nhiệm vụ gì? | Đạt có scope guard | Nguồn thực tế là `Các khoa giảng viên`, không phải cá nhân trưởng khoa. Final answer đã prefix scope và bỏ lặp `Trưởng khoa...` trong bullet để tránh overstatement. |

## Fixes Applied
- Added retake semantic rewrite guard for missing second Điều 9 condition.
- Added final-answer semantic checks in the 10-query live regression script.
- Closed cited dangling condition intro variants like `đáp ứng các điều kiện sau. [1]`.
- Rewrote unstable starter lecturer answers from source context when CNTT/chứng chỉ/thạc sĩ alternative is missing.
- Removed personal overstatement from `trưởng khoa` answers sourced from `Các khoa giảng viên`.

## Remaining Questions
- Có muốn Q1/Q4 chuyển sang chế độ “đầy đủ pháp lý” bắt buộc liệt kê tất cả tiểu điều kiện, hay giữ trả lời tóm tắt để ngắn và dễ đọc?
