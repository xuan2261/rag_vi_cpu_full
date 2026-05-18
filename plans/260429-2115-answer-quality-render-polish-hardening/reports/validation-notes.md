---
type: validation-notes
date: 2026-04-29
plan: plans/260429-2115-answer-quality-render-polish-hardening
---

# Validation Notes

## Critical Questions

| Question | Answer |
|----------|--------|
| Is this fixing a real user-visible issue? | Yes. MHTML shows query 1/3 readability issues despite passing hard gates. |
| Is backend redesign needed? | No. Current RAG answers pass accuracy checks; residual issues are mostly presentation and observability. |
| Can fixes be tested without live LLM? | Mostly yes. Use fixtures, saved JSON/MHTML, and unit tests. Live LLM remains final acceptance. |
| Is preserving `a)/b)/c)/d)` required? | Not currently. Render as readable bullets unless user demands legal labels. |
| Is `stream_final_changed` itself a failure? | No. It becomes actionable only when clean-to-final semantic changes are unexplained or harmful. |
| Should low-confidence be shown to users? | No for this plan. Keep debug/metrics only. |

## Acceptance Gates

- Phase tests pass independently.
- `python -m py_compile` passes for changed Python files.
- `node --check` passes for inline JS.
- Targeted pytest files pass.
- Full `pytest tests -q` passes before final claim.
- Live 10-query regression passes with no placeholder/citation/range failures.
- Browser/MHTML verification confirms improved structure for query 1 and query 3.

## Unresolved Questions

- Need exact artifact if user wants `Điều 6` preservation treated as confirmed bug rather than hardening risk.
