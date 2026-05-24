# Sprint 4 Phase 00 — Atomic IO Helper Prep

**Created:** 2026-05-21 (added by validation session)
**Status:** pending
**Priority:** Sprint 4 prep (unblocks Phase 01 + Phase 02)
**Closes:** Validation contradiction — Phase 01 Step 9 referenced a helper that Phase 02 had not yet shipped
**TDD:** Yes

## Context Links

- Validation Log Q1 in `sprint4-kb-routing-calibration-descriptor-precompute-tdd-overview.md` — chose "Phase 0 prep step" over phase reordering / inline duplication
- Original red-team finding: [[F-AD-1]] — Sprint 1 P2 atomic-write helper is module-private to `core/app_config.py`; cannot be imported

## Overview

Phase 01 (calibration report persistence, Step 9) AND Phase 02 (descriptor write, Step 1.5) BOTH need an atomic text-write primitive (tmp + fsync + os.replace). The Sprint 1 P2 helper is module-private. This phase ships ONE shared module both phases import, so the dependency is satisfied before Phase 01 runs.

Net: ~15 LOC of helper + 2 tests, in its own micro-PR. Lands first; everything else is unchanged.

## Key Insights

- Single module: `core/_atomic_io.py` (leading underscore signals "internal utility, not public API")
- Synchronous, no asyncio (callers run in worker threads or admin handlers)
- `os.replace` is atomic on POSIX AND on Windows ≥ Vista; we don't need platform-specific branching
- Use `tempfile.NamedTemporaryFile(dir=parent_dir, delete=False)` so the temp lives on the same filesystem as the target (cross-fs `os.replace` raises `OSError`)
- `os.fsync` on the temp file BEFORE replace (durability against crash mid-replace)
- Optional `os.fsync` on the parent directory file descriptor on POSIX for full durability — best-effort, swallow `OSError` on Windows

## Requirements

### Functional
- New module `core/_atomic_io.py`
- Exports `_write_text_atomic(path: str | os.PathLike, text: str, *, encoding: str = "utf-8") -> None`
- Behaviour:
  1. Create temp file in the same directory as `path`
  2. Write `text` (encoded), `flush()`, `os.fsync(tmp.fileno())`
  3. Close temp
  4. `os.replace(tmp.name, path)`
  5. Best-effort fsync of parent directory on POSIX
- On any exception during write/fsync: delete the temp file and re-raise (no partial files left)

### Non-functional
- No new dependencies (stdlib only: `os`, `tempfile`)
- No threading primitives — callers own their own locking
- Module-level constants only; no class needed

## Architecture

```
_write_text_atomic(path, text)
    │
    ├─ parent = dirname(path)
    ├─ tmp = NamedTemporaryFile(dir=parent, delete=False, mode="w", encoding="utf-8")
    ├─ try:
    │      tmp.write(text)
    │      tmp.flush()
    │      os.fsync(tmp.fileno())
    │      tmp.close()
    │      os.replace(tmp.name, path)
    │      try: fd = os.open(parent, os.O_RDONLY); os.fsync(fd); os.close(fd)
    │      except OSError: pass        # Windows / no-op
    │  except:
    │      tmp.close(); os.unlink(tmp.name); raise
```

## Related Code Files

**Create:**
- `core/_atomic_io.py` (~25 LOC including docstring)

**Tests (NEW):**
- `tests/test_atomic_io_write_text_atomic_basic.py`
- `tests/test_atomic_io_replaces_target_no_partial_on_crash.py`

## Implementation Steps (TDD)

### Step 1 — Failing test: basic write
1. `test_atomic_io_write_text_atomic_basic`:
   - tmpdir; call `_write_text_atomic(tmpdir/"out.json", '{"a":1}')`
   - Assert file exists, content matches, no `*.tmp*` siblings remain
2. Run → MUST fail (module does not exist)

### Step 2 — Implement core helper
1. Create `core/_atomic_io.py` per architecture diagram
2. Run → MUST pass

### Step 3 — Failing test: no partial file on crash
1. `test_atomic_io_replaces_target_no_partial_on_crash`:
   - Mock `os.replace` to raise `OSError("simulated crash")`
   - Pre-create `target.json` with `"old"`
   - Call `_write_text_atomic(target, "new")` → expect raise
   - Assert: target file still has `"old"` content (not partially overwritten)
   - Assert: no `tmp*` files left in directory
2. Run → MUST fail until cleanup branch lands

### Step 4 — Implement cleanup-on-error
1. Wrap write/replace in try/except; unlink temp on any exception
2. Re-raise the original exception
3. Run → MUST pass

### Step 5 — Smoke: re-run from Phase 01 / Phase 02 imports
1. `from core._atomic_io import _write_text_atomic` from a scratch script
2. Confirm import works (sanity)

## Todo List

- [ ] Create `core/_atomic_io.py` with `_write_text_atomic` (~25 LOC)
- [ ] Test: basic write end-to-end
- [ ] Test: no partial file on `os.replace` failure
- [ ] Confirm Phase 01 + Phase 02 can import without circular dependency
- [ ] Both new tests pass

## Success Criteria

- 2 new tests pass
- `core/_atomic_io.py` exists with `_write_text_atomic` exported
- No regression on existing tests
- Phase 01 Step 9 and Phase 02 Step 1.5 both reference this module (verified by grep when those phases land)

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Cross-filesystem `os.replace` raises `OSError` if temp dir differs | Low | Medium | `NamedTemporaryFile(dir=parent_dir)` keeps temp adjacent to target |
| Windows fsync on directory fd is unsupported | Certain on Windows | None | Wrap in try/except OSError; best-effort only |
| Concurrent writers to same path | Low (single admin) | Medium | `os.replace` is atomic; last writer wins by design — caller is responsible for serialising if ordering matters |

## Security Considerations

- No new attack surface — internal helper only
- Caller responsible for path validation (no path traversal checks here; that's the caller's job)

## Next Steps

- Phase 01 imports `_write_text_atomic` for calibration-report persistence
- Phase 02 imports `_write_text_atomic` for descriptor-vector persistence (used inside `set_descriptor_vector`)
