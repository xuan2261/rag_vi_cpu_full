# Phase 03 — Deferred-Feature Labeling (Not-Instrumented)

## Context Links
- `core/kb_router_crag.py` (`validate_retrieval`), `core/kb_router.py:349` (delegate, never called from /ask)
- `core/routing_events.py:103,128,154` (record_routing_overridden / _crag_retry / _disambiguation_resolved — never called in prod; verified only referenced in tests)
- Analytics endpoints: `/api/analytics/routing/override-rate`, `/crag-retry-rate`, `/mismatched-queries`

## Overview
- Priority: P2
- Status: pending
- CHOSEN APPROACH: label these features as not-yet-integrated. Do NOT wire runtime behavior.
- Goal: stop misleading "perfect 0.0/[]" analytics being read as real signal.

## Key Insights
- `validate_retrieval` + its delegate exist but are never invoked from the /ask path → dead feature, deferred.
- The three `record_*` emitters are never called, so the routing analytics endpoints always return `0.0` / `[]`,
  which an admin can misread as "no overrides ever happened" rather than "not measured".

## Requirements
- Functional: CRAG validate module carries a clear docstring stating it is not integrated; no misleading claim remains.
- Functional: each affected analytics endpoint response includes an explicit `"instrumented": false`
  (or `status: "not_instrumented"`) marker.
- Non-functional: no behavioral wiring; numbers stay deferred.

## Related Code Files
- Modify: `core/kb_router_crag.py` (module/function docstring note), `core/kb_router.py` (delegate docstring)
- Modify: analytics route module serving routing endpoints (locate exact file during GREEN; grep
  `override-rate`/`crag-retry-rate`/`mismatched-queries`)
- Create: `tests/test_routing_analytics_not_instrumented_marker.py`

## Implementation Steps
1. RED — add `tests/test_routing_analytics_not_instrumented_marker.py`:
   - `test_override_rate_reports_not_instrumented`, `test_crag_retry_rate_reports_not_instrumented`,
     `test_mismatched_queries_reports_not_instrumented`: each asserts the response carries `instrumented is False`
     (or `status == "not_instrumented"`).
   - Run → fails (marker absent).
2. GREEN — add the marker field to each endpoint's payload. Keep existing data fields (0.0/[]) for shape stability.
3. GREEN — add docstring note to `kb_router_crag.validate_retrieval` and the `kb_router.py:349` delegate:
   "Not yet integrated into the /ask path; retained for a future routing-validation feature."
   Comment must state the why (deferred integration), NOT reference any plan/finding code.
4. Blast radius — `pytest tests/ -v`; check existing routing-analytics tests
   (`test_routing_analytics_endpoints.py`, `test_analytics_routing_redaction.py`) still pass.

## Todo List
- [ ] Add failing not-instrumented marker tests (3 endpoints)
- [ ] Add marker field to each endpoint
- [ ] Add deferred-integration docstrings (CRAG validate + delegate)
- [ ] Full suite green

## Success Criteria
- All three endpoints expose the not-instrumented marker; docstrings updated; no behavioral change.

## Risk Assessment
- Low: additive response field. Confirm no frontend/dashboard test asserts an exact key set (grep static dashboards if needed).

## Security Considerations
- None new; reduces operational risk of misreading analytics.

## Next Steps
- Independent of other phases; safe to land last.
