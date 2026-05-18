# Phase 02: Frontend Markdown Structure Normalization

## Context Links

- Plan: [plan.md](./plan.md)
- Frontend research: [research/frontend-render-follow-up.md](./research/frontend-render-follow-up.md)
- Existing renderer: `static/index.html`
- Existing tests: `tests/test_streaming_final_render.py`

## Overview

- Priority: High
- Status: Completed
- Goal: Improve readability for multi-institution and alpha-enumerated answers without changing backend answer content.

## Key Insights

- Query 1 renders as one flat `<ul>` with institution headings as bullets.
- Query 3 renders each institution group as one long `<li>` with `a)/b)/c)/d)` text collapsed.
- Marked.js does not treat `a)` as list syntax.

## Requirements

- Add frontend pre-Markdown normalizer before `marked.parse()`.
- Convert known institution heading bullets to Markdown headings.
- Convert standalone alpha labels into bullets with bold labels.
- Add compact CSS for answer headings.
- Do not alter citation markers.
- Do not add new JS build tooling.

## Architecture

Keep formatting ownership in `formatAssistantAnswer()`. Add one helper near existing citation helpers:

```js
function normalizeAnswerMarkdownStructure(content) {
  // line-based, presentation-only markdown cleanup
}
```

Call order:

```js
processedContent = normalizeCitationPlaceholdersForDisplay(processedContent, citations);
processedContent = normalizeAnswerMarkdownStructure(processedContent);
let htmlContent = marked.parse(processedContent);
```

## Related Code Files

- Modify: `static/index.html`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps

1. Add `normalizeAnswerMarkdownStructure(content)`.
2. Heading conversion rule: full-line `- **TRƯỜNG SQ/ĐH**`, `- **HV CHUYÊN NGÀNH**`, `- **TRƯỜNG CĐ**` -> `### ...`.
3. Alpha conversion rule: full-line `a) Bằng cấp: ...` -> `- **Bằng cấp:** ...` for `a` through `h`.
4. Add CSS for `.answer-content h3` and first heading margin.
5. Update Phase 1 xfail desired-state tests to pass.
6. Run JS syntax and targeted pytest.

## Todo List

- [x] Add structure normalizer helper.
- [x] Add call before `marked.parse()`.
- [x] Add heading CSS.
- [x] Update MHTML/fixture tests for query 1 and query 3.
- [x] Verify no citation marker corruption.

## Completion Evidence

- Targeted pytest passed as part of validation: `75 passed, 1 skipped`.
- Code review re-check found no blockers.

## Phase Tests

```bash
node --check - < extracted-inline-script.js
python -m pytest tests/test_streaming_final_render.py -q
```

If project keeps inline JS extraction test, use:

```bash
python -m pytest tests/test_streaming_final_render.py::test_static_index_inline_javascript_syntax -q
```

## Success Criteria

- Query 1 fixture renders at least 3 section headings.
- Query 3 fixture renders condition items as separate list items.
- No `<li>` contains collapsed `a).*b).*c).*d)` sequence.
- Existing citation decoration still works.

## Risk Assessment

- Risk: converting inline legal `a)` text. Mitigation: only match line start.
- Risk: missing heading variants. Mitigation: start with observed headings only; extend later with artifacts.

## Security Considerations

- Keep DOMPurify sanitize before any HTML injection that includes user/model content.
- Helper outputs Markdown text, not raw HTML.

## Next Steps

- Phase 3 makes post-HTML decoration DOM-safe and fixes citation card numbering edge cases.
