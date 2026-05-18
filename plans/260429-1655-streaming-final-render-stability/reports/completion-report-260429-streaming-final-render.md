# Completion Report: Streaming Final Render Stability

## Completed Changes
- Added baseline debug/MHTML report and artifact regression tests.
- Added backend final-answer contract:
  - raw stream, cleaned answer, final answer, and normalization actions are recorded in debug breakpoints;
  - leading citations move to sentence end;
  - bracket enumeration lines convert to bullets;
  - out-of-range citation refs are clamped to available sources;
  - question echo headings are removed;
  - `trưởng khoa` answers keep `các khoa giảng viên` source scope.
- Changed frontend rendering so Markdown is parsed before citation decoration.
- Added complete-event guard to avoid replacing a good streamed DOM with a worse final answer.
- Tightened retrieval formatting for exemption, retake, course-exam eligibility, giảng viên, and trưởng khoa query classes.
- Updated prompts to forbid using `[n]` as list numbering.

## Verification
- `python -m py_compile core\search.py core\text_processing.py routes\ask_streaming_handler.py` passed.
- `python -m pytest tests\test_quality_fixes_r3.py tests\test_search.py tests\test_streaming_final_render.py -q` passed: `52 passed`.
- Prompt and streaming focused tests passed: `18 passed`.
- `python -m pytest tests -q` passed: `471 passed, 1 skipped, 1 warning`.

## Remaining Manual Check
- Restart the server, hard reload the browser, run the 10-query regression set, and save a new MHTML capture.
- Expected browser outcome: no collapsed final answer, no `[n]` citation at sentence start, no fake `[3]..[8]` citation numbering, compact valid bullet rendering.
