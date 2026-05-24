# Sprint 3 Phase 02 — Pydantic Strict Schemas on Admin/Config Endpoints

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (admin-gated config injection + DoS via huge bodies)
**Closes:** D-M-4 (untyped Dict[str, Any] on config), D-M-5 (unbounded list on /performance/compare)
**TDD:** Yes

<!-- red-team 2026-05-21: api_schemas.py dropped; two-phase rollout; runtime route walk -->

## Context Links

- Defect 1 (untyped admin bodies, verified inventory):
  - `routes/system_config.py:33` — `POST /config` body `Dict[str, Any]`
  - `routes/system_config.py:72` — `POST /config/ui` body `Dict[str, Any]` (was missing from prior plan)
  - `routes/system_config.py:149` — `POST /config/import` body `Dict[str, Any]` (verify at impl)
  - `routes/models.py:215` — `POST /models/change` body `Dict[str, Any]` (verify at impl)
  - `routes/models.py:270` — `POST /performance/compare` body `List[str]` unbounded
- Existing per-route schema convention:
  - `AskReq` in `routes/ask.py:60`
  - `ClearHistoryRequest` in `routes/ask_session_endpoints.py:39`
- Sprint 1 Phase 02 added validation at `set_setting` sink — this phase adds the boundary layer.

## Overview

Untyped admin endpoints accept arbitrary keys/values. Combined with `set_setting`'s `setattr` (Sprint 1 narrowed for model paths only), other keys still pass through. Plus huge-list DoS (load 1M-entry array into memory before validation).

Adopt the **existing** per-route Pydantic convention. No central `core/api_schemas.py` — premature abstraction; only 4-5 endpoints affected.

## Key Insights

- Per-endpoint Pydantic models are the existing convention (`AskReq`, `ClearHistoryRequest` both live next to their routes).
- Use `Field(..., max_length=N, min_length=M)` for bounded lists/strings.
- Use `Literal[...]` for enum-like fields, but match prod values exactly (see Step 0).
- `extra="forbid"` is the goal but **rolled out in two phases** to avoid breaking the UI on unknown keys.
- Defence-in-depth: boundary Pydantic + sink `set_setting` validators (Sprint 1) + startup validation (Sprint 1).

## Two-Phase Rollout for `extra=...`

The straight `extra="forbid"` flip is risky if the frontend posts a stale key. Roll out via env flag:

| Phase | `STRICT_CONFIG_SCHEMA` | Behaviour on unknown key | Counter |
|---|---|---|---|
| Soft (default at ship) | `warn` | Pydantic `extra="ignore"`; emit WARNING log per unknown key + counter metric | `config_unknown_keys_total` |
| Hard (after one release with zero count) | `forbid` | Pydantic `extra="forbid"`; 422 | n/a |

`STRICT_CONFIG_SCHEMA` env restart is the rollback handle. The model-config helper looks up the env at module import and applies `extra="ignore"|"forbid"` accordingly.

## Requirements

### Functional
- Each admin POST endpoint with a body has a Pydantic body model defined in the same route file.
- Models initially ship with `extra="ignore"` + WARNING log + counter on unknown keys (controlled by `STRICT_CONFIG_SCHEMA=warn|forbid`, default `warn`).
- Lists have `max_length` (e.g. 10 for `/performance/compare`).
- Strings have `max_length` (e.g. 4096 chars for paths, 256 for keys).
- Enum-like fields use `Literal[...]` with prod-verified values.

### Non-functional
- 422 response includes which field failed (FastAPI default).
- No regression: existing valid requests still succeed.
- One env-restart rollback path.

## Endpoints In Scope (verified inventory)

| Route | File:line | Current body | New schema |
|---|---|---|---|
| `POST /config` | `routes/system_config.py:33` | `Dict[str, Any]` | `ConfigUpdateReq` |
| `POST /config/ui` | `routes/system_config.py:72` | `Dict[str, Any]` | `UIConfigUpdateReq` |
| `POST /config/import` | `routes/system_config.py:149` | `Dict[str, Any]` (verify) | `ConfigImportReq` |
| `POST /models/change` | `routes/models.py:215` | `Dict[str, Any]` (verify) | `ModelChangeReq` |
| `POST /performance/compare` | `routes/models.py:270` | `List[str]` unbounded | `CompareReq` |

**Out of scope (no `Dict[str, Any]` body today — verified empty):**
- `routes/logging_metrics_routes.py`
- `routes/debug.py`

If verification at impl time finds additional `Dict[str, Any]` admin bodies, add them inside this phase.

## Step 0 — Canonicalize `metric_type`

Prod write-path stores `tokens_per_sec`:
- `tests/test_model_performance_sqlite.py:94`
- `core/shared_store.py:78`

Read/check path uses `tokens_per_second`:
- `core/model_performance_tracker.py:287`

This is a pre-existing inconsistency that the new `Literal` MUST handle. Resolution before defining the schema:

1. Pick canonical: **`tokens_per_sec`** (write-path is the truth-of-record).
2. Update `core/model_performance_tracker.py:287` to use `tokens_per_sec`.
3. Add a transitional acceptance window — the `Literal` accepts BOTH spellings:
   ```python
   metric_type: Literal["response_time", "tokens_per_sec", "tokens_per_second", "throughput"]
   ```
4. Internally normalise both to `tokens_per_sec` immediately upon ingest.
5. Document the rename so the dual-spelling can be retired in a later sprint.

This is Step 0 because the schema cannot be locked until prod values are pinned.

## Architecture

```
BEFORE
─────
@router.post("/config")
async def update_config(updates: Dict[str, Any], _admin = Depends(require_admin)):
    for k, v in updates.items():
        app_config.set_setting(k, v)

AFTER
─────
class ConfigUpdateReq(BaseModel):
    model_config = ConfigDict(extra=_strict_mode())  # "ignore" or "forbid" via env
    llm_model_path: Optional[str] = Field(None, max_length=4096)
    embedding_model_path: Optional[str] = Field(None, max_length=4096)
    context_length: Optional[int] = Field(None, ge=512, le=131072)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    # ... explicit allowlist of all settable keys

@router.post("/config")
async def update_config(req: ConfigUpdateReq, _admin = Depends(require_admin)):
    if _strict_mode() == "ignore":
        _warn_on_unknown_keys(req, raw_body)  # bumps counter + logs
    for k, v in req.model_dump(exclude_none=True).items():
        # set_setting returns False ONLY on infra failures (lock, disk full, JSON-serialize).
        # Pydantic-shape errors are caught by FastAPI 422 boundary already.
        if not app_config.set_setting(k, v):
            raise HTTPException(500, "Settings update failed; check server logs")
```

`set_setting` semantics — per `core/app_config.py:308-353`, `False` indicates infrastructure failure (lock contention, disk-full, JSON-serialize error). It is NOT a "bad value" signal (Pydantic already rejected those). Map to **500**, not 400.

## Related Code Files

**Modify:**
- `routes/system_config.py` (Pydantic models for `/config`, `/config/ui`, `/config/import`)
- `routes/models.py` (Pydantic for `/performance/compare`, `/models/change` if untyped)
- `core/model_performance_tracker.py:287` (Step 0 normalisation)
- `core/config_values.py` (read `STRICT_CONFIG_SCHEMA` env, default `warn`)

**Do NOT create:**
- `core/api_schemas.py` — dropped. Use existing convention (per-route Pydantic models). Only 4-5 endpoints; centralisation is premature abstraction.

**Tests (NEW):**
- `tests/test_config_endpoint_rejects_unknown_keys.py` (covers warn-mode logging + forbid-mode 422)
- `tests/test_config_endpoint_rejects_oversized_strings.py`
- `tests/test_performance_compare_rejects_oversized_list.py`
- `tests/test_performance_compare_metric_type_accepts_prod_values.py` (covers tokens_per_sec / tokens_per_second / response_time / throughput)
- `tests/test_set_setting_infra_failure_returns_500.py` (mocks `set_setting` returning False)
- `tests/test_admin_endpoints_consistent_extra_forbid.py` (parametrized via runtime route walk)

## Implementation Steps (TDD)

### Step 0 — Canonicalize `metric_type` (see above)
1. Update `core/model_performance_tracker.py:287` to canonical spelling `tokens_per_sec`.
2. Add inline normalisation function for the dual-acceptance window.

### Step 1 — Failing test: unknown keys handled per env mode
1. `test_post_config_rejects_unknown_key_in_forbid_mode`:
   - `STRICT_CONFIG_SCHEMA=forbid`, POST `/config -d '{"random_key": "value"}'` (admin) → 422.
2. `test_post_config_logs_unknown_key_in_warn_mode`:
   - `STRICT_CONFIG_SCHEMA=warn` (default), same body → 200, WARNING log captured, `config_unknown_keys_total` counter +1.
3. Run → MUST fail (current code accepts silently).

### Step 2 — Define `ConfigUpdateReq` schema
1. Enumerate all currently-valid keys by reading `core/app_config.py::AppConfig` dataclass + `ModelSettings` + `UISettings`.
2. Build Pydantic model with explicit fields.
3. `model_config = ConfigDict(extra=_strict_mode())` where `_strict_mode()` reads `STRICT_CONFIG_SCHEMA` env.
4. Run tests → MUST pass.

### Step 3 — Failing test: oversized strings
1. `test_config_rejects_path_over_4096_chars`:
   - POST with `"llm_model_path": "x" * 4097` → 422 in both modes.

### Step 4 — Add `Field(..., max_length=4096)`
1. Apply to all string fields.
2. Run test → MUST pass.

### Step 5 — Failing test: list bounds
1. `test_performance_compare_rejects_list_over_10`:
   - POST `/performance/compare` with 11 model ids → 422.

### Step 6 — Pydantic for compare endpoint
1. `class CompareReq(BaseModel):
       model_ids: list[str] = Field(..., min_length=2, max_length=10)
       metric_type: Literal["response_time", "tokens_per_sec", "tokens_per_second", "throughput"]`
2. Normalise `tokens_per_second` → `tokens_per_sec` in handler.
3. Run tests → MUST pass.

### Step 7 — Drift-proof parametrized test (runtime route walk)
1. `test_admin_endpoints_consistent_extra_forbid`:
   - At test setup, walk `app.routes` from `core.app_factory.create_app()`.
   - Filter to admin POST/PUT/DELETE/PATCH (route's deps include `require_admin`).
   - For each route with a body, assert the body annotation is NOT `Dict[str, Any]`, NOT `List[Any]`, AND has Pydantic `model_config` with `extra="forbid"` when env set to forbid.
2. Drift-proof: any future admin route added without a strict schema fails this test automatically.

### Step 8 — Convert remaining endpoints
1. Apply schema for each fail.
2. Run test → MUST pass.

### Step 9 — `set_setting` infra failure → 500
1. `test_set_setting_infra_failure_returns_500`:
   - Patch `app_config.set_setting` to return False (simulates lock/disk error).
   - POST `/config` valid body → 500 with body containing `"Settings update failed; check server logs"`.
2. Run → MUST fail (today returns 400 "Invalid value"); fix handler; rerun → MUST pass.

### Step 10 — Backward compat smoke
1. Smoke-run existing test suite — old valid requests must still work in default `warn` mode.
2. If regression: schema is missing fields; review and extend.

### Step 11 — Warn → Forbid flip checklist (Validation Session 1, Q2)

The flip from default `warn` to `forbid` is **manual and gated by telemetry**, not automatic.

**Required gate before flipping `STRICT_CONFIG_SCHEMA=forbid` in prod:**
1. **7 consecutive days** of `config_unknown_keys_total == 0` in the WARNING log stream after Sprint 3 ships.
2. If any non-zero hit during the window → grep the log for the offending field name, locate the caller (frontend, ops script, internal tool), fix or whitelist the field in the Pydantic model, restart the 7-day window.
3. **30-day audit gate:** if after 30 calendar days the counter is still non-zero, do NOT flip blindly — open an audit ticket, identify legitimate vs stale callers, decide per-field.

**Flip procedure (one-restart rollback retained):**
1. Set `STRICT_CONFIG_SCHEMA=forbid` in env.
2. Restart server.
3. Smoke-test admin POST endpoints with known-good bodies → 200.
4. Smoke-test with deliberate unknown key → 422.
5. If a real caller breaks: revert env to `warn`, restart, file ticket to fix the caller.

**Documentation impact:** Update `INSTALLATION.md` after Sprint 3 ships with the env var description and flip recommendation.

## Todo List

- [ ] Step 0 — `metric_type` canonicalisation in tracker
- [ ] Endpoints inventoried via grep + verified at file:line
- [ ] Per-route Pydantic schemas defined (no central `api_schemas.py`)
- [ ] `STRICT_CONFIG_SCHEMA` env flag wired (default `warn`)
- [ ] Counter `config_unknown_keys_total` incremented on unknown key in warn mode
- [ ] All list/string fields bounded
- [ ] Drift-proof runtime route walk test
- [ ] `set_setting` False → 500
- [ ] Existing test suite green
- [ ] Step 11 flip checklist documented in `INSTALLATION.md` (post-ship action)

## Success Criteria

- ≥6 new tests; runtime-walk test covers all admin endpoints.
- Hand-run: random keys / oversized values / huge lists rejected (warn mode logs, forbid mode 422).
- Hand-run: setting `STRICT_CONFIG_SCHEMA=forbid` and restarting flips behaviour with no code change.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Frontend sends a stale unknown key after forbid flip | High | Medium | Default ship in `warn` mode; flip after one release with zero unknown-key counter |
| Schema rigidity blocks adding new fields | Medium | Low | PR template includes "schema update" checkbox |
| `Literal[...]` mismatch with prod values | Medium | Medium | Step 0 canonicalises before locking; dual-acceptance window |
| `set_setting=False` ambiguity (infra vs value) | Medium | Medium | Pydantic catches value errors; `set_setting` False reserved for infra → 500 |

## Security Considerations

- Defence in depth: this phase + Sprint 1 sink validation = two-layer protection.
- 422 error details echo invalid field names but NOT values (Pydantic default).
- Env-flag rollout means rollback is one restart, not a code revert.

## Next Steps

- Phase 03 may be merged into this phase as one PR for `routes/*` admin-route input hardening (see Phase 03 note).
- Phases 04, 05, 06 in parallel where file ownership permits.
