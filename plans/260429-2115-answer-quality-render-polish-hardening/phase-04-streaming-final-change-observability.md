# Phase 04: Streaming Final Change Observability

## Context Links

- Plan: [plan.md](./plan.md)
- Backend research: [research/backend-answer-quality-follow-up.md](./research/backend-answer-quality-follow-up.md)
- Streaming handler: `routes/ask_streaming_handler.py`
- Normalizer: `core/text_processing.py`

## Overview

- Priority: Medium
- Status: Completed
- Goal: Make stream/final differences explainable without forcing exact equality.

## Key Insights

- Current regression reports `stream_final_changed` for 9/10 queries.
- Raw stream can include `<think>` blocks and pre-normalization content.
- Meaningful signal is `cleaned_answer != final_answer`, not raw-to-final difference.
- `_correct_truong_khoa_scope()` changes text but does not record an action.

## Requirements

- Add debug metadata for raw-to-clean and clean-to-final changes.
- Keep final normalization behavior unchanged unless tests reveal real bug.
- Record `corrected_truong_khoa_scope` when scope phrase is applied.
- Do not buffer all streaming output just to make visible stream equal final answer.

## Architecture

Streaming path already stores:

```py
raw_stream_answer
cleaned_answer
final_answer
normalization_actions
```

Add explicit booleans/counts to debug breakpoints and optionally final debug payload when `include_debug` is true:

```py
raw_to_clean_changed = raw_stream_answer.strip() != cleaned_answer.strip()
clean_to_final_changed = cleaned_answer.strip() != ans.strip()
```

Update `_correct_truong_khoa_scope()` to accept `actions` or return changed status.

## Related Code Files

- Modify: `routes/ask_streaming_handler.py`
- Modify: `core/text_processing.py`
- Modify: `tests/test_quality_fixes_r3.py`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps

1. Add helper or inline booleans in `create_streaming_response_generator()` after final normalization.
2. Include booleans in `llm_generation` and `response_complete` debugger breakpoints.
3. Change `_correct_truong_khoa_scope()` signature to record action with minimal call-site update.
4. Add test that scope correction action appears.
5. Add test that raw `<think>` stripping is classified separately from semantic final rewrite.

## Todo List

- [x] Add raw/clean/final change booleans to debug variables.
- [x] Add `corrected_truong_khoa_scope` action.
- [x] Add tests for action and change classification.
- [x] Ensure existing debug dashboard tolerates extra fields.

## Completion Evidence

- Python compile passed for changed Python files.
- Targeted pytest passed as part of validation: `75 passed, 1 skipped`.

## Phase Tests

```bash
python -m pytest tests/test_quality_fixes_r3.py tests/test_streaming_final_render.py -q
```

## Success Criteria

- Debug sessions explain why final differs from stream.
- Scope correction appears in `normalization_actions`.
- Existing final answers do not regress.

## Risk Assessment

- Risk: metric noise remains if external script still compares raw vs final. Mitigation: update regression report script in Phase 6 if present.
- Risk: signature change breaks callers. Mitigation: use optional `actions=None` default or return tuple carefully.

## Security Considerations

- Debug payload may include answer text already captured today. Do not add prompts or secrets.

## Next Steps

- Phase 5 adds targeted backend quality hardening for retrieval and legal references.
