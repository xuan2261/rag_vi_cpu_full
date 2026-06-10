# Phase 06 — API Contract / Response Validation

## Context Links
- `routes/api_v1.py` error_response calls omitting status_code: `:241,291,300,307,325,332,507,529,555`
- `core/responses.py:175-199` (error_response returns plain dict unless status_code given)
- `routes/ask_streaming_handler.py:166-220` (tokens streamed pre-validation) vs `:241` (final validation gate)
- `core/error_handlers.py:117-126` (4xx APIError detail stringified, code→`HTTP_<status>`)
- `core/validation/hallucination_check.py:73-93` (token-overlap groundedness, no length gate)
- `core/retry_orchestrator.py:86` (fallback trigger)

## Overview
- Priority: P1 (Important + Minor)
- Status: pending
- Depends: Phase 01 (shares `core/responses.py` + status_code pattern).

## Key Insights
- Many api_v1 error paths return HTTP 200 with `success:false` because `status_code` is omitted.
- Global handler flattens structured `APIError.detail` (a dict) to `str(...)` and overwrites the code with `HTTP_<status>`,
  losing original `code`/`message`/`field`. Envelope also uses `correlation_id` (shape drift vs `responses.py` `request_id`).
- Streaming emits raw tokens before the validation gate; if validation replaces the answer (fallback/retry), the client
  already rendered the unvalidated text and only the final complete event differs — no explicit "replaced" signal.
- Groundedness is pure token-overlap with threshold 0.5 and no length gate, so a terse correct answer (few tokens) scores
  as ungrounded → retry replaces it with a raw context dump.

## Requirements
- api_v1 error endpoints return correct non-200 status (503/500/404 as appropriate).
- Raising `APIError` yields an envelope preserving original `code`/`message`/`field` (not a stringified dict).
- Streaming complete event carries a `final_action`/`replaced` flag when validation altered the answer; client contract documented.
- Terse correct answers are not replaced; genuinely ungrounded answers still caught.

## Related Code Files
- Modify: `routes/api_v1.py` (add explicit status_code to the 9 error_response calls)
- Modify: `core/error_handlers.py` (pass through dict detail: code/message/field)
- Modify: `routes/ask_streaming_handler.py` (emit replaced/final_action flag in complete event)
- Modify: `core/validation/hallucination_check.py` and/or `core/retry_orchestrator.py` (length gate / only-fallback-if-longer-and-more-grounded)
- Create: `tests/test_api_v1_error_responses_have_status_codes.py`
- Create: `tests/test_api_error_envelope_preserves_structured_detail.py`
- Create: `tests/test_streaming_complete_event_flags_replacement.py`
- Create: `tests/test_groundedness_retry_skips_short_answers.py`

## Implementation Steps
1. RED — `tests/test_api_v1_error_responses_have_status_codes.py`: drive each failing branch (KB manager unavailable →
   503, not-found → 404, internal → 500) via TestClient; assert actual HTTP status != 200. One test per scenario.
2. GREEN — add explicit `status_code=` to each of the 9 `error_response` calls per the intended semantics.
3. RED — `tests/test_api_error_envelope_preserves_structured_detail.py`:
   `test_api_error_4xx_preserves_code_and_message`: raise `APIError(400, "CUSTOM_CODE", "msg", field="f")` from a temp
   route; assert envelope `error.code == "CUSTOM_CODE"`, message preserved, not a stringified dict.
4. GREEN — in `error_handlers` 4xx branch, if `exc.detail` is a dict, read `code/message/field` from it instead of
   `str(...)`; keep path redaction on the message only. (Align envelope key naming where feasible without breaking 500 path.)
5. RED — `tests/test_streaming_complete_event_flags_replacement.py`:
   `test_complete_event_marks_answer_replaced_on_fallback`: drive a stream where validation forces fallback; assert the
   complete event includes `final_action`/`replaced is True`. `test_complete_event_no_flag_when_unchanged`.
6. GREEN — add the flag to the complete event payload when `final_action` is fallback/retry; document the client contract
   in the handler docstring (streamed text may be superseded by the complete event).
7. RED — `tests/test_groundedness_retry_skips_short_answers.py`:
   `test_terse_correct_answer_not_replaced`: short grounded answer → no fallback. `test_ungrounded_answer_still_replaced`.
8. GREEN — gate retry: skip very short answers (token-count floor) and/or only fall back when the retry candidate is
   longer AND scores more grounded than the original. Keep threshold value choices documented.
9. Blast radius — `pytest tests/ -v`; watch `test_*api_v1*`, `test_*error_handler*`, `test_*stream*`, `test_*hallucination*`, `test_*retry*`.

## Todo List
- [ ] api_v1 status-code failing tests → add status_codes
- [ ] APIError envelope failing test → pass-through dict detail
- [ ] Streaming replaced-flag failing tests → add flag + doc contract
- [ ] Groundedness short-answer failing tests → length gate
- [ ] Full suite green

## Success Criteria
- All four new test files pass; error responses carry correct status; structured detail preserved; terse answers retained.

## Risk Assessment
- Med: groundedness gating could let a genuinely ungrounded short answer through — counter-test (`ungrounded_still_replaced`) guards this; tune the floor conservatively.
- Med: changing 500-path code stays `INTERNAL_ERROR` (no internals leak); only 4xx detail pass-through changes.
- Low: status_code additions are additive to existing branches.

## Security Considerations
- 500 path must keep the generic message (no internals leak); only structured 4xx detail is surfaced.

## Next Steps
- Coordinate `core/responses.py`/`error_handlers.py` edits with Phase 01.
