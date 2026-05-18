# Frontend Render Follow-up Research

## Summary

Current browser verification passes hard gates, but formatting remains weak for multi-institution and alpha-enumerated answers. The best fix is frontend-only pre-Markdown normalization plus DOM-safe decoration. Avoid prompt churn and avoid backend formatting rewrites unless frontend rules become too broad.

## Key Findings

| Area | Finding | Primary Files |
|------|---------|---------------|
| Multi-institution answers | `- **TRƯỜNG SQ/ĐH**` renders as normal bullet, producing one flat `<ul>`. | `static/index.html` |
| Alpha enumerations | `a) b) c) d)` are not Markdown list markers and collapse into long list text. | `static/index.html` |
| Highlight nesting | Regex replacement after HTML parse can create nested `.highlight-term`. | `static/index.html` |
| Citation cards | Object citations work, but fallback/string citations can be renumbered after filtering. | `static/index.html` |
| MHTML tests | Current test reads root `*.mhtml` and asserts only weak structure. | `tests/test_streaming_final_render.py` |

## Recommendations

- Add `normalizeAnswerMarkdownStructure()` before `marked.parse()`.
- Convert known institution heading bullets to `###` headings.
- Convert line-start `a) Label: text` into `- **Label:** text`.
- Replace HTML-string term highlighting with DOM text-node decoration.
- Add `getVisibleCitationEntries()` for source cards to preserve original citation numbers.
- Strengthen MHTML artifact parser and fixture DOM assertions.

## Tests

- Query 1 fixture has at least 3 headings/sections.
- Query 3 fixture has condition items split, no `a).*b).*c).*d)` collapsed in one `<li>`.
- No `.highlight-term .highlight-term`.
- Answer using only `[2]` with string citations renders card id/display `[2]`.
- MHTML parser uses latest plan-scoped capture path.

## Risks

- Regex overreach. Mitigate by matching only full-line headings and line-start alpha markers.
- Adding browser dependency. Keep deterministic parser tests; make live browser tests optional if tooling unavailable.

## Unresolved Questions

- Whether preserving literal `a)/b)/c)/d)` labels is legally required. Default: not required; readability wins.
