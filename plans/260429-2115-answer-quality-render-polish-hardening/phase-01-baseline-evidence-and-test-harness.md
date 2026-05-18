# Phase 01: Baseline Evidence and Test Harness

## Context Links

- Plan: [plan.md](./plan.md)
- Latest regression JSON: `../260429-1735-qwen3-answer-quality-regression-hardening/reports/live-e2e-stream-results-260429.json`
- Latest browser verification: `../260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-verification-260429.md`
- Latest MHTML: `../260429-1735-qwen3-answer-quality-regression-hardening/reports/browser-render-capture-260429.mhtml`
- Existing tests: `tests/test_streaming_final_render.py`

## Overview

- Priority: High
- Status: Completed
- Goal: Make existing evidence testable before changing behavior.

## Key Insights

- Existing MHTML parser checks only `10 bubbles` and generic `ul` presence.
- Current capture proves no hard failures, but not enough structure quality.
- Plan must avoid live LLM as first feedback loop.

## Requirements

- Locate latest plan-scoped MHTML deterministically.
- Parse assistant bubbles with text, tags, refs, source cards, heading counts, nested highlight counts.
- Add fixture-level expected checks for query 1 and query 3.
- Preserve existing skips when artifacts are missing.

## Architecture

Artifact tests remain in `tests/test_streaming_final_render.py`. They should read saved artifacts and not start server/model. Parser should be simple `HTMLParser` or standard library email parser; no new runtime dependencies.

## Related Code Files

- Modify: `tests/test_streaming_final_render.py`
- Read: latest MHTML/JSON/verification reports
- Do not modify: application code in this phase

## Implementation Steps

1. Add helper `_latest_mhtml_capture()` that prefers `plans/**/reports/browser-render-capture-*.mhtml` sorted by mtime.
2. Extend `_AssistantBubbleParser` to collect bubble text, heading tags, nested highlight count, and collapsed alpha patterns.
3. Add test for query 1 baseline: current capture should show 10 bubbles, source cards for first answer, no placeholders.
4. Add expected-failing or xfail-marked test documenting desired future state: query 1 should have section headings after Phase 2.
5. Add expected-failing or xfail-marked test documenting desired future state: query 3 should split alpha conditions after Phase 2.
6. Ensure tests skip cleanly when MHTML artifact missing.

## Todo List

- [x] Add latest capture resolver.
- [x] Extend parser metrics.
- [x] Add baseline non-regression tests.
- [x] Add desired-state tests marked `xfail` until Phase 2.
- [x] Run targeted test file.

## Completion Evidence

- Targeted pytest passed as part of validation: `75 passed, 1 skipped`.
- Full pytest passed: `495 passed, 2 skipped`.

## Phase Tests

```bash
python -m pytest tests/test_streaming_final_render.py -q
```

## Success Criteria

- Existing capture is parsed from plan-scoped `reports/`, not root-only `*.mhtml`.
- Test output clearly distinguishes current baseline from desired structure.
- No app code changed.

## Risk Assessment

- Risk: brittle parser. Mitigation: assert broad structural facts and keep artifact skips.
- Risk: xfail tests hide future failures. Mitigation: remove xfail in Phase 2 when implementation lands.

## Security Considerations

- None; read-only artifact parsing.

## Next Steps

- Phase 2 implements frontend structure normalization and flips desired-state tests to passing.
