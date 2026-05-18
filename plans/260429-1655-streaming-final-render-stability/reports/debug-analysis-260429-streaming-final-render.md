# Debug Analysis: Streaming Final Render

## Evidence
- Debug sessions: `debug_session_debug_1777455880918.json` through `debug_session_debug_1777456116054.json`.
- Browser capture: `HQHQ AI Assistant - Trợ lý AI nội bộ Học viện Hải quân.mhtml`.
- Active model: `Qwen3-1.7B-Q4_K_M.gguf`; streaming endpoint `/ask/stream`.

## Findings by Query

| Query | Backend final | Web render | Issue |
|---|---|---|---|
| `giảng viên chính cần điều kiện gì?` | Long structured answer, refs mostly `[1]` | Nested `ol+ul` | Condition headings create nested lists; coverage/source use still uneven. |
| `khi nào được miễn điều kiện ngoại ngữ?` | 5 exemption cases, source `[1]` | Clean `ul` with 5 `li` | Good baseline. |
| `giảng viên ngạch khởi đầu cần điều kiện gì?` | Starts with question echo | Nested `ol+ul` | Echo heading and nested list churn. |
| `kỹ sư chính cần điều kiện gì?` | 4 grouped bullets | Clean `ul` | Good baseline. |
| `khi nào thì tôi không cần điều kiện về công nghệ thông tin?` | `[1] Khi có...` | Paragraph, citation at start | Citation should move to sentence end. |
| `điều kiện được miễn công nghệ thông tin là gì?` | Correct fact | Single `ul/li` | Wording repeats “điều kiện”; paragraph would be cleaner. |
| `khi nào bị thi lại?` | Includes voluntary study fee item | `ul` | Retrieval noise from học bù/học tăng cường. |
| `khi nào không đủ điều kiện dự thi kết thúc học phần?` | Mostly relevant | `ul` | Follow-up/remedial details can drift from eligibility. |
| `giảng viên có nhiệm vụ gì?` | Relevant duties only | `p + ul` | Good; a bit long. |
| `trưởng khoa có nhiệm vụ gì?` | Scope corrected to “các khoa giảng viên” | Paragraph; `[3]..[8]` plain text | Bracket enumeration confused with citations; only 2 source cards. |

## Root Causes
- Frontend replaces streamed DOM with `complete.data.answer`; final answer can differ from good streaming content.
- Backend post-processing has no explicit final-answer contract for leading citations, bracket numbering, or out-of-range citations.
- Citation spans were inserted before Markdown parsing, which can distort list parsing and citation/source filtering.
- Retrieval context remains noisy for retake and course-exam eligibility questions.

## Required Fixes
- Preserve structurally valid streamed Markdown; only normalize safe citation/echo/scope issues.
- Convert `[1] Nội dung` sequence markers to bullets when they are enumerations.
- Clamp citations to available sources.
- Decorate citations after Markdown parsing.
- Add complete-event guard so final answer does not replace stream with worse structure.
