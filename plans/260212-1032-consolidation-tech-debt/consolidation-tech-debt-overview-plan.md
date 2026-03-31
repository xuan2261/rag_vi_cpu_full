# Plan: Consolidation & Technical Debt Resolution

**Created:** 2026-02-12 | **Status:** pending | **Branch:** master
**Based on:** [brainstormer-260212-1012-comprehensive-project-analysis.md](../reports/brainstormer-260212-1012-comprehensive-project-analysis.md)

---

## Objective

Consolidate codebase quality trước khi phát triển features mới (v2.6+). Fix security issues, chuẩn hóa patterns, tăng test coverage, cleanup dead code.

## Target Outcome
- Security score: 5/10 → 8/10
- Code Quality score: 6/10 → 8/10
- Test Coverage: 26% → 60%+ module coverage
- Maintainability: 6/10 → 8/10

---

## Phases Overview

| Phase | Tên | Priority | Effort | Status |
|-------|-----|----------|--------|--------|
| 1 | [Critical Security Fixes](phase-01-critical-security-fixes.md) | CRITICAL | 2-3h | pending |
| 2 | [Dead Code Cleanup](phase-02-dead-code-cleanup.md) | HIGH | 1h | pending |
| 3 | [Error Response Standardization](phase-03-error-response-standardization.md) | HIGH | 4-6h | pending |
| 4 | [Exception Handling Improvement](phase-04-exception-handling-improvement.md) | HIGH | 4-6h | pending |
| 5 | [Test Coverage for Core Modules](phase-05-test-coverage-core-modules.md) | HIGH | 8-12h | pending |
| 6 | [File Size Reduction](phase-06-file-size-reduction.md) | MEDIUM | 6-8h | pending |

**Total estimated effort:** 25-36h (3-4 working days)

## Dependencies

```
Phase 1 (Security) ── no deps, do first
Phase 2 (Cleanup)  ── no deps, can parallel with Phase 1
Phase 3 (Errors)   ── no deps, can parallel
Phase 4 (Exceptions) ── after Phase 3 (uses same error patterns)
Phase 5 (Tests)    ── after Phase 1, 3, 4 (test the fixed code)
Phase 6 (File Size) ── after Phase 5 (tests protect refactoring)
```

## Success Criteria

1. Zero `eval()` usage in production code
2. All 10 singletons thread-safe with `threading.Lock()`
3. 100% routes use `error_response()` from `core/responses.py`
4. Zero bare `except Exception:` (all have specific types or logging)
5. 6 high-priority core modules have unit tests
6. No files > 500 LOC in core/ or routes/
7. All dead code removed (root shims, nul, old prompts)
8. All 311+ existing tests still pass after changes

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Refactoring breaks existing functionality | HIGH | Run tests after each phase |
| Error response changes break frontend | MEDIUM | Test frontend manually after Phase 3 |
| File splitting introduces import errors | MEDIUM | Deprecation shims + grep for callers |
| Thread-safety fix changes startup behavior | LOW | Test singleton initialization order |
