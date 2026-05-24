# Sprint 4 Phase 04 — Routing Events PII Redaction + Hash Truncation by Default

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (PII / search-history exposure)
**Closes:** E-M-7
**TDD:** Yes

## Context Links

- Defect: `core/routing_events.py:31-51` — `record_routing_decided` and `record_routing_overridden` store full `query` text + session_id verbatim in 5000-event in-memory deque
- Admin endpoints `routes/analytics_routing.py:71-85` (confidence-timeline) expose timestamp + confidence; full-event read via `get_routing_events()` exposes raw queries

## Overview

Routing events are admin-readable analytics. They currently store raw user queries and session IDs. Two leak surfaces:

1. **Direct admin read** — admin token compromise → 5000 most recent search queries leaked
2. **Side channel** — confidence-timeline endpoint includes `kb` per event; combined with timestamp + session_id allows correlation/de-anon even without raw query

Fix: hash-truncate session_id by default; redact query unless explicitly opted-in for debugging; expire events on age.

## Key Insights

- Default redaction: store `HMAC-SHA256(process_secret, query)[:16]` — NOT raw `sha256()[:16]`. Vietnamese-legal corpus is small enough (~2^20-2^24) to rainbow-table an unkeyed hash in minutes; an admin-token leak is precisely the threat model the redaction must defend ([[F-SEC-1]])
- `process_secret` is generated at startup via `secrets.token_bytes(32)`; held in module state; lost on restart — events become uncorrelatable across restarts (acceptable trade-off for analytics)
- Optional opt-in: `ROUTING_EVENTS_STORE_RAW_QUERIES=1` env var (off by default; doc warns it's PII)
- Session ID: store `_hmac_short(session_id)[:16]` always (correlatable across events but not reversible without the per-process secret)
- KB name: stored verbatim by default for analytics utility; multi-tenant deployments MUST set `ROUTING_EVENTS_REDACT_KB=1` which switches to `_hmac_short(kb)[:16]` — `kb` + `session_id_hash` correlation is otherwise sufficient to map sessions to topic buckets without ever seeing query text ([[F-SEC-2]])
- Time-bound: drop events older than 7 days even if deque has space (telemetry-fade)
- New helper `redact_query(text)` returns `{"length": N, "hash": "abc...", "kb_hint": "first_word_only" | None}`
- Admin endpoint param `?include_query_hashes=true` to surface hashes for debugging routing failures
- All routing-analytics endpoints in `routes/analytics_routing.py` MUST be audited; `mismatched-queries` (lines 88-122) reads `e.get("query")` raw — silent leak post-merge unless explicitly switched ([[F-SEC-3]])

## Requirements

### Functional
- `record_routing_decided(query=...)` defaults to redacted storage
- New `_hmac_short(text) → str` returns `hmac.new(_PROCESS_SECRET, text.encode("utf-8"), "sha256").hexdigest()[:16]`; `_PROCESS_SECRET = secrets.token_bytes(32)` set at module load
- New `_redact_query(text) → dict` returns `{"len": int, "sha256_16": str}` where `sha256_16` is the HMAC-truncated value (kept this name for backwards compatibility of dashboard JSON shape)
- Raw query stored ONLY if `os.environ.get("ROUTING_EVENTS_STORE_RAW_QUERIES") == "1"`
- Same applies to `record_routing_overridden`, `record_disambiguation_resolved`
- Session ID always stored as `session_id_hash` (HMAC-shortened)
- KB redaction: when `ROUTING_EVENTS_REDACT_KB=1`, store `kb_hash` instead of `kb`; default OFF (single-tenant deployments keep the existing analytics shape) ([[F-SEC-2]])
- New helper `_evict_stale_events(max_age_seconds=7*86400)` runs on every `_push`; events without an `epoch` field are treated as **ancient** (epoch=0) — NOT defaulted to `now` — so legacy/pre-redaction entries are evicted on the next push instead of becoming immortal ([[F-EVICTION]])
- On module init, walk the existing deque once and stamp `epoch=0` on any pre-redaction event so the first eviction sweep clears legacy raw-query entries
- `get_routing_events()` strips `query_raw` for non-admin reads (already admin-only — no-op now, future-proof)
- All four routing-analytics endpoints in `routes/analytics_routing.py` are updated, NOT just `/confidence-timeline`. In particular `mismatched-queries` (lines 88-122) currently reads `e.get("query")` at line 110 — change to `e.get("query_redacted",{}).get("sha256_16")` and pair on the hash, NOT on the raw query ([[F-SEC-3]])

### Non-functional
- O(1) per-event hash compute
- Eviction is O(K) where K is events older than max_age (cheap; deque-front sweep)
- No new dependencies (hashlib stdlib)

## Architecture

```
BEFORE
─────
def record_routing_decided(*, kb, mode, confidence, margin, top3,
                           session_id=None, query=None):
    _push({
        "type": "routing_decided",
        "kb": kb,
        "session_id": session_id,    # raw
        "query": query,              # raw
        ...
    })

AFTER
─────
import hashlib, hmac, os, secrets, time

_PROCESS_SECRET = secrets.token_bytes(32)         # ephemeral; lost on restart
_STORE_RAW_QUERIES = os.environ.get("ROUTING_EVENTS_STORE_RAW_QUERIES") == "1"
_REDACT_KB = os.environ.get("ROUTING_EVENTS_REDACT_KB") == "1"
_MAX_AGE_SECONDS = 7 * 86400

def _hmac_short(text: str) -> str:
    if not text:
        return ""
    return hmac.new(
        _PROCESS_SECRET, text.encode("utf-8"), hashlib.sha256
    ).hexdigest()[:16]

def _redact_query(text):
    if text is None:
        return None
    return {"len": len(text), "sha256_16": _hmac_short(text)}

def _redact_kb(kb):
    if not _REDACT_KB or not kb:
        return kb
    return _hmac_short(kb)

def _evict_stale(now):
    cutoff = now - _MAX_AGE_SECONDS
    # default to 0 (ancient) — NOT now — so missing-epoch / legacy events evict
    while _events and _events[0].get("epoch", 0) < cutoff:
        _events.popleft()

def record_routing_decided(..., mode_downgrade: bool = False):
    epoch = time.time()
    event = {
        "type": "routing_decided",
        "epoch": epoch,
        "timestamp": _now_iso(),  # kept for backward compat with dashboards
        "kb": _redact_kb(kb),
        "mode": mode,
        "mode_downgrade": mode_downgrade,
        ...
        "session_id_hash": _hmac_short(session_id) if session_id else None,
        "query_redacted": _redact_query(query),
    }
    if _STORE_RAW_QUERIES:
        event["query_raw"] = query
        event["session_id_raw"] = session_id
    with _lock:
        _evict_stale(epoch)
        _events.append(event)

def get_routing_events(*, include_raw=False):
    with _lock:
        if include_raw and _STORE_RAW_QUERIES:
            return list(_events)
        # strip raw fields defensively even if env was flipped mid-process
        return [{k: v for k, v in e.items() if not k.endswith("_raw")} for e in _events]

# routes/analytics_routing.py:88-122 (mismatched-queries)
# BEFORE: pair on (session_id, query)  — both raw, leaks query text
# AFTER:  pair on (session_id_hash, query_redacted.sha256_16); response field is `query_redacted`
```

## Related Code Files

**Modify:**
- `core/routing_events.py` — full redaction logic; HMAC-with-process-secret; KB redaction flag; epoch-eviction with default=0; legacy-event stamping on import
- `routes/analytics_routing.py:25-38` (`/distribution`) — kb already a name, leave behaviour but document the KB-redaction flag dependency; if `_REDACT_KB`, distribution buckets by hash
- `routes/analytics_routing.py:71-85` (`/confidence-timeline`) — emit `query_redacted` not `query`; emit `kb` (redacted if flag set)
- `routes/analytics_routing.py:88-122` (`mismatched-queries`) — change pairing key from raw `(session_id, query)` to `(session_id_hash, query_redacted.sha256_16)`; response field renamed `query_redacted` ([[F-SEC-3]])
- `static/analytics.html` — REQUIRED in this PR (Validation Q4): replace every `e.query` read with `e.query_redacted?.sha256_16 ?? '(redacted)'`; render a length badge `len=${e.query_redacted?.len}` next to the hash; add `mode_downgrade` rate to the routing dashboard ([[F-FMA-03]] surfaces this metric); confirm chart renders with redacted shape on smoke test in Phase 05 Step 9
- `tests/test_routing_analytics_endpoints.py` — adjust assertions for new field names across ALL four endpoints

**Tests (NEW):**
- `tests/test_routing_events_query_redacted_by_default.py`
- `tests/test_routing_events_uses_hmac_with_process_secret_not_bare_sha256.py`  ([[F-SEC-1]])
- `tests/test_routing_events_session_id_always_hashed.py`
- `tests/test_routing_events_raw_storage_requires_env_flag.py`
- `tests/test_routing_events_kb_redacted_when_redact_kb_env_set.py`  ([[F-SEC-2]])
- `tests/test_routing_events_evicts_after_max_age.py`
- `tests/test_routing_events_evicts_legacy_events_without_epoch.py`  ([[F-EVICTION]])
- `tests/test_routing_events_get_strips_raw_when_flag_off.py`
- `tests/test_analytics_routing_confidence_timeline_endpoint_redacted_response.py`
- `tests/test_analytics_routing_mismatched_queries_endpoint_redacted_response.py`  ([[F-SEC-3]])
- `tests/test_analytics_routing_mismatched_queries_pairs_on_redacted_hash.py`  ([[F-SEC-3]])

## Implementation Steps (TDD)

### Step 1 — Failing test: query redacted by default
1. `test_record_routing_decided_redacts_query_by_default`:
   - Ensure `ROUTING_EVENTS_STORE_RAW_QUERIES` not set (monkeypatch.delenv)
   - Call `record_routing_decided(kb="x", mode="silent", confidence=0.9, margin=0.2, top3=[], query="my secret query about salaries")`
   - Read `get_routing_events()` → first event has `query_redacted={"len": 32, "sha256_16": "..."}` and NO `query_raw` / `query` key
2. Run → MUST fail (currently stores raw)

### Step 2 — Implement `_redact_query` + storage swap (HMAC-keyed)
1. Add `_PROCESS_SECRET = secrets.token_bytes(32)` at module scope
2. Add `_hmac_short`, `_redact_query`, `_redact_kb` helpers; modify all 4 record functions
3. Run → MUST pass

### Step 2.5 — Failing test: HMAC, not bare SHA-256 ([[F-SEC-1]])
1. `test_routing_events_uses_hmac_with_process_secret_not_bare_sha256`:
   - Compute `bare = hashlib.sha256(b"hello").hexdigest()[:16]`
   - Record event with query="hello"
   - Read event; assert `query_redacted.sha256_16 != bare`
   - Reload module (or re-init secret); record same query → assert digest changes (process-secret rotated)
2. Run → MUST pass once Step 2 lands; fails if implementation accidentally uses raw `hashlib.sha256`

### Step 3 — Failing test: session_id always hashed
1. `test_session_id_always_stored_as_hash`:
   - Pass `session_id="user-uuid-1234"` → event has `session_id_hash="..."`, no raw `session_id`
2. Run → MUST fail

### Step 4 — Implement session_id hashing
1. Hash on every push using `_hmac_short`
2. Run → MUST pass

### Step 4.5 — Failing test: KB redacted when env flag set ([[F-SEC-2]])
1. `test_routing_events_kb_redacted_when_redact_kb_env_set`:
   - With `ROUTING_EVENTS_REDACT_KB=1`, record event for `kb="executive_compensation_kb"`
   - Read event → `kb` field is hex-only (`_hmac_short(kb)`), 16 chars
   - With flag unset, `kb` is verbatim
2. Run → MUST pass once `_redact_kb` lands

### Step 5 — Failing test: raw storage requires env flag
1. `test_raw_storage_requires_env_flag`:
   - monkeypatch.setenv `ROUTING_EVENTS_STORE_RAW_QUERIES=1`
   - Reload module (or use a setter for testability)
   - Record event → assert event has both `query_raw` and `query_redacted`
2. Run → MUST fail (no flag honored yet)

### Step 6 — Implement env flag
1. Read once at module load; expose `set_store_raw_queries(bool)` for tests (clearly internal — leading underscore in test fixture; do NOT export from `__all__`)
2. Run → MUST pass

### Step 7 — Failing test: eviction by age (with legacy-event coverage)
1. `test_events_evicted_after_max_age`:
   - Patch `time.time` to return T=0 (use monkeypatch on `core.routing_events.time.time` only, not global)
   - Record event A
   - Patch time.time → T = 8 days
   - Record event B
   - `get_routing_events()` → only event B
2. `test_routing_events_evicts_legacy_events_without_epoch`  ([[F-EVICTION]]):
   - Manually inject an event into `_events` with `timestamp` but NO `epoch` field (simulating pre-redaction storage)
   - Record a new event → `_evict_stale` runs → legacy event is dropped (epoch defaults to 0, treated as ancient)
3. Run → MUST fail

### Step 8 — Implement age eviction (default=0 for missing epoch)
1. Each `_push` calls `_evict_stale(now)`
2. `epoch` field added to every NEW event
3. `_evict_stale`: `_events[0].get("epoch", 0) < cutoff` — default **0**, NOT `now`, so legacy / missing-epoch events evict immediately ([[F-EVICTION]])
4. On module load, walk current deque once and stamp `epoch=0` on entries lacking it (defence-in-depth for hot reload)
5. Run → MUST pass

### Step 9 — Failing test: get_routing_events strips raw
1. `test_get_routing_events_strips_raw_when_flag_off`:
   - Set flag on, record event with raw, flip flag off
   - `get_routing_events()` returns event without raw fields
2. Run → MUST fail

### Step 10 — Defensive strip in get
1. Filter `*_raw` keys when raw flag false
2. Run → MUST pass

### Step 11 — All four analytics endpoints redacted ([[F-SEC-3]])
1. `test_analytics_routing_confidence_timeline_endpoint_redacted_response`:
   - Hit `/api/analytics/routing/confidence-timeline` (admin) → response has no raw query; `kb` honoured per `_REDACT_KB` flag
   - Hit with `?include_query_hashes=true` → response includes `sha256_16` (only when store-raw was on)
2. `test_analytics_routing_mismatched_queries_endpoint_redacted_response`:
   - Send routing events with raw queries OFF
   - Hit `/api/analytics/routing/mismatched-queries` → `e["query_redacted"]["sha256_16"]` present, `e["query"]` not present, response shape valid
3. `test_analytics_routing_mismatched_queries_pairs_on_redacted_hash`:
   - Two events with same redacted hash but different raw queries (impossible without secret leak — assert pairing logic uses `query_redacted.sha256_16`, not `query`)
4. Update old tests asserting `e["query"]` to use `e["query_redacted"]["sha256_16"]`
5. Audit grep for `e["query"]` / `e.get("query")` across `routes/`, `static/analytics.html`, and `tests/`; update each call site

### Step 12 — Migration note + flag docs
1. Comment in module: "session_id_hash is HMAC-keyed with a per-process secret; correlatable across events within one process lifetime; do not log unhashed session_id elsewhere. The `_PROCESS_SECRET` rotates on every restart so admin-token leak yields uncorrelatable digests across restarts."
2. INSTALLATION.md mentions:
   - `ROUTING_EVENTS_STORE_RAW_QUERIES=1` (debugging only, off in prod)
   - `ROUTING_EVENTS_REDACT_KB=1` (multi-tenant deployments — required when KB names encode sensitivity, see [[F-SEC-2]])

### Step 13 — Frontend dashboard update (Validation Q4 — in-Sprint scope)
1. Audit `static/analytics.html` for every `e.query` / `event.query` / `.query` read; grep returns ~6-12 sites in routing analytics page
2. Replace with `e.query_redacted?.sha256_16 ?? '(redacted)'`; render small `len=N` badge next to the hash
3. Add `mode_downgrade` rate panel: count events where `mode_downgrade === true` divided by total routing events in window — relies on field plumbed in Phase 03 ([[F-FMA-03]])
4. If `ROUTING_EVENTS_REDACT_KB=1` deployment: dashboard shows hashed KB id; group-by-kb chart still works (group key is the hash)
5. Smoke test (manual, recorded in Phase 05 Step 9): hit `/static/analytics.html` after a few `/ask` queries → no `undefined` cells, hash badges render, mode_downgrade panel populates

<!-- Updated: Validation Session 1 - Q4 chose in-Sprint frontend update over follow-up plan -->

## Todo List

- [ ] _PROCESS_SECRET (token_bytes(32) at module init)
- [ ] _hmac_short helper (HMAC-SHA256 keyed)
- [ ] _redact_query, _redact_kb helpers
- [ ] All 4 record_* functions redact by default
- [ ] session_id always hashed
- [ ] Raw storage env-gated
- [ ] KB redaction env-gated (default off; required for multi-tenant)
- [ ] Age eviction (7 days) with epoch default=0 (legacy-event safe)
- [ ] On-import scrub: stamp epoch=0 on events lacking it
- [ ] get_routing_events strips raw defensively
- [ ] Analytics endpoint tests updated for confidence-timeline AND mismatched-queries
- [ ] mismatched-queries pairing key changed to redacted hash
- [ ] `static/analytics.html` updated: `e.query_redacted?.sha256_16` reads; length badge; mode_downgrade rate panel
- [ ] All 11 new tests pass
- [ ] Existing routing-analytics tests pass

## Success Criteria

- 6 new tests pass
- Hand-run: send 10 queries, hit `/api/analytics/routing/confidence-timeline` → no raw query text in response
- Set env flag, restart, repeat → query hashes visible (lengths sane)

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Frontend dashboard reads `e.query` field directly | Resolved | — | Step 13 ships dashboard update in same PR (Validation Q4); Phase 05 Step 9 smoke-tests rendered page |
| Hash collisions enable de-anon if attacker has dictionary | Was: low | Was: low | Replaced unkeyed `sha256[:16]` with HMAC keyed by process-secret; rainbow-table attack against admin-token leak no longer trivial. ([[F-SEC-1]]) |
| 7-day eviction loses data needed for trend analysis | Medium | Low | Configurable via env; prod default 7 days |
| Existing `e["session_id"]` callers break | Medium | Medium | Grep + rename to `session_id_hash`; PR-cycle catches |
| Multi-tenant deployment leaks via `kb` + `session_id_hash` correlation | High in multi-tenant | High | `ROUTING_EVENTS_REDACT_KB=1` switches `kb` to HMAC bucket; flag default OFF for single-tenant analytics utility ([[F-SEC-2]]) |
| `mismatched-queries` endpoint not updated → silent leak or silent break post-merge | Eliminated | — | Endpoint added to Modify list; dedicated test asserts redacted response and pairing-on-hash ([[F-SEC-3]]) |
| Legacy in-memory events without `epoch` field never evict | Eliminated | — | `_evict_stale` defaults missing-epoch to 0 (ancient); on-import scrub stamps existing entries ([[F-EVICTION]]) |
| `_PROCESS_SECRET` regenerates on restart → cross-restart correlation breaks | Acceptable | Low | Documented; analytics dashboards retain within-process correlation; multi-process deployments should not rely on long-range correlation |

## Security Considerations

- HMAC-keyed redaction defends against admin-token compromise — ephemeral process-secret means an exfiltrated 7d event window cannot be rainbow-tabled against a known query corpus. Bare `sha256(query)[:16]` (the previous design) was broken against the precise threat model the redaction claimed to defend ([[F-SEC-1]])
- Session correlation possible via hash but not reversible without the process secret
- Cross-restart correlation deliberately broken: secret rotates with the process
- Multi-tenant deployments MUST set `ROUTING_EVENTS_REDACT_KB=1`; otherwise `kb` + `session_id_hash` is a session-to-topic side-channel ([[F-SEC-2]])
- Raw mode explicitly opt-in (logged at startup)

## Next Steps

- Phase 05 verification gate
