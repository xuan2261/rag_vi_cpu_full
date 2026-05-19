---
phase: 10
title: "UI two-tier and analytics"
status: pending
priority: P2
effort: "1.5d"
dependencies: [9]
---

# Phase 10: Two-Tier UI + Routing Analytics

## Overview

End-user view: KB hoàn toàn ẩn, chỉ thấy badge "Đang tìm trong: X" sau khi route + disambiguation prompt khi cần. Admin view: full dropdown override + routing confidence + top-3 candidates + override toggle. Analytics dashboard mở rộng với routing metrics.

## Requirements

**Functional:**

End-user UI:
- Không hiển thị KB dropdown.
- Hiển thị badge "🔍 Đang tìm trong: <display_name>" khi mode=BADGE hoặc SILENT (silent: hiển thị nhỏ, không obtrusive).
- Disambiguation modal/inline: "Câu hỏi của bạn có thể liên quan đến (1) X hoặc (2) Y. Bạn muốn cái nào?"
- "Tìm trong nguồn khác" button → unlock session_kb_state.

Admin UI:
- KB dropdown hiển thị (existing behavior preserved).
- Toggle "Auto-route" (default ON) — OFF buộc dùng dropdown.
- Sidebar panel: routing confidence, top-3 candidates, raw scores.
- Override button per query.
- Routing analytics page:
  - KB distribution (pie chart)
  - Routing mode distribution (silent/badge/disambiguate/tiebreak)
  - Low-confidence rate timeline
  - Override rate
  - Top 10 queries route mismatched (where user override differed from auto)
  - CRAG retry rate

Role gating:
- Detect role via existing `core/auth.require_admin` cookie/session.
- Frontend: render different views based on role flag từ `/api/v1/auth/me` (or similar existing endpoint).

**Non-functional:**
- No new JS framework — extend existing vanilla JS in `static/index.html`.
- Charts via existing `static/libs/chart.min.js`.

## Architecture

```
static/index.html
  ├── Role detection on load → renders end-user OR admin shell
  ├── End-user shell: question input + chat history + routing badge area
  ├── Admin shell: existing UI + auto-route toggle + routing debug sidebar
  ├── Disambiguation modal component (shared)
  └── analytics.html — extend existing dashboard

routes/analytics.py
  └── New endpoints:
       GET /api/analytics/routing/distribution
       GET /api/analytics/routing/confidence-timeline
       GET /api/analytics/routing/override-rate
       GET /api/analytics/routing/mismatched-queries

core/rag_logger — log structured events:
  • routing_decided: kb, mode, confidence, top3
  • routing_overridden: original_kb, user_kb
  • crag_retry: original_kb, retry_kb, original_score, retry_score
  • disambiguation_resolved: presented_options, user_choice
```

## Related Code Files

- **Modify:** `static/index.html` (~300 lines added/modified)
- **Modify:** `static/analytics.html` (~150 lines added)
- **Modify:** `routes/analytics.py` (4 new endpoints)
- **Modify:** `core/rag_logger.py` (4 new event types if not extensible)
- **Create:** `tests/test_routing_analytics_endpoints.py`
- **Modify:** `docs/USER_GUIDE.md` (document end-user UX)
- **Modify:** `docs/API_REFERENCE.md` (document new endpoints + AskResponse.routing_metadata)

## TDD Implementation Steps

### Step 1 — Write failing tests for analytics endpoints
- `test_routing_distribution_endpoint_returns_kb_counts`
- `test_routing_distribution_filters_by_date_range`
- `test_routing_distribution_admin_only`
- `test_confidence_timeline_returns_buckets`
- `test_override_rate_endpoint`
- `test_mismatched_queries_endpoint_returns_top_n`

### Step 2 — Implement analytics endpoints
- Query existing logger sink (file or DB tùy hệ).
- Run tests — pass.

### Step 3 — Write failing tests for logger event extension
- `test_log_routing_decided_event_persists_with_required_fields`
- `test_log_routing_overridden_event`
- `test_log_crag_retry_event`
- `test_log_disambiguation_resolved_event`

### Step 4 — Implement logger event types
- Extend rag_logger if cần; reuse existing infra.
- Run tests — pass.

### Step 5 — Frontend: end-user view
- Render logic: hide KB dropdown if not admin.
- Routing badge component (badge area below question input).
- Disambiguation modal (vanilla JS modal pattern existing in code).
- "Tìm nguồn khác" button → call clear-session-lock endpoint.

### Step 6 — Frontend: admin view
- Existing UI preserved.
- Add auto-route toggle (default ON).
- Routing debug sidebar: shown when toggle ON, displays last routing decision.
- Override button → POST với explicit kb + log override event.

### Step 7 — Frontend: analytics page
- 4 new chart components.
- Route through existing analytics.html page structure.

### Step 8 — Manual UI test on browser
- 3 personas:
  - End-user: chitchat, clear question, ambiguous question, multi-turn topic shift.
  - Admin auto-on: same flows + see debug sidebar.
  - Admin auto-off: behaves like legacy.
- Each scenario: visual verification + console log check.

### Step 9 — Cross-browser sanity
- Chrome + Firefox (both available; codebase already targets these).

### Step 10 — Docs update
- USER_GUIDE.md: end-user UX docs.
- API_REFERENCE.md: new endpoints + routing_metadata schema.
- system-architecture.md: routing flow diagram.

## Success Criteria

- [ ] All ≥10 backend tests pass
- [ ] End-user view does not show KB dropdown
- [ ] Admin view preserves all legacy controls + adds new ones
- [ ] Analytics page renders 4 charts correctly với real data
- [ ] Disambiguation modal works on end-user và admin views
- [ ] Manual test: 3 personas × 4 scenarios = 12 paths verified
- [ ] Docs updated (USER_GUIDE, API_REFERENCE, system-architecture)

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Vanilla JS độ phức tạp tăng cao | Tách component nhỏ; nếu vượt 1500 LOC trong index.html → consider modularization (Phase 2+) |
| Role detection security flaw (frontend role flag không phải authority) | Backend luôn enforce qua require_admin; frontend role flag chỉ để render UI |
| Charts không render với dữ liệu rỗng | Empty state handling cho mỗi chart |
| Admin analytics chứa PII queries của user | Document privacy expectations; queries hiển thị mismatched có thể anonymize sau |
| Streaming + disambiguation UI conflict | Disambiguation = non-streaming → UI cần handle 2 response types |
