# Browser Render Verification 260505

- URL: http://127.0.0.1:8008/static/index.html
- Screenshot: D:\NCKH_2025\rag_vi_cpu_full\plans\reports\runtime-verification-260505\browser-render-260505.png
- Assistant/User: 11/11
- Total list items: 57
- Total inline citation refs/cards: 56/14
- Total semicolon glue: 0
- Failed rows: 1
- Global flags: OK

| # | KB | Question | li | headings | refs | cards | glue | flags |
|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | chucdanh | giảng viên chính cần điều kiện gì? | 15 | 3 | 12 | 3 | 0 | ellipsis_placeholder_present |
| 2 | chucdanh | khi nào được miễn điều kiện ngoại ngữ? | 5 | 0 | 5 | 1 | 0 | OK |
| 3 | chucdanh | giảng viên ngạch khởi đầu cần điều kiện gì? | 12 | 3 | 12 | 3 | 0 | OK |
| 4 | chucdanh | kỹ sư chính cần điều kiện gì? | 5 | 0 | 5 | 1 | 0 | OK |
| 5 | chucdanh | khi nào thì tôi không cần điều kiện về công nghệ thông tin? | 0 | 0 | 1 | 1 | 0 | OK |
| 6 | chucdanh | điều kiện được miễn công nghệ thông tin là gì? | 0 | 0 | 1 | 1 | 0 | OK |
| 7 | daotao | khi nào bị thi lại? | 2 | 0 | 2 | 1 | 0 | OK |
| 8 | daotao | khi nào không đủ điều kiện dự thi kết thúc học phần? | 3 | 0 | 3 | 1 | 0 | OK |
| 9 | daotao | giảng viên có nhiệm vụ gì? | 8 | 0 | 8 | 1 | 0 | OK |
| 10 | daotao | trưởng khoa có nhiệm vụ gì? | 7 | 0 | 7 | 1 | 0 | OK |
| 11 | chucdanh | khi nào bị thi lại? | 0 | 0 | 0 | 0 | 0 | OK |

## Notes

This test injects the real post-restart API answers into localStorage chatHistory and verifies the current static/index.html DOM renderer. It isolates final-answer rendering from LLM latency.
