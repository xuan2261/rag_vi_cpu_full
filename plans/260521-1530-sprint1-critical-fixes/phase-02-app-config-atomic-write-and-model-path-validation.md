# Phase 02 — Atomic `app_config.json` Write + Model-Path Validation at Sink AND Source

**Created:** 2026-05-21
**Status:** pending
**Priority:** Critical (production blocker)
**Closes:** Critical-4 (corruption resets to defaults), path-injection escalation (post-restart RCE-class)
**TDD:** Yes

**Red Team note (accepted):** Original draft bundled four concerns — atomic-write, last-known-good backup, validator move to `core/path_safety.py`, lock-through-write — into one phase. Backup is recovery, not atomicity; move + import shim is a Sprint-3 refactor with no third-party callers (`_validate_model_path` is `_`-prefixed, single-file consumer). Both cut. This phase ships only the Critical-4 root cause + sink/source path validation.

## Context Links

- Overview: `sprint1-critical-fixes-production-blocking-tdd-overview.md`
- Vulnerable sink: `core/app_config.py:188-190` (`save_config`), `:308-347` (`set_setting` releases lock before write — see Step 6 step 4 + Red Team note about RLock re-entry)
- Vulnerable source 1: `core/app_config.py:308` (`set_setting` accepts any value via `setattr`; whitelist + per-key validators needed for path keys)
- Vulnerable source 2: `index_and_run.py:111-126` (startup trusts `saved_llm_path` after only `Path.exists()`)
- Existing primitive: `routes/models.py:25` — `_validate_model_path` (containment check vs `LLM_MODELS_DIR` / `EMBEDDING_MODELS_DIR`)

## Overview

Two coupled defects → one attack chain that survives restart:

1. `save_config` does `open(path,'w') + json.dump` (no tmp+`os.replace`, no fsync). Crash mid-write → corrupt JSON.
2. `load_config` swallows every exception, **silently resets to defaults**, then calls `save_config` to **overwrite the corrupt file with empty defaults** → all tuned production config (KB-router thresholds, model paths) lost.
3. `set_setting` does NOT validate **any** model path (`llm_model_path`, `embedding_model_path`, `reranker_model_path`). Combined with `index_and_run.py:111-126` trusting saved paths at startup with only `Path.exists()` check → admin-token compromise persists across restart and loads attacker-controlled GGUF / safetensors.

**Cut from this phase (defer to Sprint 3 if needed):**
- `app_config.json.last-known-good` backup save/restore — recovery feature, not atomicity. Sprint 1 ships `ConfigCorruptedError` + no-auto-overwrite; admin restores manually if needed.
- Move `_validate_model_path` to `core/path_safety.py` + import shim — internal helper, no external callers, refactor riding the critical fix.

<!-- Updated: Validation Session 1 - reranker base-dir + module globals + /models/change branch -->

**Added by Validation Session 1 (Q1=A, Q2=A):**
- `core/config_values.py` MUST gain `self.RERANKER_MODELS_DIR = self.MODELS_DIR / "reranker"` (parallel to `LLM_MODELS_DIR` / `EMBEDDING_MODELS_DIR`). Reranker model files relocated into `MODELS_DIR/reranker/` to match the existing two-tier layout. Update `RERANKER_PATH` default and `mkdir(parents=True, exist_ok=True)` block accordingly.
- `index_and_run.py:99-106` MUST gain `_current_reranker_path = RERANKER_PATH` so the Step 8 globals-dispatch loop has a reranker target var.
- `routes/models.py /models/change` MUST gain an `elif req.model_type == "reranker":` branch that calls `_validate_model_path(..., RERANKER_MODELS_DIR, "RERANKER")` and triggers reranker reload (mirrors the existing `llm` / `embedding` branches at `:165-168`). Without this, the reranker validator path is unreachable from production HTTP and the Critical-4 path-injection chain remains open for the third model kind.

## Key Insights

- `_validate_model_path` already exists at `routes/models.py:25`, tested, correctly resolves and rejects non-containment. Reuse it directly via import — do **not** move it to `core/path_safety.py` this sprint (refactor riding the critical fix; helper is `_`-prefixed and has no external callers).
- Atomic write pattern is small (~15 LOC) — keep helpers private inside `core/app_config.py`. No need for a new `core/atomic_write.py` module for this sprint.
- The auto-reset-on-corruption behaviour is the silent-failure root cause. Replace with hard fail + admin-readable error. **Do NOT add `.last-known-good` backup** — recovery is a separate feature; admin restores from version control or filesystem snapshot when `ConfigCorruptedError` is raised.
- `set_setting` uses `setattr` blindly. Whitelist + per-key validators needed for `llm_model_path`, `embedding_model_path`, AND `reranker_model_path` (all three exist as path fields in `core/app_config.py:34-36`; original draft missed reranker, leaving the same path-injection chain open).
- Default-deny: any future `*_path` key must be added to `_VALIDATORS` explicitly; unknown `*_path` keys are rejected.

## Requirements

### Functional
- `save_config` writes to tmp file, fsyncs, atomically renames, fsyncs parent dir (POSIX) — no last-known-good backup written.
- `load_config` on parse failure: log error, raise `ConfigCorruptedError`, do **NOT** auto-overwrite. Admin restores manually.
- `set_setting("llm_model_path", X)`, `set_setting("embedding_model_path", X)`, `set_setting("reranker_model_path", X)` MUST validate via `_validate_model_path` — reject + return False otherwise.
- Any `*_path` key not in the whitelist is rejected (default-deny).
- Startup `index_and_run.py` MUST validate saved paths via `_validate_model_path` for **all three** model types before trusting them. On reject, MUST self-heal by overwriting the poisoned entry with the env-default (otherwise the rejected string survives every restart — see Red Team note in Step 8).
- Concurrent `set_setting` calls serialize correctly (lock held through file write — see Step 6 Red Team note about RLock re-entry).

### Non-functional
- Atomic write latency: < 50ms on local disk (single fsync)
- Admin-readable corruption notice in logs with file path + suggested repair steps
- Startup logs explicit confirmation that `RAGConfig().LLM_MODELS_DIR` matches `routes.models` module global (drift between the two sources defeats single-source-of-truth — see Step 6 step 5)

## Architecture

```
set_setting(key, value)
    │
    ├─ if key in MODEL_PATH_KEYS: _validate_model_path(value, base_dir, kind)  [reject if bad]
    │  if key endswith "_path" and not in MODEL_PATH_KEYS: reject (default-deny)
    │
    ▼
with self.lock:                                ← RLock; lock held through write
    setattr(...)
    save_config()
        │
        ▼
    write_atomic(path, content)
        ├─ tmp = path + ".tmp"
        ├─ open(tmp, 'w'), write, flush, fsync(fd)
        ├─ os.replace(tmp, path)
        └─ fsync_dir(path.parent)              ← POSIX only; Windows skips silently

load_config()
    │
    try: parse JSON → AppConfig
    except JSONDecodeError, OSError, ValueError as e:
        log("CONFIG_CORRUPTED", path, e)
        raise ConfigCorruptedError              ← do NOT auto-overwrite, no backup restore
                                                ← admin restores manually from VCS/snapshot

startup (index_and_run.py)
    │
    for kind in ("llm", "embedding", "reranker"):
        saved = app_config.get_setting(f"{kind}_model_path")
        if saved:
            try:
                _validate_model_path(saved, MODEL_DIRS[kind], kind.upper())
                _current_paths[kind] = saved
            except ValueError:
                log("STARTUP_REJECTED_PATH", saved)
                # SELF-HEAL: overwrite poisoned entry so it doesn't survive restart
                app_config.set_setting(f"{kind}_model_path", str(_env_default[kind]))
                _current_paths[kind] = _env_default[kind]
```

## Related Code Files

**Modify:**
- `core/app_config.py` (atomic write helper, no auto-default-on-corruption, no backup, validator dispatch in `set_setting` for `llm_model_path` + `embedding_model_path` + `reranker_model_path`, default-deny unknown `*_path`, lock held through write)
- `core/config_values.py` (add `RERANKER_MODELS_DIR` parallel to `LLM_MODELS_DIR` / `EMBEDDING_MODELS_DIR`; default `RERANKER_PATH = RERANKER_MODELS_DIR / "bge-reranker-v2-m3"`; add to mkdir block; verify `RAGConfig().*_MODELS_DIR` matches `routes/models.py` module global, add startup assertion)
- `index_and_run.py:99-128` (add `_current_reranker_path = RERANKER_PATH` global; validate saved paths for all three model kinds; self-heal on reject)
- `routes/models.py` `/models/change` POST handler (add `elif req.model_type == "reranker":` branch mirroring llm/embedding; call `_validate_model_path(..., RERANKER_MODELS_DIR, "RERANKER")` then reranker reload; update import block to include `RERANKER_MODELS_DIR`)

**Read for context (no edit):**
- `routes/models.py:25-90` (existing `_validate_model_path` — import and reuse, do NOT move)
- `core/path_safety.py` (defence-in-depth helpers)

**Cut from this phase (deferred to Sprint 3 if needed):**
- ~~`core/atomic_write.py` (NEW)~~ — keep helpers private in `core/app_config.py`; no module needed for ~15 LOC.
- ~~Move `_validate_model_path` from `routes/models.py` to `core/path_safety.py` + backward-compat shim~~ — internal `_`-prefixed helper, single-file consumer; refactor riding the critical fix is YAGNI.
- ~~`app_config.json.last-known-good` save/restore~~ — recovery feature, separate from atomicity. Sprint 1 ships fail-closed (`ConfigCorruptedError`); admin restores manually.

**Tests (NEW):**
- `tests/test_app_config_atomic_write_crash_safe.py`
- `tests/test_app_config_no_auto_default_on_corruption.py`
- `tests/test_set_setting_validates_model_paths.py` (covers llm + embedding + reranker, plus default-deny unknown `*_path`)
- `tests/test_startup_validates_saved_model_paths.py` (covers llm + embedding + reranker; covers self-heal-on-reject)
- `tests/test_set_setting_concurrent_no_truncation.py`
- `tests/test_model_dir_consistency_assertion.py` (RAGConfig vs routes/models module global)

## Implementation Steps (TDD)

### Step 1 — Failing test: atomic write survives crash
1. Write `tests/test_app_config_atomic_write_crash_safe.py::test_partial_write_does_not_corrupt_existing_file`
   - Pre-populate `app_config.json` with valid config A
   - Patch `json.dump` to raise after writing 50% of content
   - Call `save_config(B)` → expect failure
   - Read `app_config.json` → MUST equal A (unchanged), NOT truncated, NOT B-partial
2. Run → MUST fail (current code truncates first)

### Step 2 — Implement atomic write
1. Add `_write_text_atomic(path: Path, content: str)` to `core/app_config.py`:
```python
def _write_text_atomic(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    # fsync parent dir for durability of the rename (POSIX); skip on Windows where dir fsync is unsupported
    if os.name == "posix":
        dir_fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
```
2. Replace `save_config` body:
```python
def save_config(self) -> bool:
    try:
        content = json.dumps(self.config.to_dict(), indent=2, ensure_ascii=False)
        _write_text_atomic(self.config_file, content)
        return True
    except Exception as e:
        rag_logger.error("CONFIG", f"Atomic save failed: {e}")
        return False
```
3. Run test → MUST pass

### Step 3 — Failing test: no auto-default-on-corruption
1. Write `tests/test_app_config_no_auto_default_on_corruption.py::test_corrupted_file_does_not_silently_reset`
   - Write garbage to `app_config.json`
   - Call `AppConfigManager(config_file=path)` → MUST raise `ConfigCorruptedError`
   - File contents MUST be unchanged (still garbage, NOT defaults)
2. Run → MUST fail

### Step 4 — Remove auto-overwrite, raise on corruption
1. Define `class ConfigCorruptedError(Exception)`
2. In `load_config`:
```python
try:
    with open(self.config_file, encoding="utf-8") as f:
        data = json.load(f)
    self.config = AppConfig.from_dict(data)
except (json.JSONDecodeError, OSError, ValueError) as e:
    rag_logger.error("CONFIG", f"Corrupted config at {self.config_file}: {e}. "
                              f"Restore from VCS or filesystem snapshot.")
    raise ConfigCorruptedError(str(self.config_file)) from e
```
3. `__init__` does NOT call `save_config()` after load (remove the auto-overwrite line)
4. Run tests → MUST pass

**Red Team note (accepted):** Original draft proposed `.last-known-good` backup save+restore. Cut — recovery is a separate feature, atomicity is what closes Critical-4. Backup write itself was non-atomic (two failure modes in one window); admin manual restore from VCS is more reliable for Sprint 1.

### Step 5 — Failing test: `set_setting` validates ALL model paths + default-deny unknown `*_path`
1. Write `tests/test_set_setting_validates_model_paths.py`:
   - For each of `llm_model_path`, `embedding_model_path`, `reranker_model_path`:
     - `test_rejects_path_outside_{kind}_models_dir`: e.g. `set_setting("llm_model_path", "C:/Windows/foo.gguf")` → False; config unchanged
     - `test_rejects_path_with_traversal`: `"../../../etc/passwd"` → False
     - `test_accepts_valid_path_inside_{kind}_models_dir`: → True; config updated
     - `test_rejects_null_byte`: `"foo\x00.gguf"` → False
   - `test_default_deny_unknown_path_key`: `set_setting("some_new_path", "/tmp/x")` → False (default-deny)
2. Run → MUST fail

**Red Team note (accepted):** Original draft whitelisted only `llm_model_path` + `embedding_model_path`. `core/app_config.py:34-36` declares **three** path fields including `reranker_model_path`. The catch-all `setattr` branch at `:330` accepts the third, leaving the same path-injection chain open. All three MUST be in the validator dispatch.

### Step 6 — Add validator dispatch in `set_setting` (default-deny)
1. Import `_validate_model_path` directly from `routes.models` — do NOT move it.
2. In `core/app_config.py`, add module-level dispatch:
```python
from routes.models import _validate_model_path
from core.config_values import RAGConfig

_VALIDATORS: Dict[str, Callable[[Any], Any]] = {
    "llm_model_path":       lambda v: _validate_model_path(v, RAGConfig().LLM_MODELS_DIR, "LLM"),
    "embedding_model_path": lambda v: _validate_model_path(v, RAGConfig().EMBEDDING_MODELS_DIR, "EMBEDDING"),
    "reranker_model_path":  lambda v: _validate_model_path(v, RAGConfig().RERANKER_MODELS_DIR, "RERANKER"),
}
```
3. In `set_setting`, before `setattr`:
```python
if key.endswith("_path"):
    validator = _VALIDATORS.get(key)
    if validator is None:
        rag_logger.warning("CONFIG", f"Default-deny: unknown *_path key '{key}' rejected")
        return False
    try:
        value = str(validator(value))  # canonical resolved path
    except (ValueError, OSError) as e:
        rag_logger.warning("CONFIG", f"Rejected {key}={value!r}: {e}")
        return False
```
4. Hold lock through file write — move `save_config()` call back inside `with self.lock:`.

   **Red Team note (accepted):** `core/app_config.py:343-345` originally had a deliberate comment `# Save config outside of the lock to prevent deadlock`. The lock is a `threading.RLock` (`:135`), so same-thread re-entry is safe — including the existing `update_kb_router_thresholds` (`:269-274`) which already calls `save_config` inside the lock. Document explicitly that lock-through-write is safe under RLock for same-thread re-entry; cross-thread callers (none today) would need separate audit.

5. Add `tests/test_model_dir_consistency_assertion.py::test_RAGConfig_dirs_match_routes_models_globals`:
   - Confirm `RAGConfig().LLM_MODELS_DIR == routes.models.LLM_MODELS_DIR` after `init_model_dirs()`
   - Same for EMBEDDING and RERANKER
   - This catches drift between the two sources of truth (env-resolved RAGConfig vs runtime-initialised module global). On drift, validator may accept paths the loader rejects or vice versa — silent mis-validation.

6. Run all tests → MUST pass

### Step 7 — Failing test: startup validates saved paths (all three kinds) + self-heals on reject
1. Write `tests/test_startup_validates_saved_model_paths.py`:
   - For each kind in (`llm`, `embedding`, `reranker`):
     - `test_startup_rejects_saved_{kind}_path_outside_base`
       - Pre-populate `app_config.json` with `{f"{kind}_model_path": "C:/evil/foo.gguf"}` (file exists on disk inside that dir)
       - Reload `index_and_run` startup logic
       - Assert: rejected path is NOT loaded; env default is used; warning logged
       - **Self-heal assertion:** `app_config.get_setting(f"{kind}_model_path")` returns env default after startup, NOT the rejected string
     - `test_startup_accepts_valid_saved_{kind}_path`
   - `test_startup_does_not_re_warn_after_self_heal`: restart twice in a row; second startup logs no rejection warning (proves self-heal persisted)
2. Run → MUST fail

### Step 8 — Validate at startup + self-heal on reject
1. In `index_and_run.py:99-128`, declare the reranker target global next to the existing two:
```python
_current_llm_path = GGUF_PATH
_current_emb_path = EMB_MODEL_NAME
_current_reranker_path = RERANKER_PATH        # NEW: parallel to LLM/EMB
```

2. Replace the existing two-kind block at `:111-128` with:
```python
from routes.models import _validate_model_path
from core.config_values import RAGConfig
_cfg = RAGConfig()

_MODEL_KINDS = [
    ("llm",       _cfg.LLM_MODELS_DIR,       GGUF_PATH,       "_current_llm_path"),
    ("embedding", _cfg.EMBEDDING_MODELS_DIR, EMB_MODEL_NAME,  "_current_emb_path"),
    ("reranker",  _cfg.RERANKER_MODELS_DIR,  RERANKER_PATH,   "_current_reranker_path"),
]

for kind, base_dir, env_default, var_name in _MODEL_KINDS:
    saved = app_config.get_setting(f"{kind}_model_path")
    if not saved:
        continue
    try:
        validated = _validate_model_path(saved, base_dir, kind.upper())
        if Path(validated).exists():
            globals()[var_name] = str(validated)
            rag_logger.info("INIT", f"Loaded saved {kind} model path: {validated}")
        else:
            raise ValueError(f"path does not exist: {validated}")
    except (ValueError, OSError) as e:
        rag_logger.warning("INIT", f"Rejected saved {kind}_model_path={saved!r}: {e}")
        # SELF-HEAL: overwrite poisoned entry so it doesn't survive restart
        app_config.set_setting(f"{kind}_model_path", str(env_default))
        globals()[var_name] = str(env_default)
```

   **Red Team note (accepted):** Original draft only validated; if rejected path was a non-empty string, the existing `if not saved_llm_path: app_config.set_setting(...)` block at `index_and_run.py:122-126` did NOT fire → poisoned entry persisted across restarts forever, log spam infinitely. Self-heal is mandatory.

2. Run tests → MUST pass

### Step 9 — Failing test: concurrent set_setting no truncation
1. Write `tests/test_set_setting_concurrent_no_truncation.py`:
   - 8 threads call `set_setting(f"k{i}", "v")` 100x
   - After all complete, `app_config.json` parses cleanly + contains valid AppConfig (subset of keys)
2. Run → CURRENT may pass intermittently; reproduce failure with `os.replace` slowdown patched in
3. Confirmation: test runs N times in CI without flakes

### Step 10 — Hold lock through write
1. Already done in Step 6 step 4 (lock held through `save_config`). Confirm via test.
2. Document in code comment why lock-through-write is required (atomic-rename serialization).

### Step 11 — Wire reranker branch into `/models/change` (Validation Session 1, Q2=A)

<!-- Updated: Validation Session 1 - close validator end-to-end for reranker -->

1. Add to `core/config_values.py` (next to existing LLM/EMB):
```python
self.RERANKER_MODELS_DIR = self.MODELS_DIR / "reranker"
self.RERANKER_MODELS_DIR.mkdir(parents=True, exist_ok=True)
self.RERANKER_PATH = os.environ.get(
    "RERANKER_PATH", str(self.RERANKER_MODELS_DIR / "bge-reranker-v2-m3")
)
```
   Data-layout move: relocate the on-disk reranker model from `MODELS_DIR/bge-reranker-v2-m3` into `MODELS_DIR/reranker/bge-reranker-v2-m3` (one-shot mv at deploy time; document in `docs/deployment-guide.md`). Without the move, default `RERANKER_PATH` points at a directory the validator's containment check would still accept (parent is `RERANKER_MODELS_DIR`), so reads continue to work — but the move makes the layout symmetric with LLM/EMB.

2. In `routes/models.py`, extend the `/models/change` POST handler:
```python
elif req.model_type == "reranker":
    resolved = _validate_model_path(req.model_path, RERANKER_MODELS_DIR, "RERANKER")
    if not resolved.exists():
        return error_response(ErrorCode.NOT_FOUND, "Reranker model not found", status_code=404)
    load_reranker(str(resolved))      # mirror existing load_llm / load_emb invocation
    app_config.set_setting("reranker_model_path", str(resolved))
```
   Add `RERANKER_MODELS_DIR` to the import block at top of `routes/models.py`.

3. Add `tests/test_models_change_endpoint_accepts_reranker.py`:
   - `test_reranker_swap_validates_against_RERANKER_MODELS_DIR` — POST `/models/change` with valid reranker path → 200, `app_config.get_setting("reranker_model_path")` updated
   - `test_reranker_swap_rejects_path_outside_base` — POST with `C:/Windows/foo.bin` → 400; config unchanged
4. Run tests → MUST pass

## Todo List

- [ ] `_write_text_atomic` helper added (private to `core/app_config.py`)
- [ ] `save_config` uses atomic write
- [ ] Test `test_partial_write_does_not_corrupt_existing_file` passes
- [ ] `ConfigCorruptedError` defined
- [ ] `load_config` raises on corruption; does NOT auto-overwrite with defaults
- [ ] Test `test_corrupted_file_does_not_silently_reset` passes
- [ ] `_VALIDATORS` dispatch in `set_setting` covers llm + embedding + reranker
- [ ] Default-deny branch for unknown `*_path` keys
- [ ] `_validate_model_path` imported directly from `routes.models` (NOT moved)
- [ ] Tests for `set_setting` rejection (4 model-path × 3 keys + default-deny = 13) pass
- [ ] Test `test_RAGConfig_dirs_match_routes_models_globals` passes
- [ ] Startup validation in `index_and_run.py` covers all three model kinds
- [ ] Self-heal on reject (overwrite poisoned entry with env default)
- [ ] Tests `test_startup_validates_saved_model_paths` (3 kinds × 2 + 1 self-heal = 7) pass
- [ ] Concurrent test passes
- [ ] Lock held through `save_config` call (RLock; same-thread re-entry documented)
- [ ] `RERANKER_MODELS_DIR` declared in `RAGConfig`; `RERANKER_PATH` rooted under it; mkdir block updated; reranker model relocated on disk
- [ ] `_current_reranker_path` global declared in `index_and_run.py`
- [ ] `/models/change` reranker branch added; `tests/test_models_change_endpoint_accepts_reranker.py` passes (2 tests)
- [ ] Full pytest pass (no regression)

## Success Criteria

- ≥16 new tests across the 7 test files (4 atomic-write × 1 + corruption × 1 + sink validation × 13 + dir-consistency × 1 + startup × 7 + concurrent × 1 + reranker /models/change × 2 = floor 26, target ≥16 practical)
- Hand-run attack: corrupt `app_config.json`, restart → server logs error + raises `ConfigCorruptedError`; admin restores from VCS; service comes up cleanly
- Hand-run attack: `POST /config -d '{"llm_model_path": "C:/Windows/foo.gguf"}'` → 400 (or 200 with reject log); config file unchanged
- Hand-run attack: same for `embedding_model_path`, `reranker_model_path`, and any unknown `*_path` key (default-deny)
- Hand-run attack: with admin token, persist a poisoned path, kill process, restart → startup rejects path, falls back to env default, **AND overwrites the poisoned entry on disk**; second restart logs no rejection warning
- Hand-run: `POST /models/change -d '{"model_type":"reranker","model_path":"<valid>"}'` → 200, persisted; `<invalid>` → 400

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Atomic write tmp file accumulates on crash | Low | Low | `_write_text_atomic` removes tmp on next call (idempotent) |
| Windows dir-fsync unsupported (silently skipped) | Always | Low | Documented; macOS/Linux durability still OK |
| Validator import cycle (`routes.models` ↔ `core.app_config`) | Low | Medium | `routes.models._validate_model_path` is leaf; takes `base_dir` as arg |
| Lock held through write deadlocks if fsync slow | Low | Medium | fsync on local disk < 50ms; RLock allows same-thread re-entry; document deploy on local disk only |
| `RAGConfig.LLM_MODELS_DIR` drifts from `routes.models` module global | Medium | High | Startup assertion test (`test_model_dir_consistency_assertion`) fails fast; both must be derived from same env vars |
| Self-heal overwrites legitimate intentional path that happens to fail validation transiently | Low | Medium | Only triggers when validation raises; legitimate paths inside `*_MODELS_DIR` always validate; document in admin guide |

## Security Considerations

- Defence in depth: validate at HTTP route boundary (Sprint 3 Pydantic), at config sink (this phase), at startup source (this phase)
- Validator must be the SAME function in all places — single source of truth for "is this path safe"
- Reject errors logged but path NOT echoed to HTTP response (info disclosure — covered in Phase 05 for the `semantic_router` sink only; broader sweep deferred to Sprint 3)
- `_validate_model_path` MUST resolve symlinks before containment check (prevents NTFS junction bypass — verify `routes/models.py:25` already does so; if not, fix in this phase)
- All three model kinds (LLM, embedding, reranker) gated; default-deny on unknown `*_path` future keys means new path fields fail closed unless explicitly added to `_VALIDATORS`

## Next Steps

- Phase 03 (thread-safety) runs in parallel — different files
- Phase 06 verification: rerun the corruption + path-injection attacks
