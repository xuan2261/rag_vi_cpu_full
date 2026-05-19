---
phase: 6
title: "Session-lock"
status: pending
priority: P2
effort: "1d"
dependencies: [3]
---

# Phase 6: Session-Lock + Topic-Shift Detection

## Overview

Multi-turn UX: lock KB sau 2 lần liên tiếp route đúng cùng KB → câu sau dùng KB đã lock. Unlock khi: explicit user action / topic-shift (cosine distance > 0.4 vs session centroid) / pronoun reference inherits.

## Requirements

**Functional:**
- `SessionKBState` per session_id: `locked_kb`, `recent_routes` (last 3), `query_centroid`.
- `should_inherit_kb(session_id, query, query_emb) → str | None`:
  - Return locked_kb nếu đang lock + không topic-shift.
  - Return locked_kb nếu pronoun ref + len<15.
  - Return None nếu unlock.
- `update_session_after_route(session_id, kb, query_emb)`:
  - Append to recent_routes.
  - Lock if last 2 cùng KB với high confidence.
  - Update centroid (running mean of last 3 embeddings).
- `unlock_session(session_id)` — explicit reset.

**Non-functional:**
- Storage: in-memory per session (TTL ngắn, ~30 phút).
- Tích hợp với `core/conversation_memory.py` đang có (không tạo store mới).

## Architecture

```
core/session_kb_state.py (NEW, ~120 LOC)
  ├── SessionKBState dataclass: locked_kb, recent_routes, query_centroid, last_updated
  ├── SessionKBStore — in-memory dict {session_id: SessionKBState}
  │     • get(session_id) → SessionKBState | None
  │     • update(session_id, kb, query_emb)
  │     • should_inherit(session_id, query, query_emb) → str | None
  │     • unlock(session_id)
  │     • cleanup_expired(ttl_minutes=30)
  └── get_session_kb_store() singleton

Pronoun ref tokens (Vietnamese): {nó, đó, này, đây, trên, dưới, vừa rồi, kia, đấy}
Topic-shift threshold: cosine_dist(query_emb, centroid) > 0.4
Lock trigger: 2 consecutive routes to same KB với mode=SILENT
```

## Related Code Files

- **Create:** `core/session_kb_state.py`
- **Modify:** `core/conversation_memory.py` (hook for cleanup expiration alongside conversation TTL)
- **Create:** `tests/test_session_kb_state.py`

## TDD Implementation Steps

### Step 1 — Write failing tests for state initialization
- `test_get_unknown_session_returns_none`
- `test_update_creates_state_for_new_session`
- `test_state_persists_across_updates_within_ttl`

### Step 2 — Implement SessionKBStore basics
- Dict + dataclass + TTL eviction.
- Run tests — pass.

### Step 3 — Write failing tests for lock trigger
- `test_lock_triggered_after_2_consecutive_silent_routes_same_kb`
- `test_lock_not_triggered_for_non_silent_routes`
- `test_lock_not_triggered_for_different_kbs`

### Step 4 — Implement lock logic
- Run tests — pass.

### Step 5 — Write failing tests for centroid + topic-shift
- `test_centroid_running_mean_of_last_3_embeddings`
- `test_topic_shift_detected_when_distance_above_threshold`
- `test_topic_shift_not_detected_for_similar_query`

### Step 6 — Implement centroid + shift detection
- Numpy mean + cosine distance.
- Run tests — pass.

### Step 7 — Write failing tests for pronoun inheritance
- `test_pronoun_ref_short_query_inherits_locked_kb`
- `test_pronoun_ref_long_query_does_not_inherit` (>15 tokens → still re-route)
- `test_no_pronoun_no_inherit` (no lock, no pronoun → None)

### Step 8 — Implement pronoun inheritance
- Tokenize Vietnamese, check token set intersection.
- Run tests — pass.

### Step 9 — Write failing tests for should_inherit dispatcher
- `test_inherit_when_locked_and_no_topic_shift`
- `test_no_inherit_when_topic_shift_detected`
- `test_inherit_when_pronoun_ref_present`
- `test_no_inherit_when_no_lock_no_pronoun`
- `test_unlock_clears_state`

### Step 10 — Implement dispatcher + unlock
- Run tests — pass.

### Step 11 — TTL cleanup test
- `test_cleanup_expired_removes_old_sessions`
- Run with mocked datetime.

## Success Criteria

- [ ] All ≥16 tests pass
- [ ] Manual multi-turn QA: 5-turn conversation about 1 topic → KB locks; explicit topic shift → KB unlocks
- [ ] No memory leak: TTL cleanup verified after 1000 sessions

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Wrong KB locked early → all subsequent queries wrong | UI cung cấp "Tìm trong nguồn khác" button (Phase 10) để force unlock |
| Centroid drift over long conversations | Sliding window (last 3), không full history |
| Pronoun heuristic false-positive (vd: "Điều này quy định gì?" — "này" là pronoun nhưng vẫn cần re-route) | Combine pronoun + len<15 + lock present (3 conditions all must hold) |
| Multi-process server (uvicorn workers) → state not shared | **Single-worker confirmed** (`index_and_run.py:512` no `workers=`). In-memory store acceptable. Multi-worker shared state (Redis/sticky session) deferred to Phase 2+. |

<!-- Updated: Validation Session 1 — single-worker assumption verified -->
