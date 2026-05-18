---
phase: 5
title: Frontend Render Assertions
status: completed
priority: P2
effort: "0.75h"
---

# Phase 5: Frontend Render Assertions

## Overview
Add frontend defensive rendering so leftover placeholders do not leak to users and weaker complete events do not replace better streamed content.

## Requirements
- Functional: display cleanup for placeholder citations; reject final replacement with placeholders.
- Non-functional: keep Markdown parse before citation decoration.

## Architecture
Frontend text cleanup runs before Markdown parse; citation decoration still runs after Markdown/DOMPurify through DOM text-node traversal.

## Related Code Files
- Modify: `static/index.html`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps
1. Add `normalizeCitationPlaceholdersForDisplay()`.
2. Add `hasCitationPlaceholders()` guard to `shouldReplaceStreamingAnswer()`.
3. Remove orphan citation-only paragraphs after decoration.
4. Extend static frontend assertions.

## Success Criteria
- [x] Inline JS syntax check passes.
- [x] Static tests confirm placeholder display guard exists.
- [x] Source filtering remains based on valid numeric refs.

## Risk Assessment
Display cleanup must not hide backend faults permanently. Mitigation: backend tests still enforce normalized final answers and debug actions.
