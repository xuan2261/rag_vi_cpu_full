---
phase: 11
title: "Config precedence unification"
status: complete
priority: P2
effort: 2-3h
dependencies: []
---

# Phase 11 — Config precedence unification

Finding: **M5 (MEDIUM)**. **DECIDED (validate 2026-05-30): option (A) — env `CTX_LEN` wins.**

## Overview
`core/model_initializer.py:146-149` sources `context_length` (`n_ctx`) from `app_config.json` (`get_app_config().get_setting("context_length")`), falling back to `config.CTX_LEN` only on error/empty. This contradicts the documented "single source of truth" (`core/config_values.py` `RAGConfig` env-based). Effect: editing `.env` `CTX_LEN` + reloading has NO effect on `n_ctx` while `app_config.json` holds a value.

## Decision (validate 2026-05-30) — env wins (option A)
Confirmed by user: **`CTX_LEN` (env / `RAGConfig`) is authoritative**; `app_config.json` `context_length` is only a fallback used when env is unset/default. Restores the documented "single source of truth". Implement option (A) below; the (B) runtime-wins branch is dead. Call out in the PR that any deployment currently relying on an `app_config.json` `context_length` that differs from env will see `n_ctx` change to the env value (memory/context-size impact) — flag before merge.

## Requirements (assuming user picks a direction)
- Precedence is explicit, documented, and consistent for `n_ctx` (and any sibling settings with the same dual-source pattern).
- A test pins the chosen precedence so it cannot silently drift.

## Architecture
Data flow: `load_llm` builds `llama_kwargs["n_ctx"]` (`model_initializer.py:162-164`) from `context_length` resolved at `:145-149`. Fix per decision:
- (A) env wins: resolve `context_length = config.CTX_LEN`, use `app_config` only when env is unset/default.
- (B) runtime wins: keep current order but make the precedence explicit + documented, and ensure `reload()` of env does not falsely imply it changes `n_ctx`.

## Related Code Files
**Modify:**
- `core/model_initializer.py:145-149` — implement the confirmed precedence explicitly.
- `docs/` / `CLAUDE.md` "single source of truth" wording — align with the decision (esp. if (B)).
**Read for context:**
- `core/config_values.py:222-226` (`reload`), `core/app_config.py` (`get_setting`).
**Create:**
- `tests/test_context_length_precedence.py`

## Implementation Steps
1. **Decision recorded (validate 2026-05-30): env `CTX_LEN` wins (option A)** (see Decision section above) — proceed.
2. **(TDD first)** Write `tests/test_context_length_precedence.py`:
   - (A) `test_env_ctx_len_wins_over_app_config` — set `CTX_LEN` + a different `app_config` value → resolved `n_ctx` == `CTX_LEN`.
   - OR (B) `test_app_config_overrides_env_ctx_len` — resolved `n_ctx` == app_config value.
   - `test_falls_back_when_primary_unset` — primary source unset → uses the other.
   Run → fail (for whichever direction differs from current behavior).
3. Implement the precedence; update docs wording.
4. Run `pytest tests/test_context_length_precedence.py -v` → green; run model-init regression.

## Todo List
- [x] Decision recorded (validate 2026-05-30): env-wins (option A)
- [ ] Write failing precedence test for chosen direction
- [ ] Implement explicit precedence in model_initializer
- [ ] Align docs/CLAUDE.md wording
- [ ] Green test + regression

## Success Criteria
- `n_ctx` follows the confirmed precedence deterministically; docs match; test pins it; full suite green.

## Risk Assessment
- **Likelihood Low / Impact Med:** flipping to env-wins could change `n_ctx` for a deployment relying on the current app_config value → unexpected model context size / memory. Mitigation: confirm with user; if (A), note that existing `app_config.json` context_length becomes a fallback and call out the behavior change in the PR.
- **Decision guard:** this is a business/config decision — do NOT default to YAGNI-minimal and silently strip the app_config path; surface both options.
