# Red-Team Report - 260429

## Scope
Validate the completed Qwen3 answer quality hardening against four failure risks: hidden placeholders, over-filtered context, context truncation, and UI hiding backend errors.

## Findings
- Hidden placeholder risk: mitigated. Prompt files no longer teach `[n]`; backend normalizes `[n1]`, `[n][1]`, and `n [1]`; live E2E and browser render both show 0 visible placeholder failures.
- Over-filtered context risk: mitigated for the 10-query set. CNTT answers use only Điều 7 CNTT exemption; ngoại ngữ keeps 5 cases; `thi lại` keeps Điều 9 khoản 2; `giảng viên nhiệm vụ` keeps all a-h duties.
- Context truncation risk: mitigated for long condition answers. `giảng viên chính` and `giảng viên ngạch khởi đầu` both keep 3 institution groups and key condition categories with valid citations.
- UI hiding backend errors risk: partially mitigated by design. Frontend strips placeholders defensively, but live E2E also validates raw final answers before render, so UI cleanup is not masking current backend failures.

## Evidence
- Live E2E: `reports/live-e2e-stream-results-260429.md`
- Browser render: `reports/browser-render-verification-260429.md`
- MHTML capture: `reports/browser-render-capture-260429.mhtml`

## Residual Risk
- Future model/prompt drift can reintroduce short or malformed answers after another restart; keep the 10-query regression in the release gate.

## Unresolved Questions
- None.
