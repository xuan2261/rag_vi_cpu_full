---
phase: 3
title: Frontend Markdown Citation Rendering
status: completed
priority: P1
effort: 3h
---

# Phase 3: Frontend Markdown Citation Rendering

## Overview

Render Markdown first, then decorate citations so citation markup cannot break list parsing or source-card filtering.

## Implementation Steps

1. Remove pre-Markdown citation span injection.
2. Add DOM text-node citation decoration after sanitization and Markdown parsing.
3. Keep source cards filtered to citation numbers actually present and backed by citation objects.
4. Add complete-event guard so worse final structure does not replace a better streamed DOM.
5. Keep compact list CSS and inline citation refs.

## Success Criteria

- [x] `- Nội dung [1]` renders as `ul/li`.
- [x] `[3]` is not highlighted or shown as source when only 2 sources exist.
- [x] Inline JavaScript passes `node --check`.
