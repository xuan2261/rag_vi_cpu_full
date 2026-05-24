# Sprint 3 Phase 03 — DELETE /kbs/{kb}/documents Realpath Containment Fix

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (admin-gated cross-KB deletion)
**Closes:** D-M-2
**TDD:** Yes

<!-- red-team 2026-05-21: TOCTOU collapse; Step 4 audit cut to Sprint 4 -->

## Context Links

- Defect: `routes/knowledge_base.py:431-459` — `str(full_path).startswith(str(kb_data_dir))` with no `resolve()`
- Existing helper: `core/path_safety.py::safe_join` (correct realpath-based containment)

## Overview

Path-traversal sneaks past `startswith`-only check. With `kb_name="default"`, `kb_data_dir == DATA_DIR`, and `"data/../app_config.json".startswith("data")` is True. `unlink()` follows OS resolution → deletes outside `data_dir`. Admin-gated, so impact is internal abuse / token theft, not anonymous exploitation.

This phase **may merge into Phase 02 as one PR** for `routes/*` admin-route input hardening — both touch admin route files (Phase 02 owns `routes/system_config.py`, `routes/models.py`; this phase owns `routes/knowledge_base.py`). Coordinate ordering / branch ownership at impl start.

## Key Insights

- `safe_join` already exists and handles `..`, `%`-encoded, drive-letter, UNC, NTFS-junction.
- Just call it instead of writing a new check.
- Bonus: validate `kb_name` against `[a-z0-9_-]+` regex to refuse weird KB names.
- Collapse the `is_file()` + `unlink()` pair to single `try: unlink(); except OSError` to avoid TOCTOU and reduce 404-vs-400 info leak surface.

## Requirements

### Functional
- DELETE handler resolves `full_path` via `safe_join(kb_data_dir, file_path)`; rejects on `ValueError`.
- `kb_name` path param matches `[a-z0-9_-]{1,64}`.
- Single error code 400 for ALL failure modes (path traversal, non-existent file, permission error). No 404. No info leak distinguishing "exists outside dir" vs "doesn't exist".

### Non-functional
- No new dependency; reuse `path_safety`.
- Same error-message style as other rejected paths.

## Architecture

```
BEFORE
─────
full_path = kb_data_dir / file_path
if not str(full_path).startswith(str(kb_data_dir)):
    raise HTTPException(400)
full_path.unlink()

AFTER
─────
try:
    safe = safe_join(kb_data_dir, file_path)  # raises ValueError on traversal
    safe.unlink()                              # OSError on missing/permission/dir-not-empty
except (ValueError, OSError):
    raise HTTPException(400, "Invalid file path")
```

No `is_file()` pre-check. The `unlink` either succeeds or raises; both branches collapse to **400**. No way for an attacker to distinguish "file exists outside kb_data_dir" from "file doesn't exist" from "permission denied" — strict no info-leak.

## Related Code Files

**Modify:**
- `routes/knowledge_base.py:431-459` (DELETE handler only)

**Out of scope for Sprint 3 (file Sprint 4 ticket):**
- Audit other `kb_data_dir / `, `Path(...) / `, `os.path.join(...)` sites in `routes/knowledge_base.py` for `safe_join` coverage. Open-ended audit — track as Sprint 4 ticket: "audit `routes/knowledge_base.py` Path constructions for `safe_join` coverage".

**Tests (NEW):**
- `tests/test_kb_document_delete_rejects_dot_dot_traversal.py`
- `tests/test_kb_document_delete_rejects_url_encoded_traversal.py`
- `tests/test_kb_document_delete_rejects_absolute_path.py`
- `tests/test_kb_document_delete_rejects_unc_path.py`
- `tests/test_kb_name_param_rejects_special_chars.py`
- `tests/test_kb_document_delete_succeeds_for_valid_path.py`

## Implementation Steps (TDD)

### Step 1 — Failing tests for traversal vectors
1. Six tests covering: `..`, `%2e%2e`, `/etc/passwd`, `\\\\server\\share`, special-char `kb_name`, valid path.
2. All non-valid cases assert response is **400** (not 404, not 422-with-detail-leak).
3. Run → MUST fail (current code allows traversal).

### Step 2 — Replace startswith with safe_join
1. `from core.path_safety import safe_join`.
2. Wrap `safe_join(...)` and `unlink()` together in single `try` block; catch `(ValueError, OSError)` → 400.
3. Run tests → MUST pass.

### Step 3 — kb_name validation
1. Add Pydantic regex constraint or local check at handler entry: `[a-z0-9_-]{1,64}`.
2. Test `test_kb_name_param_rejects_special_chars` passes.

## Todo List

- [ ] 6 tests written, failing
- [ ] DELETE handler uses `safe_join` + collapsed try/except
- [ ] `kb_name` regex applied
- [ ] All failure paths return single 400 (no 404 / no info-leak)
- [ ] Tests pass
- [ ] Sprint 4 ticket filed for `routes/knowledge_base.py` path-construction audit

## Success Criteria

- All 6 tests pass.
- Hand-run: `curl -X DELETE -H "Authorization: ..." '/kbs/default/documents?file_path=../app_config.json'` → 400.
- No file outside `kb_data_dir` deletable.
- Response body never reveals whether path resolved outside dir vs missing vs permission denied.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Legit absolute path inside `data_dir` rejected | Low | Low | `safe_join` preserves intra-dir absolute paths |
| Vietnamese filename rejected by `kb_name` regex | Low | Medium | `kb_name` is identifier, not display name; documented |
| Collapsed 400 hides legit "file not found" UX cue | Low | Low | Operator console / logs still show distinct reason |

## Security Considerations

- Admin-gated, but defence-in-depth still required (token compromise / insider).
- Single 400 across all failure modes is the correct trade — info-leak risk > UX cost.

## Next Steps

- May merge into Phase 02 PR (both touch admin routes).
- File Sprint 4 ticket: full `routes/knowledge_base.py` path-construction audit.
