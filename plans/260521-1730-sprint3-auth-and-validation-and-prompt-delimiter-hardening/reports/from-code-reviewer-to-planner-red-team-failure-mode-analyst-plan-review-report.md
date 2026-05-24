# Sprint 3 Plan — Hostile Red-Team Review (Failure Mode Analyst)

**Reviewer:** code-reviewer (Failure Mode Analyst lens)
**Date:** 2026-05-21
**Scope:** sprint3 overview + phases 01–07
**Verification role:** Flow Tracer (read live code; cite file:line)

---

## Finding 1: Session-id format mismatches `_require_uuid4` validator — Phase 01 will reject every real session

- **Severity:** Critical
- **Location:** Phase 01, "Step 7 — UUID4 validation on body"
- **Flaw:** Plan adds `_require_uuid4` (regex `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`) to the `clear-history` body. The actual session-id generator emits `sess-{epoch}-{uuid8hex}` — NOT a UUID4. The existing `_validate_session_id` accepts `^[a-zA-Z0-9_-]{1,64}$`. Plan applies a stricter regex than the producer, breaking every legitimate session.
- **Failure scenario:** Frontend posts `{"session_id":"sess-1747832421-9f3a4b21"}` → 422 unprocessable. Cookie HMAC is then computed over a value the validator already rejected, so cookie path also fails. Net effect: clear-history is dead for normal users; admin-only endpoint masquerading as dual-auth.
- **Evidence:** `core/conversation_memory.py:353-355` (`return f"sess-{int(time.time())}-{uuid.uuid4().hex[:8]}"`); `core/conversation_memory.py:22` (`SESSION_ID_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{1,64}$')`); `routes/ask_session_endpoints.py:27-30` (`_UUID4_RE` already restrictive); plan phase-01.md:138 (`body {"session_id": "../etc/passwd"} → 422 Pydantic validation error`).
- **Suggested fix:** Reuse `SESSION_ID_PATTERN` (or the existing `_validate_session_id` helper). Do NOT introduce a UUID4 regex on a non-UUID4 ID space. Add a separate test that asserts the producer's output passes the validator.

---

## Finding 2: Cookie HMAC secret has no shared-storage plan — restart invalidates all sessions, multi-worker breaks them entirely

- **Severity:** Critical
- **Location:** Phase 01, "Non-functional" / "Step 8 — Secret loading"
- **Flaw:** Plan says "if absent in dev mode, generate random + log warning". Random per-process secret means: (a) every restart silently invalidates every cookie (no migration path documented), (b) any deployment with >1 worker (gunicorn/uvicorn workers, Docker scale-out) generates a different secret per worker — cookie set by worker A fails verify by worker B. Sprint overview line 36 states "Single-worker prod confirmed", but dev/test/CI run multi-worker variants (pytest-xdist, uvicorn `--workers 4` for load test). No fail-closed gate against multi-worker boot.
- **Failure scenario:** Operator scales to 2 workers for capacity → 50% of `/ask/clear-history` calls fail randomly with 401. Reproduces non-deterministically; debugging requires sticky sessions or shared Redis. Or: dev hot-reload restart invalidates the session in flight; user sees IDOR-block error mid-conversation.
- **Evidence:** Phase-01.md:42 ("Server secret loaded from env `HVHQ_SESSION_SECRET` (fail-closed if missing — generate random for dev)"); no architecture for shared-storage / no Redis / no sticky-load-balancer mention.
- **Suggested fix:** Make `HVHQ_SESSION_SECRET` mandatory (fail-closed even in dev — generate on first run and persist to a file under `data/.session_secret` with 0600). Detect multi-worker via lifespan callback and refuse to start if secret is missing. Document rotation = invalidate-all is the explicit semantic.

---

## Finding 3: `set_cookie` insertion point is unspecified for SSE — five `StreamingResponse` branches, plan handles "/ask/stream" as one entity

- **Severity:** High
- **Location:** Phase 01, "Step 6 — Set cookie in /ask and /ask/stream"
- **Flaw:** `routes/ask.py::api_ask_stream` returns five different `StreamingResponse` objects (early auto-route, canonical-cache, low-confidence, primary, error). Plan's pseudo-step `response.set_cookie(...)` does not enumerate the branches and does not address how the cookie attaches to a `StreamingResponse` (must be set on the response object BEFORE the first chunk is yielded; cannot be appended once iterator started). The async wrapper `create_streaming_response_generator_async` complicates this further — generator is not the response object.
- **Failure scenario:** Implementer adds `response.set_cookie` only to the primary path (line 282) and forgets the canonical/early/low-confidence/error returns → first-`/ask` cookie set rate is non-deterministic. Worse: implementer attaches cookie inside the SSE generator → headers already flushed → `set_cookie` is silently a no-op or raises "headers already sent".
- **Evidence:** `routes/ask.py:124, 196, 256, 282, 309` — five distinct `return StreamingResponse(...)` branches; `routes/ask_streaming_handler.py:32-393` — the generator yields chunks, has no access to the parent response.
- **Suggested fix:** Enumerate all five branches in the phase. Set the cookie on the `StreamingResponse` instance BEFORE returning (`resp = StreamingResponse(...); resp.set_cookie(...); return resp`). Add a parametrized test covering each of: auto-route early, canonical-cache, low-confidence, RAG primary, error.

---

## Finding 4: Concurrent first-`/ask` calls race on cookie + session_id binding — orphan-session class of bugs

- **Severity:** High
- **Location:** Phase 01, "Architecture" diagram (cookie set on first `/ask`)
- **Flaw:** Two simultaneous `/ask` calls from the same client without cookie → each generates a session_id, each tries to set `Set-Cookie: hvhq_sid=HMAC(sid_A)` and `hvhq_sid=HMAC(sid_B)`. Browser persists whichever response arrived last. The OTHER session_id is now orphaned: server has it in `conversation_memory`, client cannot prove ownership. Subsequent `clear-history` for the orphaned id returns 401 (looks like IDOR block; is actually our bug).
- **Failure scenario:** Frontend opens two tabs, both send `/ask` in parallel on first visit. Tab B's session is unreachable forever, leaks PII into conversation_memory until eviction. UX flake.
- **Evidence:** `routes/ask_pipeline.py:236` (`session = conv_manager.get_or_create_session(req.session_id) if req.session_id else None`) — session created lazily per request; `routes/ask.py:316-622` no cookie handling today.
- **Suggested fix:** If client has no `hvhq_sid` cookie AND no `req.session_id`, generate ONE session_id, set cookie, return session_id in response body so frontend reuses on next call. If client has cookie but body is missing session_id, derive session_id from cookie. Document the precedence: cookie > body > new.

---

## Finding 5: Phase 03 architecture snippet still leaks 404 vs 400 — contradicts its own anti-info-leak goal

- **Severity:** High
- **Location:** Phase 03, "Architecture" + "Functional"
- **Flaw:** Functional requirement says "400 on validation failure (not 404 to avoid info leak)". The AFTER pseudo-code returns `404, "File not found"` when `safe.is_file()` is False. The path-traversal attempt `..\app_config.json` after `safe_join` would either throw `ValueError` (→ 400) OR resolve to a real existent file → `is_file()` True → `unlink()`. Wait — that latter branch would execute. So traversal that DOES point at a real existing file inside base would proceed; that's fine. But the outer-base traversal returns 400 from ValueError. The 404 path however differentiates "file existed but outside base" from "file doesn't exist" — partial info-leak retained. More importantly: between `safe.is_file()` and `safe.unlink()` is a TOCTOU window (file replaced between check and unlink, e.g. concurrent admin rename on POSIX). Phase 03 ignores this entirely.
- **Failure scenario:** Two admin sessions, A calls DELETE `?file_path=foo.pdf`, B replaces `foo.pdf` with a symlink to `bar.pdf` between A's `is_file()` and `A.unlink()` → `bar.pdf` deleted. Niche but defence-in-depth was the stated goal.
- **Evidence:** Phase-03.md:36-54 (AFTER block returns 404 on `not safe.is_file()`); `core/path_safety.py:130-132` (already realpath-checks) — but `safe_join` returns ONCE; subsequent FS state is not re-validated.
- **Suggested fix:** Use `os.unlink` directly with the resolved real path inside a try/except OSError; do not pre-check existence. Return generic 400 on any `ValueError`/`OSError`. On POSIX add `O_NOFOLLOW` semantics if available.

---

## Finding 6: Phase 02 `extra="forbid"` rollout has no rollback / no deprecation window — frontend break is High-likelihood per the plan's own risk row

- **Severity:** High
- **Location:** Phase 02, "Risk Assessment" + "Step 9 — Backward compat smoke"
- **Flaw:** Plan rates "Frontend sends unknown key (forgotten field) → breaks UI" Likelihood=High, Impact=Medium. Mitigation = "Run UI smoke; add fields to schema as needed". This is reactive, not preventive. There is no rollback plan, no feature flag, no two-phase rollout (warn first, reject second). A single forgotten field name in a release ships UI breakage to prod with no kill switch.
- **Failure scenario:** Pydantic `extra="forbid"` lands. Frontend has cached old `model_path` (renamed to `llm_model_path` in some past commit) but UI fallback path still sends old key → 422 on every config save. Operator must hot-patch backend or rollback whole sprint.
- **Evidence:** Phase-02.md:144-149 (the risk row itself); plan does not mention env var to relax to `extra="ignore"` for emergency rollback; CI does not run frontend regression.
- **Suggested fix:** Two-phase: (1) ship with `extra="ignore"` + warning log + metric counter for unknown keys; (2) after one release where metric is zero, flip to `extra="forbid"`. Or: feature-flag `STRICT_CONFIG_SCHEMA` env var so rollback is one env restart.

---

## Finding 7: Phase 05 zip-bomb validator runs AFTER full save — disk-fill DoS + interrupted-write debris not addressed

- **Severity:** High
- **Location:** Phase 05, "Architecture" pseudo-code
- **Flaw:** `save_upload_safely` writes the entire upload to disk (chunks streamed up to `MAX_UPLOAD_BYTES` cap of 50 MiB) BEFORE structural validator can run — magic-byte check happens INSIDE the write loop (`upload_safety.py:99-104`). Plan diagram says "magic byte → NEW structural validator → persist", but this misreads the code: there is no separate persist step — write IS the persist (atomic O_EXCL). To insert structural validation between magic-byte check and full write, the implementer must rearchitect to write-to-temp / validate / move. Plan does not describe this.

  Secondary failure: when zip-bomb 50 MiB upload is rejected, plan shows no temp-file lifecycle: 50 MiB lands on disk first, validation rejects, BUT `dest_path.unlink(missing_ok=True)` is currently ONLY called on `HTTPException`/`Exception` paths inside the write loop. If validator runs OUTSIDE the loop, the cleanup branch is missing → bomb file persists. Repeated attacks fill disk.
- **Failure scenario:** Attacker uploads 1000 × 50 MiB DOCX bombs over an hour. Each rejected post-validation, but file persists on disk because cleanup is on the wrong code path. Disk fills, host OOM, all uploads fail.
- **Evidence:** `core/upload_safety.py:90-117` (write+sniff loop, cleanup is INSIDE try/except); phase-05.md:45-46 ("dispatch by extension after magic byte sniff").
- **Suggested fix:** Specify exact insertion point: AFTER `os.fdopen` close but BEFORE return, with explicit `try: validate_zip_structure(dest_path) except: dest_path.unlink(missing_ok=True); raise`. Add a test that posts 10 bombs and asserts disk usage is unchanged.

---

## Finding 8: Phase 05 PDF "structural validation" via `pypdf.PdfReader` is itself an attack surface

- **Severity:** Medium
- **Location:** Phase 05, "Step 3 — Implement `_validate_pdf_structure`"
- **Flaw:** Plan calls `pypdf.PdfReader(path)` and counts pages. PdfReader parses xref/trailer/object streams up-front; this is exactly the parser an attacker targets with malformed cross-reference recursion (CVE-2023-36464 class). Using the same library to "validate" exposes the validator to the same OOM/CPU exhaustion the validator is supposed to prevent. Object-stream depth check is explicitly deferred ("if pypdf doesn't expose easily — document").
- **Failure scenario:** Adversary uploads a 30 KB PDF with poisoned xref → `PdfReader.__init__` recurses → worker OOM. Validator achieves zero defence; main parser would have OOM'd anyway, validator just brings it earlier.
- **Evidence:** Phase-05.md:91-94 (validator implementation); pypdf historical CVE record.
- **Suggested fix:** Run PDF parse in a subprocess with `resource.setrlimit` or `signal.alarm` to bound memory and CPU. Or use `pypdf.PdfReader(path, strict=True)` with explicit page-count cap before iterating, and wrap the entire reader in a memory monitor. Treat the validator's own resource bound as part of the spec.

---

## Finding 9: Phase 06 timing test is admittedly flaky — Sprint 7 marks it skipped on CI, leaving zero automated regression coverage

- **Severity:** Medium
- **Location:** Phase 06 "Step 1" + Phase 07 "Step 8"
- **Flaw:** Phase-06 tags timing test `@pytest.mark.timing` "and run separately". Phase-07 step 8 says "Run → MUST pass on bare-metal; tag for skip on shared CI". Net result: the only test that exercises the timing fix is excluded from CI. Future refactor that re-introduces an early length-check branch will not be caught. The constant-time invariant is unenforced in regression.
- **Failure scenario:** Six months later a maintenance PR re-adds `if len(token) != len(expected): return False` for "readability". CI green. Timing oracle silently re-introduced. The whole reason for Phase 06 is undone.
- **Evidence:** Phase-06.md:84-86; phase-07.md:91-94.
- **Suggested fix:** Replace timing measurement with a structural test: AST/code-inspection that asserts `core/auth.py::require_admin` calls `compare_digest` exactly once and has no `if len(...) != len(...)` branch. Structural test is deterministic and CI-safe.

---

## Finding 10: Phase 01 introduces a NEW `compare_digest` site (`verify_session_cookie`) whose timing properties are not analysed by Phase 06

- **Severity:** Medium
- **Location:** Phase 01 "Step 4" + Phase 06 cross-phase scope
- **Flaw:** Phase 01 adds `hmac.compare_digest(cookie_val or "", expected)` where `expected` is a 64-char hex digest of the body's `session_id`. Attacker controls both `cookie_val` (via tampering) AND `session_id` (controls what `expected` becomes). Sending `session_id="x"*N` forces `expected` to be 64 chars regardless, but if `cookie_val` is empty string compare_digest short-circuits on length → attacker can detect "valid cookie length needed". Phase 06 fixes admin-token timing but the same constant-length wrapper is NOT applied to `verify_session_cookie`. Two sites, one fix.
- **Failure scenario:** Attacker probes `/ask/clear-history` with various cookie lengths to characterise expected length; small but real timing oracle.
- **Evidence:** Phase-01.md:106-112 (`hmac.compare_digest(cookie_val or "", expected)`); Phase-06.md:38-66 (fix scoped only to `core/auth.py::is_admin`).
- **Suggested fix:** Extract the constant-length compare into `core/auth.py::constant_time_equal(presented, expected, max_len)`; call from BOTH `require_admin` and `verify_session_cookie`. Add the structural test (per Finding 9) over both call sites.

---

## Finding 11: Phase 07 has no rollback plan — "delta within 5%" baseline is undefined

- **Severity:** Medium
- **Location:** Phase 07, Step 9 + Step 11 (Final acceptance)
- **Flaw:** Step 9 says "Compare vs Sprint 2 baseline; assert delta within 5%". No reference to where Sprint 2 baseline is stored, what metric (p95? mean? wall vs LLM-only?), what dataset, what hardware. Step 11 says "Mark phases completed" but offers no rollback path if any layer fails. "Sprint 3 PR ready" implies a single commit/PR; if review fails partway, no per-phase rollback strategy is documented.
- **Failure scenario:** Phase 02 frontend regression caught only at smoke; rolling back Phase 02 alone is non-trivial because Phase 03 modifies the same route file (`knowledge_base.py`) and overview line 66 already flagged the overlap with no protocol. Operator must revert all of Sprint 3.
- **Evidence:** Phase-07.md:96-98, 109-117; sprint3-overview.md:66 ("02 + 03 may touch overlapping route files — coordinate" — no protocol given).
- **Suggested fix:** Each phase ships as a separable commit; tag baseline with explicit metric & dataset (`docs/perf-baseline-sprint2.json` with p95 ms over the canonical 100-question harness). Phase 07 step 9 cites that file. Define "rollback = revert single commit" for each phase.

---

## Flow Tracer Verification

- Flows traced: 5
- Confirmed: 3
- FAILED: 2

| Flow | Result | Notes |
|---|---|---|
| `safe_join` symlink/realpath behaviour | CONFIRMED | `core/path_safety.py:124-132` does `Path.resolve() + is_relative_to() + os.path.realpath() + is_relative_to()` — Phase 03 reuse is sound IF the TOCTOU between `is_file()` and `unlink()` is fixed (Finding 5). |
| `_PROMPT_DELIMITERS` module-level + used by `escape_user_query` | CONFIRMED | `core/prompt_safety.py:31-36` (constant) and `:50-51` (consumer). |
| Existing test count vs Sprint-3 baseline claim | CONFIRMED but contradicted | `pytest --collect-only` reports 1321 collected (63 deselected) = 1384 total. Sprint-3 overview claims "≥598 = Sprint 1+2 baseline" and Phase 07 says "≥633". Both are stale; current is much higher. Numbers in the plan are wrong. |
| `set_cookie` insertion point on `/ask/stream` | FAILED | `routes/ask.py::api_ask_stream` has FIVE `StreamingResponse` returns (lines 124, 196, 256, 282, 309). Plan only mentions one. Implementer following the plan literally will miss four branches. (Finding 3) |
| Magic-byte sniff location vs proposed structural-validator slot | FAILED | Magic-byte check runs INSIDE the write-stream loop at `core/upload_safety.py:99-104`, NOT before write. Plan diagram shows "magic byte → structural validator → persist" as separable steps — they are not in current code. (Finding 7) |

---

**Status:** DONE_WITH_CONCERNS
**Summary:** Sprint 3 plan has 11 findings: 2 Critical (session-id regex mismatch, cookie-secret multi-worker break), 5 High (set_cookie SSE branches, concurrent-cookie race, Phase 03 TOCTOU + 404 leak, Phase 02 no rollback, Phase 05 disk-fill cleanup), 4 Medium (PDF self-DoS, timing-test theatre, Phase 01 new timing site, no rollback baseline). Two Flow Tracer FAILs: `set_cookie` insertion point and structural-validator placement vs current upload code.
