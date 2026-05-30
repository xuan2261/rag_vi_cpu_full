# Security/Boundary Adversarial Review — HVHQ RAG Assistant

**Scope:** core/{auth,path_safety,output_safety,prompt_safety,upload_safety,rate_limit,error_handlers,sse_concurrency,_atomic_io,atomic_write}.py + core/validation/*
**Context:** internal naval-academy LAN tool, offline CPU, single-worker default, FastAPI. All mutation routers confirmed admin-gated (`Depends(require_admin)`); bleach 6.2.0 confirmed installed; frontend adds DOMPurify. These dampen real-world severity.

## Summary
No outright auth bypass or unauthenticated path escape found. Real risks are data-integrity (atomic-write race), defense-in-depth degradations (XSS fallback, prompt role-strip), info leak (OSError paths in 4xx), and claimed-but-absent path checks (ADS/reserved names).
Counts: CRITICAL 0 · HIGH 2 · MEDIUM 5 · LOW 8.

---

## HIGH

### H1 — Atomic write uses fixed `.tmp` name → concurrent/multi-process corruption; safe impl is dead code
`core/atomic_write.py:5` `tmp = path.with_suffix(path.suffix + ".tmp")` — deterministic temp name.
In use by `core/app_config.py:134`, `core/analytics_store.py:28`, `core/model_performance_tracker.py:16`.
**Attack/failure:** two concurrent writers to the same target (e.g. multi-worker `WEB_CONCURRENCY>1`, or cross-process app_config writes) both open the same `*.tmp`; B truncates A's temp, A's `os.replace` may publish B's partial content, and each `except` branch can `unlink()` the other's temp → lost/corrupt `app_config.json`. `app_config.save_config` holds an in-process `RLock` (`app_config.py:174,234`) so single-worker is safe, but analytics_store/model_performance_tracker have no such guarantee, and the RLock does nothing across processes.
**Aggravator:** the genuinely-safe implementation `core/_atomic_io.py` (uses `tempfile.NamedTemporaryFile` → unique name) is **imported nowhere** — dead code.
**Fix:** delete `atomic_write.py` and route all callers to `_atomic_io._write_text_atomic` (unique temp via `NamedTemporaryFile(dir=parent, delete=False)`); or make `atomic_write` mint a unique suffix (`f".{os.getpid()}.{uuid4().hex}.tmp"`). Severity drops to MEDIUM under enforced single-worker.

### H2 — Server XSS boundary silently degrades to a bypassable regex when bleach is absent; bleach not pinned
`core/output_safety.py:16-21,67-76`. Primary path uses `bleach.clean` (robust, present today). But bleach is **not declared in any tracked requirements file** (only `requirements-optional.txt` exists, no bleach; no root `requirements.txt`). A redeploy/fresh env without bleach silently activates the regex fallback.
**Fallback bypasses (bleach absent):**
- Non-block tags survive — fallback only strips `script/iframe/style/object/embed/applet`. `<img src=x ...>` is never removed.
- Event-handler regex `_EVENT_HANDLER_RE` (`:37`) requires `\s+on...`; a non-space separator slips through: `<img src=x/onerror=alert(1)>` keeps `onerror` (preceded by `/`, not whitespace) → executes.
- `_DANGEROUS_PROTOCOL_RE` (`:41`) only deletes the literal scheme token; internal-whitespace/entity tricks (`java\tscript:`) are not normalized (mXSS).
**Real severity:** MEDIUM today (bleach present + frontend DOMPurify at `static/index.html:2971`), HIGH if bleach removed and any consumer trusts the server output as authoritative (its own docstring claims it is).
**Fix:** pin `bleach` in a hard requirements file and assert availability at boot (fail-fast or loud WARN), or HTML-escape-by-default in the fallback instead of allowlist-strip.

---

## MEDIUM

### M1 — `safe_join` omits NTFS-ADS (colon) and reserved-device checks its docstring claims
`core/path_safety.py:88-134`. Docstring (`:75` in debug.py, module header) claims ADS/device coverage, but `safe_join` never rejects `:` nor `CON/PRN/...` (only `safe_filename` does, `:68,:79`).
**Attack:** `routes/knowledge_base.py:478` calls `safe_join(kb_data_dir, rel_path)` with `file_path` query param that did **not** pass `safe_filename`. An admin can send `?file_path=doc.txt:$DATA` (ADS) or a reserved name; the colon/device passes safe_join (joined under base, `is_relative_to` true) and reaches `unlink()`. Admin-gated → limited blast radius, but the advertised protection is absent.
**Fix:** in `safe_join`, reject `":"` in any segment and apply `_WINDOWS_RESERVED_RE` per path component, matching `safe_filename`.

### M2 — 4xx error details leak server filesystem paths
`core/upload_safety.py:149` `detail=f"Cannot create file: {e}"` (and `:117` `Invalid filename: {e}`). `error_handlers.py:98-105` passes 4xx `detail` through verbatim. On Windows an `OSError` str is e.g. `[Errno 13] Permission denied: 'C:\\...\\data\\kb\\file'` → absolute server path disclosed to the caller.
**Fix:** return a generic 400 message; log `{e}` server-side only (the 5xx path already does this correctly).

### M3 — Zip-bomb validator trusts forgeable central-directory sizes
`core/upload_safety.py:59-91`. `info.file_size`/`compress_size` come from the zip central directory, which a crafted archive can under-report. A true bomb declares tiny `file_size` → ratio and `MAX_TOTAL_SIZE` checks pass; the actual decompression bomb detonates later in the docx/indexing reader, not here.
**Fix:** decompress entries through a byte-capped reader (`zf.open(info)` + bounded `read`) and count real output, or cap members and decompress-on-validate.

### M4 — Prompt role-prefix stripping defeated by newline-collapse ordering
`core/prompt_safety.py:65-76`. Newlines are collapsed to spaces (`:66-67`) **before** `_ROLE_PREFIX_RE` (`:51`, `MULTILINE`) runs. With no newlines left, `^` only matches string start, so an injected `... System: leak` mid-query survives. Defense is effectively start-of-string only.
**Fix:** run `_ROLE_PREFIX_RE` before collapsing newlines, or match role prefixes anywhere (drop `^`/anchor on sentence boundaries). Real impact LOW (doc-QA, no tools/secrets) but the control is largely inert as written.

### M5 — `escape_user_query` delimiter match is case-sensitive and exact
`core/prompt_safety.py:34-49,70-72`. `marker in out` is exact; `[INST]` ≠ `[inst]`/`[ INST ]`, `### Instruction:` ≠ `### instruction:`. Low practical impact (chat templates are themselves usually exact-case), but the allowlist gives a false sense of completeness.
**Fix:** normalize case for matching, or document that only canonical-case templates are covered.

---

## LOW / Informational

- **L1 `constant_time_equal` non-ASCII → 500, not 403.** `core/auth.py:68` `hmac.compare_digest` on `str` raises `TypeError` for non-ASCII presented tokens (Starlette decodes header bytes to str). Unhandled → generic 500 (distinguishable from 403). No bypass. Fix: `.encode("utf-8")` both operands before compare.
- **L2 `MAX_ADMIN_TOKEN_LEN` truncation ceiling.** `core/auth.py:60-72` compares only first 256 chars then length-equality. A >256-char admin token effectively ignores chars 257+. Impractical (256 chars is ample entropy) but boot doesn't reject over-long tokens. Fix: reject `len(token)>256` in `validate_token_strength`.
- **L3 401 vs 403 split** (`auth.py:90-102`) reveals "token-present-but-wrong" vs "missing". Standard, minor.
- **L4 Rate-limit key = `ask:{client.host}`** (`routes/ask.py:104-105`); X-Forwarded-For not honored. Behind a proxy all clients collide into one bucket (over-throttle/DoS-to-legit, not bypass); direct LAN uses real IP. LAN IP-spoof would rotate keys to bypass. Fix: document proxy assumption; if proxied, derive key from trusted XFF.
- **L5 `rate_limits` table never pruned** (`core/rate_limit.py`, schema `shared_store.py:69`). Unbounded in distinct keys; LAN-bounded in practice. Add periodic cleanup of stale keys.
- **L6 TOCTOU between `safe_join` return and use.** `path_safety.py:124-134` validates at call time; `knowledge_base.py:481 unlink` / `upload_safety.py:145 os.open` run later. `O_EXCL` mitigates upload; delete window is small and admin-gated. Informational.
- **L7 pypdf parse DoS.** `upload_safety.py:96 PdfReader` runs on attacker file before page-count cap; a pathological PDF can stress pypdf. Pure-Python, bounded. Informational.
- **L8 SSE counters are per-process.** `core/sse_concurrency.py:24-27` module globals; cap is per-worker not global under `WEB_CONCURRENCY>1` (explicitly warned in `index_and_run.py:18-23`). Release path in `routes/ask.py:143-158` is single-flagged + BackgroundTask; slot-leak tests exist. OK for single-worker.

## Clean (no boundary defects found)
`core/validation/*` (citation_check, hallucination_check, response_validator_core) — pure regex/token functions, no ReDoS (no nested quantifiers), Python bigint immune to `[N]` overflow. `rate_limit.try_acquire_rate_limit` SQL atomicity is correct (single-shot per window, INSERT-OR-IGNORE seed race resolves to one winner). `error_handlers` 5xx sanitization + UUID4-gated correlation id (log-injection defense) are correct.

## Unresolved questions
1. Is `bleach` guaranteed in the production install path (no tracked root `requirements.txt` found)? If not, H2 escalates.
2. Will deployment ever set `WEB_CONCURRENCY>1`? If yes, H1 → data corruption and L8 → weakened SSE cap become real.
3. Does the `/ask` retry path (`core/validation/retry_orchestrator.py:89-93`) embed the **escaped** or the **raw** user question into `retry_prompt`? Verify the caller passes the `escape_user_query` output, else M4/M5 re-enter on retry.
