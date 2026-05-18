# Phase 03: DOM-Safe Highlight and Citation Cards

## Context Links

- Plan: [plan.md](./plan.md)
- Frontend research: [research/frontend-render-follow-up.md](./research/frontend-render-follow-up.md)
- Frontend renderer: `static/index.html`

## Overview

- Priority: High
- Status: Completed
- Goal: Prevent nested highlight markup and preserve original citation numbers after source-card filtering.

## Key Insights

- Current term highlighting uses regex on HTML string after Markdown parse.
- Overlapping terms like `Phó giáo sư` and `Giáo sư` can create nested spans.
- Citation filtering works for object citations with `citation_number`, but fallback/string citations can be renumbered after filtering.

## Requirements

- Replace raw HTML term highlighting with DOM text-node decoration.
- Skip decoration inside `.citation-ref`, `.regulation-ref`, `.highlight-term`, `code`, `pre`.
- Add `data-citation-ref` to inline citation spans for robust tests.
- Add helper that returns visible citation entries with original numbers.
- Use shared entry helper in both normal and streaming source-card render paths.

## Architecture

Add helpers in `static/index.html` near citation helpers:

```js
function decorateTermsInHtml(htmlContent) { /* template + TreeWalker */ }
function getVisibleCitationEntries(content, citations) { /* preserve original number */ }
function renderCitationCards(entries) { /* optional small DRY helper */ }
```

Keep `filterCitationsForAnswer()` if needed for inline decoration. Use entries for source cards.

## Related Code Files

- Modify: `static/index.html`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps

1. Add DOM-safe `decorateTermsInHtml()`.
2. Replace existing `importantTerms.forEach(... htmlContent.replace ...)` block with the helper.
3. Add `data-citation-ref` to spans created by `decorateCitationRefsInHtml()`.
4. Add `getVisibleCitationEntries(content, citations)`.
5. Replace duplicated citation-card mapping in `createMessage()` and `sendMessageStreaming()` with number-preserving entries.
6. Add tests for nested highlight prevention and `[2]` citation-card preservation.

## Todo List

- [x] Implement DOM-safe term decorator.
- [x] Add inline citation `data-citation-ref`.
- [x] Implement visible citation entries helper.
- [x] Use entry helper in both render paths.
- [x] Add tests for nested highlight and citation numbering.

## Completion Evidence

- Targeted pytest passed as part of validation: `75 passed, 1 skipped`.
- Code review re-check found no blockers.

## Phase Tests

```bash
python -m pytest tests/test_streaming_final_render.py -q
```

Manual browser check after implementation:

```bash
python index_and_run.py
```

Then hard reload `http://127.0.0.1:8008/` and inspect query 2/9 citation cards.

## Success Criteria

- No `.highlight-term .highlight-term` in fixture/MHTML DOM.
- Answer with only `[2]` and two fallback citations renders one source card with `data-citation-id="2"`.
- Inline citation spans expose `data-citation-ref`.
- No regression in existing citation rendering.

## Risk Assessment

- Risk: DOM helper complexity in single HTML file. Mitigation: keep helper short and isolated.
- Risk: post-sanitize insertion. Mitigation: insert only fixed span wrappers around text nodes; do not insert unsanitized model HTML.

## Security Considerations

- DOMPurify remains mandatory before decoration.
- Citation titles used in attributes must remain escaped/sanitized.

## Next Steps

- Phase 4 adds backend observability so stream/final differences are explainable.
