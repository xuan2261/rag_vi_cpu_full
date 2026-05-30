---
phase: 09
title: "Input validation & low-risk cleanup"
status: complete
priority: P3
effort: 3-4h
dependencies: []
---

# Phase 09 — Input validation & low-risk cleanup

Findings: **LOW batch** (gathered from the consolidated report's LOW section).

## Overview
A batch of low-severity hygiene items, none crash-causing:
1. ~~sync `/ask` global concurrency cap~~ — **CUT (red-team F4, YAGNI).** Single-worker FastAPI threadpool ALREADY bounds concurrency (~40 threads default); "flood piles up" is already capped. The finding is LOW; adding a semaphore + 429 + a config knob nobody asked for is gold-plating on a LAN tool with known users. Removed from scope.
2. `routes/knowledge_base.py:485` — reflects `file_path` back into the response message (minor info reflection).
3. `/ask/sessions/stats` (`routes/ask_session_endpoints.py`) exposes session counts. **NOTE:** this route is ALREADY an intentional public entry in `PUBLIC_ALLOWLIST` (`tests/test_auth_route_enumeration.py:35`). So "gate it" is WRONG — gating contradicts the sanctioned allowlist and would break that test. Reframe: if the counts are deemed too revealing, trim the RESPONSE to a coarse non-sensitive aggregate; do NOT add `require_admin` (that needs an allowlist removal + product decision). Default: leave as-is unless the user wants the response trimmed.
4. chitchat `early_response` on the sync `/ask` path (`routes/ask_routing.py`) is not passed through `sanitize_answer` (the stream path is).
5. `routes/models.py:231` — reranker is dynamically imported inside the handler (move import to module scope).

(Per-process cooldowns are accepted as-is under single-worker; not in scope.)

## Requirements
- KB response messages do not reflect raw `file_path`.
- chitchat early-response on sync path goes through `sanitize_answer` (consistency with stream path).
- Reranker import lifted to module scope in `models.py`.
- `/ask/sessions/stats`: leave public (it is sanctioned). Optionally trim the response to a coarse aggregate IF the user requests — do NOT gate.

## Architecture
Each item is local. The chitchat consistency fix routes the sync-path chitchat branch through the same `sanitize_answer` the streaming path already uses. No semaphore, no new config knob.

## Related Code Files
**Modify:**
- `routes/knowledge_base.py:485` — remove raw `file_path` from the message.
- `routes/ask_routing.py` — route chitchat `early_response` through `sanitize_answer`.
- `routes/models.py:231` — move reranker import to module scope.
**Conditionally modify (only if user wants response trimmed):**
- `routes/ask_session_endpoints.py` (`/ask/sessions/stats`) — coarsen the response; keep it public (do NOT touch `PUBLIC_ALLOWLIST`).
**Do NOT modify:**
- `routes/ask.py:362` — no concurrency cap (cut). Threadpool is the cap.
- `tests/test_auth_route_enumeration.py:35` — leave `/ask/sessions/stats` in the allowlist.
**Read for context:**
- `routes/ask_streaming_handler.py` (how the stream path calls `sanitize_answer`).
**Create:**
- `tests/test_low_risk_hardening_batch.py`

## Implementation Steps
1. **(TDD first)** Write `tests/test_low_risk_hardening_batch.py`:
   - `test_kb_message_does_not_reflect_file_path` — trigger the path-bearing branch; assert no raw `file_path` in the message.
   - `test_chitchat_early_response_is_sanitized` — chitchat answer containing an HTML vector → output sanitized on the sync path.
   Run → fail.
2. Implement items 2, 4, 5; lift the `models.py` import (covered by import smoke + existing model tests). For item 3, only act if the user asks to trim the response.
3. Run `pytest tests/test_low_risk_hardening_batch.py -v` → green; run ask/models/session regression INCLUDING `test_auth_route_enumeration.py` (confirm allowlist unchanged).

## Todo List
- [ ] Write failing batch tests (file_path reflection + chitchat sanitize)
- [ ] Stop reflecting file_path in KB message
- [ ] Sanitize chitchat early_response on sync path
- [ ] Lift reranker import to module scope
- [ ] (NOT doing: concurrency-cap semaphore — cut, F4)
- [ ] (NOT gating /ask/sessions/stats — already sanctioned public; trim response only if user asks)
- [ ] Green tests + regression (incl. auth-enumeration unchanged)

## Success Criteria
- file_path no longer reflected; chitchat sanitized on sync path; reranker import at module scope; `PUBLIC_ALLOWLIST` unchanged; full suite green.

## Risk Assessment
- **Likelihood Low / Impact Low:** the chitchat sanitize must not corrupt legitimate short answers. Mitigation: reuse the exact `sanitize_answer` the stream path already uses (behavior parity).
- **Conflict avoided:** the original "gate /ask/sessions/stats" would have broken `test_auth_route_enumeration.py` (route is an explicit allowlist entry). Reframed to response-trim-only.
- Sequence AFTER Phase 02 (both originally touched `ask.py`; now Phase 09 no longer touches `ask.py`, but keep order to avoid churn on adjacent ask-module files).
