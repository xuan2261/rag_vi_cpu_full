# Post-Restart Debug Analysis - 2026-04-29

## Evidence
- Debug sessions: `debug_session_debug_1777457960827.json` through `debug_session_debug_1777458254920.json`.
- Browser capture: `HQHQ AI Assistant - Trợ lý AI nội bộ Học viện Hải quân.mhtml` saved at 2026-04-29 17:25.
- Scope: 10 regression questions after server restart, hard reload, and fresh web capture.

## Findings By Query

| # | Query | Backend/Web Evidence | Failure |
|---|---|---|---|
| 1 | `giảng viên chính cần điều kiện gì?` | 3 source cards; DOM `ul=1`, `li=3`; literal placeholder count 8 | Missing `Ngoại ngữ`/`Thành tích` in 2 institution groups; citation placeholder displayed as `n [1]`. |
| 2 | `khi nào được miễn điều kiện ngoại ngữ?` | 1 source card; 5 bullets; literal placeholder count 5 | Content is mostly correct, but `[n] [1]` is visible. |
| 3 | `giảng viên ngạch khởi đầu cần điều kiện gì?` | 1 source card; 2 institution headings | Missing `Học viện chuyên ngành`; only cited source `[1]`. |
| 4 | `kỹ sư chính cần điều kiện gì?` | 1 source card; 4 bullets; literal placeholder count 4 | Good coverage, but `[n1]..[n4]` visible. |
| 5 | `khi nào thì tôi không cần điều kiện về công nghệ thông tin?` | 2 source cards | Pulls unrelated `Điều 13. Kỹ sư`; answer should only use `Điều 7` CNTT exemption. |
| 6 | `điều kiện được miễn công nghệ thông tin là gì?` | 1 source card; 1 bullet | Content correct; `[n]` visible. |
| 7 | `khi nào bị thi lại?` | 1 source card; 1 bullet | Uses Điều 9 khoản 3d, misses khoản 2 conditions: course grade below 5.0 or exam score below 5.0. |
| 8 | `khi nào không đủ điều kiện dự thi kết thúc học phần?` | 1 source card; 1 bullet | Missing 80% attendance and required regular/periodic checks. |
| 9 | `giảng viên có nhiệm vụ gì?` | 1 source card; split `ol=2`; literal placeholder count 8 | Drops duty g: list students not allowed to sit final exam. |
| 10 | `trưởng khoa có nhiệm vụ gì?` | 1 source card; 7 bullets | Scope guard works, but `[n]` visible on every bullet. |

## Root Causes
- Prompt used literal `[n]`, so Qwen3 emitted `[n]`, `[n1]`, `n [1]`.
- Normalizer only understood numeric citations like `[1]`, not placeholder citations.
- Query-aware context compression kept condition starts but cut later `c)`/`d)` clauses under Qwen3 budget.
- Context filtering did not treat `không cần điều kiện CNTT` as an exemption query.
- Retake/eligibility queries exposed distracting Điều 9 subclauses.
- Giảng viên answer cleanup removed any line mentioning `học viên` and `dự thi`, including a real giảng viên duty.
- Frontend correctly avoided fake citation decoration, but lacked display-only cleanup for leftover placeholders.

## Fix Mapping
- Prompt contract: remove all `[n]` placeholders from Qwen3/system templates; use numeric examples `[1]`, `[2]`.
- Backend guard: normalize `[n1]`, `[n][1]`, `n [1]`; keep legitimate giảng viên duty lines.
- Retrieval: compact condition articles by a/b/c/d; prefer `(tiếp) 2. Điều kiện cần có`; narrow CNTT, retake, and exam eligibility contexts.
- Frontend: strip leftover placeholders for display and reject final answer replacement when it has placeholder citations.

## Unresolved Questions
- None.
