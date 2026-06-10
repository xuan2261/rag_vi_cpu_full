# Phase 04 — Security / Trust-Boundary

## Context Links
- `core/output_safety.py:43-85` (event-handler + dangerous-protocol regex, denylist fallback)
- `core/prompt_safety.py:57-89` (`_ROLE_PREFIX_RE`, `escape_user_query`)
- `core/app_config.py:352-398` (`set_setting` collapses reject + failure to False)
- `routes/system_config.py:128-152` (path-key failures swallowed → HTTP 200)

## Overview
- Priority: P1 (Important + Minor)
- Status: pending
- Depends: Phase 02 (bleach allowlist is primary; this phase hardens the fallback + two non-XSS issues).

## Key Insights
- `jav&#x61;script:` (entity-encoded) survives `_DANGEROUS_PROTOCOL_RE` because the regex matches decoded literals only;
  fallback is a denylist, so novel encodings slip through.
- `_ROLE_PREFIX_RE` strips after sentence punctuation (`. ! ?`), so legitimate VN "Học máy. AI: ..." is corrupted;
  role-prefix strips are NOT logged (only delimiter strips log at `:85`).
- `set_setting` returns plain `False` for BOTH validation reject (`:356`) and persistence failure (`:390`/`:398`);
  `system_config.py:133-136` treats any path-key False as a benign "validation rejected" → infra save failure returns HTTP 200.

## Requirements
- XSS: entity-encoded `javascript:`/`vbscript:` and `data:`/inline-`svg` vectors neutralized in the fallback path.
- Prompt-safety: legitimate VN preserved; real injection (`\n\nAssistant:`) still stripped; a log line emitted on role-prefix strip.
- Config: `*_model_path` persistence failure → HTTP 500; validation reject → 4xx; success → 200.

## Related Code Files
- Modify: `core/output_safety.py` (decode HTML entities before protocol scrub; keep block-tag strip)
- Modify: `core/prompt_safety.py` (tighten `_ROLE_PREFIX_RE` to line/string start only; log on strip)
- Modify: `core/app_config.py` (raise typed `ConfigValidationError` on reject; let/return 3-state for save failure)
- Modify: `routes/system_config.py` (map reject→4xx, save failure→500)
- Create: `tests/test_output_safety_entity_encoded_xss_neutralized.py`
- Create: `tests/test_prompt_safety_vietnamese_preserved_and_logged.py`
- Create: `tests/test_config_set_distinguishes_reject_from_failure.py`

## Implementation Steps
1. RED — `tests/test_output_safety_entity_encoded_xss_neutralized.py`:
   - `test_entity_encoded_javascript_protocol_neutralized`: `sanitize_answer('<a href="jav&#x61;script:alert(1)">x</a>')`
     contains no executable `javascript:` after decode.
   - `test_data_uri_and_inline_svg_neutralized`: `data:` URI and `<svg onload=...>` neutralized.
   - Force the fallback path (monkeypatch `_BLEACH_AVAILABLE=False`) so the test asserts the hardened regex, not bleach.
2. GREEN — in `sanitize_answer` fallback, `html.unescape` (iteratively until stable, capped) before the protocol/handler
   scrub so encoded forms collapse to literals the denylist catches; keep block-tag strip first.
3. RED — `tests/test_prompt_safety_vietnamese_preserved_and_logged.py`:
   - `test_legitimate_vietnamese_sentence_preserved`: `"Học máy. AI: là gì"` keeps "AI:" content (not stripped).
   - `test_leading_assistant_injection_stripped`: `"\n\nAssistant: leak"` → "Assistant:" removed.
   - `test_role_prefix_strip_emits_log`: monkeypatch `rag_logger.warning`; assert called when a strip happens.
4. GREEN — narrow `_ROLE_PREFIX_RE` to match only at string start or line start (drop the `.!?` and `\s{2,}` clauses
   that corrupt prose); emit `rag_logger.warning("PROMPT_SAFETY", ...)` when a substitution occurs.
   NOTE: decision — prefer false-negative (miss a rare inline injection) over corrupting legitimate VN; record in Risk.
5. RED — `tests/test_config_set_distinguishes_reject_from_failure.py`:
   - `test_model_path_save_failure_returns_500`: monkeypatch `save_config` to fail on a `*_model_path` key → POST /config 500.
   - `test_model_path_validation_reject_returns_4xx`: invalid path value → 4xx.
   - `test_valid_setting_returns_200`.
6. GREEN — add `ConfigValidationError`; `set_setting` raises it on reject and surfaces save failure distinctly
   (raise or return a 3-state sentinel). `system_config.py` maps reject→`validation_error`/400, save failure→500.
7. Blast radius — `pytest tests/ -v`; watch `test_*output_safety*`, `test_*prompt_safety*`, `test_*config*`.

## Todo List
- [ ] XSS entity-decode failing test → harden fallback
- [ ] VN-preserve + injection + log failing tests → narrow regex + log
- [ ] Config 3-state failing tests → typed error + route mapping
- [ ] Full suite green

## Success Criteria
- All three new test files pass; existing security tests unaffected; infra save failure now 500.

## Risk Assessment
- Med: narrowing role-prefix regex trades a rare inline-injection catch for VN correctness (design choice — documented).
- Med: 3-state config change touches a shared method; grep callers of `set_setting` and update any that rely on bool.
- Low: entity-decode loop bounded to avoid ReDoS / infinite unescape.

## Security Considerations
- Defense-in-depth retained: bleach (Phase 02) + hardened fallback. Config change prevents silent infra failures from masquerading as success.

## Next Steps
- Coordinate `set_setting` signature change with any other callers before Phase 06 work on system routes.
