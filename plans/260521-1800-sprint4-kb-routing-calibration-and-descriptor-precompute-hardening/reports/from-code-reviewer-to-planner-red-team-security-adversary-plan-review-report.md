# Sprint 4 Hostile Red-Team Review — Security Adversary Lens

**Reviewer:** code-reviewer (security-adversary mode)
**Target:** `plans/260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening/`
**Date:** 2026-05-21
**Stance:** HOSTILE. Looking for what was missed, not validating.

Eight findings, ranked by exploitability. Each cites the plan line AND the live source path:line.

---

## F1 — SHA-256[:16] is NOT a PII redaction primitive (rainbow-tableable in seconds)

- **Lens:** PII / data leak
- **Severity:** Critical
- **Phase:** 04
- **Evidence:**
  - Plan: `phase-04-routing-events-pii-redaction-and-hash-truncation-by-default.md:70-73` — `hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]`
  - Plan: `phase-04-…:216` — Risk row says "16-hex prefix = 64 bits; not perfect but combined with admin-gate is acceptable" — accepted in plan, NOT mitigated
  - Plan: `phase-04-…:222` — Security Considerations claims "Reduces blast radius of admin-token compromise" — but the threat model the redaction defends against IS admin-token compromise
  - Code today: `core/routing_events.py:50` — `"query": query` stores raw

- **Attack scenario:**
  1. Adversary has an admin-token leak (the exact threat the plan claims to mitigate at line 222)
  2. Adversary downloads 7 days of `_events` deque (5000 events × `query_redacted.sha256_16`)
  3. Adversary builds rainbow table of expected query patterns: this codebase is a **Vietnamese legal RAG** — query corpus is highly predictable (article numbers, statute citations, sample_queries from the public KBs themselves are right there in `data/kb_metadata.json`)
  4. SHA-256[:16] is a fixed-output truncation of an unkeyed hash → trivially recoverable for any candidate set under ~2^32 (Vietnamese legal-query space is ~2^20-2^24)
  5. Result: "redacted" deque is fully de-anonymized in minutes. The PII claim is false.

  Worse: `kb_sample_queries` are stored in cleartext on disk and ARE the corpus an attacker would feed into the rainbow table — the dictionary is shipped alongside the redacted store.

- **Suggested fix:**
  - Replace `sha256(query)[:16]` with `HMAC-SHA256(secret, query)[:16]` where `secret` is a per-process random key generated at startup (lost on restart → unforgeable AND uncorrelatable across restarts).
  - Document explicitly: "redaction defends against persistence + 7-day rolling exposure; does NOT defend against admin-token compromise + concurrent secret extraction. For the latter, do not log queries at all."
  - Drop the line `"combined with admin-gate is acceptable"` — admin-gate IS the threat model being defended.
  - Optional: store ONLY `len` and a truncated `kb_topic_bucket` (high-cardinality categorical). Don't ship a hash at all if you can't ship a keyed one.

---

## F2 — `kb` field stored and exposed verbatim; correlation with session_id_hash defeats the redaction

- **Lens:** Information disclosure / cross-session correlation
- **Severity:** High
- **Phase:** 04
- **Evidence:**
  - Plan: `phase-04-…:86-94` (architecture AFTER-snippet) — `"kb": kb` kept verbatim alongside `session_id_hash`
  - Plan: `phase-04-…:218` — Risk acknowledges "session_id_hash is correlatable" but treats it as accepted
  - Code today: `routes/analytics_routing.py:25-38` (`/distribution`) and `:71-85` (`/confidence-timeline`) emit `kb` per-event with timestamp
  - Code today: `core/routing_events.py:42-50` — `kb` already verbatim, plan does not propose redaction

- **Attack scenario:**
  - Multi-tenant deployment where KB names encode sensitivity: `executive_compensation_kb`, `merger_due_diligence_kb`, `internal_legal_v2024`. The plan never treats `kb` as PII.
  - Admin-token-leaked or insider attacker correlates `(session_id_hash[:16], kb, timestamp)` tuples → full session-to-topic mapping per user without ever seeing the query text.
  - 64-bit `session_id_hash` is sufficient to follow a single user across hundreds of routing events (this is the intended design — but it's also the attack vector).
  - Phase 04 Success Criteria line 208 — "no raw query text in response" — claim is satisfied while the more sensitive routing-pattern data leaks freely.

- **Suggested fix:**
  - Add `kb` to the redaction set when emitting via `/api/analytics/routing/*` for non-debug callers. Replace with `kb_id_hash` (HMAC) by default; expose raw `kb` only when `?include_kb_names=true&debug=1` AND raw queries are also enabled (same env flag).
  - Add explicit Risk row: "single-tenant deployments accept this; multi-tenant MUST set `ROUTING_EVENTS_REDACT_KB=1`."
  - Cap `session_id_hash` at 8 hex chars (32 bits) — short enough to break long-range correlation while still useful for clustering within a single 7-day window.

---

## F3 — `/api/analytics/routing/mismatched-queries` returns `e.get("query")` verbatim; Phase 04 redaction never lands here

- **Lens:** PII leak via endpoint not enumerated by plan
- **Severity:** High
- **Phase:** 04
- **Evidence:**
  - Plan: `phase-04-…:113-114` — "Modify" list names `core/routing_events.py` and `routes/analytics_routing.py` but the implementation steps (1-12) only describe `/confidence-timeline` redaction
  - Plan: `phase-04-…:182-186` — Step 11 only updates `confidence-timeline` test
  - Code today: `routes/analytics_routing.py:88-122` — `mismatched-queries` endpoint returns `"query": e.get("query")` at line 110 (raw)
  - Code today: `routes/analytics_routing.py:96, 103` — pairing key is `(session_id, query)` raw → after redaction, **pairing is silently broken** (key becomes `(None, None)`) AND if the key falls back to `query_raw` when env flag set, leak is still in the response

- **Attack scenario:**
  - Plan ships, redaction is applied to deque storage. `mismatched-queries` endpoint at line 110 still calls `e.get("query")` → returns `None` for ALL rows, dashboard breaks silently.
  - OR: maintainer "fixes the dashboard" by switching to `e.get("query_raw")` → leak restored without anyone noticing because test suite only covers `/confidence-timeline`.
  - Either way: Phase 04 Success Criteria line 207-209 ("no raw query text in response") passes the unit tests while a sibling endpoint either breaks or leaks.

- **Suggested fix:**
  - Add explicit step in Phase 04: "Update `routes/analytics_routing.py:88-122` `get_routing_mismatched_queries`: change pairing key to `query_redacted.sha256_16`; return `query_redacted` not `query`."
  - Add test `test_mismatched_queries_endpoint_response_redacted` to the Tests (NEW) list at line 117-123.
  - Audit grep for `e["query"]` / `e.get("query")` across `routes/`, `static/`, and test files — list each call site in the plan with required mutation.

---

## F4 — Single-flight has no failure / timeout cleanup; one bad encode permanently jams the KB route path

- **Lens:** DoS / availability
- **Severity:** High
- **Phase:** 02
- **Evidence:**
  - Plan: `phase-02-…:62-73` (architecture) — `_inflight[key] = future` set, but no `del _inflight[key]` on completion or exception path shown
  - Plan: `phase-02-…:134-138` (Step 6) — "module-level `_inflight: dict[tuple, Future]` + `_inflight_lock`" / "Bounded `future.result(timeout=2.0)` to avoid deadlock" — timeout addressed; cleanup NOT
  - Plan: `phase-02-…:185-186` — Risk row mentions "bounded timeout 2.0s" as the only mitigation
  - Code today: `core/kb_router.py:121-127` — current lazy compute: `embedded = self.embedding.encode(...)` with `except Exception: pass` swallow — already a silent-failure pattern, single-flight inherits and amplifies

- **Attack scenario:**
  1. Embedding service throws (OOM, GPU contention, model file corrupt) on first encode for `kb_X`.
  2. Future at `_inflight[(kb_X, hash)]` resolves with exception.
  3. Plan does NOT show `_inflight.pop(key)` on exception. Subsequent callers `await` the same dead Future → all get the same exception forever. With `timeout=2.0` they at least bail, but the cached failure persists.
  4. Every subsequent route for `kb_X` hits the 2s timeout. p95 routing latency on `kb_X` jumps to >2s permanently until process restart.
  5. Worse: if the future-result-timeout path doesn't itself clean up, retry-storm of new futures compounds the issue.

  This is exactly the fragility pattern the plan claims to fix (`E-M-2: race when N concurrent users hit a fresh KB at once`).

- **Suggested fix:**
  - Add Step 6.5 to Phase 02:
    ```
    finally:
        with _inflight_lock:
            _inflight.pop(key, None)
    ```
    in BOTH the producer (after completion or exception) and the watchdog cleanup path.
  - Add test `test_lazy_descriptor_single_flight_recovers_after_encode_failure` to the test list at line 92-98.
  - Document the contract: "an exception in encode for KB X must not prevent a subsequent successful encode."

---

## F5 — `recompute_stale_descriptors` after model swap is unbounded; one config change → fleet-wide CPU storm

- **Lens:** DoS / resource exhaustion
- **Severity:** High
- **Phase:** 02
- **Evidence:**
  - Plan: `phase-02-…:38` — "Background `kb_manager.recompute_stale_descriptors(current_hash)` triggered after model swap"
  - Plan: `phase-02-…:147` — Step 8: "submit `precompute_for_kb` to a background thread pool" (no max_workers, no queue cap)
  - Plan: `phase-02-…:187` — Risk mitigation says "Use existing thread pool; bounded queue" — vague, no concrete bound
  - Code today: `core/kb_router_tiebreak.py:44` — only existing pool is `ThreadPoolExecutor(max_workers=max(1, len(kb_names)))` — sized to candidate count, NOT a process-wide pool
  - Code today: BGE-M3 encode on CPU is ~200-800ms per descriptor (plan acknowledges in `phase-02-…:11`)

- **Attack scenario:**
  1. Admin swaps embedding model (legitimate operation OR malicious config flip via leaked admin token).
  2. `recompute_stale_descriptors` fans out across all `go_live` KBs. With 50 KBs × 500ms each → 25 CPU-seconds.
  3. Plan submits all 50 simultaneously. CPU pegged at 100% for the duration. p95 `/ask` latency spikes — Sprint 4 Success Criteria at `sprint4-…overview.md:68` ("p95 `/ask` latency unchanged") fails.
  4. With 200+ KBs (a plausible enterprise scale) → OOM if each encode holds ~500MB working set → process killed → service outage.
  5. Single insider with admin-token can intentionally trigger this by repeated model-swap events to wedge the service.

- **Suggested fix:**
  - Specify in Step 8: `ThreadPoolExecutor(max_workers=2)` (sequential-ish, predictable CPU budget).
  - Add a queue cap (e.g., `max_inflight=4`) — drop new recompute requests if backlog exceeds cap; log warning.
  - Add test `test_recompute_stale_bounded_concurrency` to test list at line 92-98.
  - Add Sprint 4 attack scenario to Phase 05 (line 64-89): `test_sprint4_model_swap_does_not_dos_routing` — measure `/ask` p95 during a synthetic recompute storm.

---

## F6 — Eviction sweep gives free pass to events without `epoch` (legacy or under clock skew); memory & PII leak under upgrade

- **Lens:** Stale-data retention / memory leak / information disclosure
- **Severity:** Medium
- **Phase:** 04
- **Evidence:**
  - Plan: `phase-04-…:80-83` — `while _events and _events[0].get("epoch", now) < cutoff: _events.popleft()`
  - The default `now` in `_events[0].get("epoch", now)` means: any event WITHOUT an `epoch` field returns `now` → `now < (now - 7d)` is always False → never evicted
  - Code today: `core/routing_events.py:42-50` — current events have `timestamp` (ISO string) but NO `epoch`. Every event in the deque at deploy time will be permanently retained.
  - Plan: `phase-04-…:170` — Step 8 says `epoch field added to every event` — only for new events going forward

- **Attack scenario:**
  - Cutover deploy: process restart drains the deque, OK. But if the rollout uses graceful reload (or the store is migrated to disk later as Phase 05 hints), pre-redaction events with raw queries persist forever.
  - Worse case: clock skews backward (NTP step, container migration, VM resume). All `epoch < cutoff` checks may flip — either evicting everything (data loss) or nothing (stale retention). The default fallback (`now`) hides this.
  - Combined with F1: legacy raw-query events linger past the 7-day window the operator believes is enforced.

- **Suggested fix:**
  - Change default to drop:
    ```
    while _events and _events[0].get("epoch", 0) < cutoff:
        _events.popleft()
    ```
    so missing-epoch is treated as ancient (immediate eviction).
  - On module import, walk the deque once and stamp `epoch=time.time()` on any event missing one (so legacy events get a deterministic eviction point).
  - Add test `test_legacy_events_without_epoch_are_evicted` to test list at line 117-123.
  - Add explicit clock-monotonic note: "use `time.monotonic_ns()`-stamped epochs OR detect backward jumps and force a full deque clear."

---

## F7 — `ROUTING_EVENTS_STORE_RAW_QUERIES` env flag has silent misconfig modes; Risk acknowledges "logged at startup" but no implementation step exists

- **Lens:** Operator error / information disclosure via misconfiguration
- **Severity:** Medium
- **Phase:** 04
- **Evidence:**
  - Plan: `phase-04-…:67` — `_STORE_RAW_QUERIES = os.environ.get("ROUTING_EVENTS_STORE_RAW_QUERIES") == "1"` (read once, strict equality on `"1"`)
  - Plan: `phase-04-…:222-224` — "Raw mode explicitly opt-in (logged at startup)" — claims a startup log
  - Plan: `phase-04-…:154-156` — Step 6: "Read once at module load; expose `set_store_raw_queries(bool)` for tests" — NO startup log step described, no INSTALLATION.md edit task
  - Plan: `phase-04-…:189-190` — Step 12 mentions documenting in INSTALLATION.md but doesn't say "log resolved value at startup"

- **Attack scenario:**
  - Operator sets `ROUTING_EVENTS_STORE_RAW_QUERIES=true` (most common boolean spelling) → flag silently OFF.
  - Operator sets `ROUTING_EVENTS_STORE_RAW_QUERIES=1` then later `=0` thinking they disabled it → flag silently OFF (correct outcome but operator can't tell).
  - Operator sets `=yes` → silently OFF.
  - Inverse risk: in dev/test, operator wants ON for debugging, sets `=true`, sees no raw queries, "fixes" by setting `=1` → now production DEPLOYS with the flag still in env → permanent leak that nobody knows about.
  - Fail-secure direction (silent OFF) is the right default but ONLY if a startup banner forces the operator to confirm: "raw queries: DISABLED" or "raw queries: ENABLED — DO NOT USE IN PROD."

- **Suggested fix:**
  - Add Step 6.5: emit a `rag_logger.warning("ROUTING_EVENTS", "raw query storage: %s (env=%r)", _STORE_RAW_QUERIES, os.environ.get("ROUTING_EVENTS_STORE_RAW_QUERIES"))` at module load.
  - Accept multiple truthy spellings: `value.lower() in {"1", "true", "yes", "on"}` AND log the resolved boolean. Or refuse anything other than `"1"` and log an error on unknown values.
  - Add test `test_routing_events_logs_redaction_status_on_load`.

---

## F8 — Eager pre-compute writes descriptor for KB whose `go_live` was rolled back mid-encode (TOCTOU)

- **Lens:** TOCTOU / state-mutation race
- **Severity:** Medium
- **Phase:** 02
- **Evidence:**
  - Plan: `phase-02-…:48-60` (architecture diagram) — "POST /kbs/{name}/go-live → kb_manager.set_go_live(name, True) → precompute_descriptor(...) → flip go_live flag (atomic config write)" — order is ambiguous: the diagram shows `set_go_live` BEFORE precompute AND the "flip go_live flag" appears at the bottom (contradiction)
  - Plan: `phase-02-…:35-38` — Functional req says "Called from KB go-live transition in `routes/knowledge_base.py` BEFORE flipping `go_live=true`" — this contradicts the diagram
  - Plan: `phase-02-…:147` — `recompute_stale_descriptors` selects "go_live KBs" once at scheduling time; doesn't recheck before write
  - Code today: `core/kb_pkg/descriptor_crud.py:64-75` — `set_descriptor_vector` does NOT check `go_live` state, will write to any KB
  - Code today: `core/kb_pkg/descriptor_crud.py:77-93` — `set_go_live` is a separate write, no transaction binding to descriptor

- **Attack scenario:**
  1. Admin POSTs `/kbs/X/go-live`. Precompute starts (500ms BGE-M3 encode).
  2. Mid-encode (200ms in), a second admin (or same admin via stuck retry) POSTs to revert: removes sample_queries → `go_live=False`.
  3. First request finishes encode at 500ms, calls `set_descriptor_vector(X, vec)` → writes to a KB that is no longer go_live.
  4. Now `kb_X` has `descriptor_vector` set with `embedding_model_hash` matching current model, but `go_live=False` AND maybe `sample_queries=[]`. Inconsistent state.
  5. Three weeks later admin re-flips go_live=True (without resetting samples) → router uses STALE descriptor that no longer reflects sample_queries → silent misroute. Hard to diagnose because hash matches.

  Same race in `recompute_stale_descriptors` Step 7: KBs go stale → tasks queued → admin removes go_live for one of them → the queued task still writes a descriptor.

- **Suggested fix:**
  - Make `set_descriptor_vector` accept a `expected_go_live: bool` guard. Reject write if `metadata.go_live != expected_go_live` after re-load.
  - In `precompute_for_kb` (plan line 35), re-fetch metadata under lock just before write; abort if `go_live` flipped or `sample_queries` changed since the read.
  - Resolve the diagram/text contradiction at `phase-02-…:48-60` vs `:35-38` — pick one ordering and document the rollback semantics.
  - Add test `test_descriptor_write_rejected_when_go_live_reverted_during_encode`.

---

## Summary table

| ID | Severity | Phase | Lens |
|---|---|---|---|
| F1 | Critical | 04 | PII redaction is a fig-leaf (sha256[:16] no key) |
| F2 | High | 04 | `kb` field never redacted; correlation defeats redaction |
| F3 | High | 04 | `mismatched-queries` endpoint missed by plan; leak or breakage |
| F4 | High | 02 | Single-flight no exception cleanup; permanent jam |
| F5 | High | 02 | Unbounded recompute pool; model-swap → CPU storm |
| F6 | Medium | 04 | Missing-epoch events never evict; clock-skew double risk |
| F7 | Medium | 04 | Env flag silent misconfig; "logged at startup" not implemented |
| F8 | Medium | 02 | go_live TOCTOU during eager precompute |

---

## Unresolved questions

- Is this deployment single-tenant (then F2 downgrades to Medium) or designed for multi-tenant (then F2 is High and a per-tenant HMAC salt is required)?
- Is there an existing process-wide thread pool the plan refers to in Phase 02 line 187 ("existing thread pool"), or is this a new one? If new, max_workers MUST be specified in the phase.
- Phase 05 attack rerun (line 84-89) verifies "no raw text in response" — does it also verify F2 (kb correlation) and F3 (mismatched-queries endpoint)? If not, the gate is incomplete.

**Status:** DONE_WITH_CONCERNS
**Summary:** 8 findings — 1 Critical, 4 High, 3 Medium. The single highest-leverage fix is F1: switch sha256-truncate to HMAC-with-process-secret. F3 (mismatched-queries endpoint) is the easiest to miss in implementation and most likely to leak silently after merge.
