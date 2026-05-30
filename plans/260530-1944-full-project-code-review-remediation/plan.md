---
title: "Full-Project Code Review Remediation"
description: "TDD remediation of 1 CRITICAL + 5 HIGH + 15 MEDIUM + ~6 LOW findings from the 2026-05-30 adversarial review, hardened by a 4-reviewer red-team pass."
status: complete
priority: P1
effort: ~6-9d
branch: master
tags: [security, rag-quality, concurrency, remediation, tdd]
created: 2026-05-30
---

# Full-Project Code Review Remediation

Remediates findings from the 5-domain adversarial code review, revised after a
4-reviewer red-team pass. Several issues were partly introduced by Sprint 3/4
work: auth router-level hardening (C1) and the prompt-delimiter sanitizer (M6).
Single-worker is enforced (`index_and_run.py:17`), so all "multi-worker" races
are out of scope — only intra-process (threadpool) races remain in scope.

## Context / source of truth
- Consolidated report: `plans/reports/consolidated-full-project-adversarial-code-review-260530-1944-report.md`
- Sub-reports (same folder, dated 260530-1922): routes-api, rag-pipeline, state-config-persistence, frontend-and-diff, security-boundary.
- Red-team reports (same folder): security-adversary, failure-mode-analyst, assumption-destroyer, scope-complexity-critic.
- C1 background (lead-investigated, do not re-investigate): `docs/journals/260524-sprint-4-security-and-test-suite-fixes.md` §B + CHANGELOG 2.5.5.

## Severity counts
1 CRITICAL · 5 HIGH · 15 MEDIUM · ~6 LOW.

## Phases

| # | Title | Severity | Priority | Needs Confirm | Status |
|---|-------|----------|----------|---------------|--------|
| 01 | Restore public read endpoints with path redaction | CRITICAL (C1) | P1 | CONFIRMED (public+redact) | done |
| 02 | Server output info-leak hardening | HIGH (H2,M2,M9,M10) | P1 | no | done |
| 03 | XSS sanitizer robustness (regex-only) | HIGH (H5) | P1 | no | done |
| 04 | Input-boundary security hardening | MEDIUM (M6,M8,M15) | P2 | no | done |
| 05 | Concurrency safety locks (intra-process) | HIGH+MED (H3,M3,M12; M4=P3 opt) | P1-P2 | no | done |
| 06 | Session memory lifecycle (no thread) | HIGH (H4) | P2 | no | done |
| 07 | RAG retrieval quality (alpha at call site) | MEDIUM (M1,M13,M14) | P2 | CONFIRMED (single-KB→route) | done |
| 08 | Heavy operation backgrounding + atomic rebuild | MEDIUM (M11) | P3 | no | done |
| 09 | Input validation & low-risk cleanup | LOW (batch) | P3 | no | done |
| 10 | Groundedness validation wiring | HIGH (H1) | P2 | CONFIRMED (soft+retry@0.5) | done |
| 11 | Config precedence unification | MEDIUM (M5) | P2 | CONFIRMED (env wins) | done |
| 12 | Chunk dedup order collision | MEDIUM (M7) | P2 | CONFIRMED (fix now) | done |

## Dependencies / ordering
- **Phase 01 is independent and ship-ready alone** — it restores the broken public chat UI. Do this first.
- **Phases 02-09 are mostly independent** of each other and of Phase 01. Phase 05 (locks) and Phase 06 (session lifecycle) touch different files (no overlap). Phase 09 no longer touches `ask.py` (concurrency-cap cut), but keep it after Phase 02 to avoid churn on adjacent ask-module files.
- **Phase 08:** the atomic-rebuild fix (`index_and_run.py:352-360`) must land BEFORE/with backgrounding — backgrounding a non-atomic rebuild converts a visible 500 into silent index corruption (red-team F1).
- **Phases 10, 11, 12 — ALL CONFIRMED (validate 2026-05-30)**, no longer gated: P10 soft-warning+retry@0.5, P11 env `CTX_LEN` wins, P12 fix-now with backward default. P07/M13 single-KB → route to sole KB. All 12 phases ready to implement.
- **Phase 01: PUBLIC + REDACT approach CONFIRMED by user 2026-05-30** — ready to implement.

## User-confirmation summary — ALL RESOLVED (validate 2026-05-30)
- **Phase 01 (C1): CONFIRMED — PUBLIC + REDACT.** Public GET `/kbs` (list) + GET `/models`, but redact ALL absolute filesystem paths from the `/models` body. KB-management panels (`/kbs/{id}`, `/documents`, `/documents/analyze`) STAY admin-gated. Exactly two `PUBLIC_ALLOWLIST` entries.
- **Phase 07 (M13): CONFIRMED — route to sole KB.** Below-floor off-topic query on a single-go-live-KB install still routes to that KB (downstream "không tìm thấy" handles relevance); no disambiguate dead-end.
- **Phase 10 (H1): CONFIRMED — soft-warning + retry @ 0.5.** Wire `assess_hallucination_score`; threshold 0.5 (named constant); above-threshold triggers retry + soft warning, NOT hard-invalidation; not-found answers exempt.
- **Phase 11 (M5): CONFIRMED — env `CTX_LEN` wins (option A).** `app_config.json` is fallback-only; restore single-source-of-truth; align docs.
- **Phase 12 (M7): CONFIRMED — fix now + backward default.** Add `chunk_index` to dedup key with `meta.get("chunk_index", 0)`; no forced re-index.

## Out of scope (declared)
- `static/analytics.html` calls 11 endpoints, 10 admin-gated (only `/api/analytics/overview` public) and has no token handling — so it breaks like C1 if treated as public. **Declared admin-only**; not covered by any phase. If analytics must be public, it needs its own phase (red-team M-RT1).

## Red Team Review

Session 2026-05-30. Four hostile reviewers ran against the v1 plan: **security-adversary**, **failure-mode-analyst**, **assumption-destroyer**, **scope-complexity-critic**. Dispositions below; all Accepted findings applied to the named phase.

| Reviewer / ID | Finding | Sev | Disposition | Applied to |
|---|---|---|---|---|
| sec F1 | Phase 01 un-gates ALL GETs; checklist said "non-GET only" → 7 sensitive GETs left public | CRIT | Accept | 01 (re-gate table incl. 7 GETs) |
| sec F2 | `GET /models` 200 body leaks absolute paths; "no more sensitive than /ask" false | CRIT | Accept | 01 (redact /models body) |
| sec F3 | `PUBLIC_ALLOWLIST` widening unconstrained; safety-net test invites wrong fix | HIGH | Accept | 01 (exactly-2-entries constraint) |
| sec F4 | Phase 04 wrap `:478` in `safe_filename` is stale + breaks nested deletes | MED | Accept | 04 (drop wrap; keep safe_join ADS) |
| sec F5 | Phase 04 M6 reorder only fixes multi-line; inline single-line injection survives | MED | Accept | 04 (de-anchor role regex + prose test) |
| sec F6 | Phase 03 keeps denylist regex as prod; argues bleach should be required | MED | Reject (user chose regex-only; see scope F5) | 03 (residual risk accepted in writing) |
| fail F1 | Phase 08 backgrounds a non-atomic rebuild → silent corrupt-index rollback hole | CRIT | Accept | 08 (atomic rebuild FIRST + finally) |
| fail F2 | Phase 07 M1 targets dead `calculate_hybrid_score`; TDD can't fail-first | HIGH | Accept | 07 (full rewrite; call-site fix) |
| fail F3 | Phase 05 M12 false "dead code"; deleting atomic_write breaks 4 tests | HIGH | Accept | 05 (mkstemp in-place, no delete) |
| fail F4 | Phase 05 H3 "mirror exactly" wrong — reranker lacks restore-on-failure | MED-HIGH | Accept | 05 (lock + add restore-on-failure) |
| fail F5 | Phase 08 "mirror go-live" mismatch (kb_name-keyed, no job_id) + pool starvation | MED | Accept | 08 (per-kb single-flight + pool isolation) |
| fail F6 | Phase 07 M13 single-KB disambiguate dead-end | MED | Accept | 07 (single-KB-aware handling + confirm) |
| fail F7 | Phase 05 M4 build-then-swap infeasible for a held-reference singleton | MED | Accept | 05 (M4 → lock-or-docstring, downgraded) |
| fail F8 | Phase 06 LRU recency not refreshed on reads → active session evicted | MED | Accept | 06 (bump recency on active reads) |
| scope F1 | Phase 06 background sweeper over-engineered for ~3KB/session | HIGH | Accept | 06 (cut thread; sweep-on-insert) |
| scope F2 | Phase 05 M4 mostly theoretical under GIL | MED | Accept | 05 (M4 downgraded to P3/optional) |
| scope F3 | Phase 05 M12 should be 1-line mkstemp, not adopt+delete bundle | MED | Accept | 05 (mkstemp in place) |
| scope F4 | Phase 09 concurrency-cap semaphore = YAGNI (threadpool already caps) | MED | Accept | 09 (cut semaphore) |
| scope F5 | Phase 03 prefer regex-only, drop bleach dependency | MED | Accept (user-confirmed) | 03 (no bleach dep) |
| scope F6 | Phase 12 branch (B) "no sub-split" is false (`chunking.py:131-134`) | LOW | Accept | 12 (narrow confirm; branch B dead) |
| scope F7 | Phase 05 M3 — `_analytics_store` partly redundant vs SQLite buffer | LOW | Note (deque(maxlen) chosen; full removal deferred) | 05 |
| assum H-RT2 / M-RT1 | Phase 01 — KB-mgmt panels + analytics.html also break w/o token | HIGH/MED | Accept | 01 (documented tradeoff) + plan (analytics out-of-scope) |

Net effect: Phase 01 expanded (redact + full re-gate), Phase 07 + 08 substantially rewritten, Phase 05 trimmed (M4 down, M12 minimal) + corrected (reranker restore), Phase 06 + Phase 09 trimmed (cut thread, cut semaphore), Phase 03 + 04 + 12 corrected for stale/false premises.

## Verification baseline
`pytest tests/` (~1497 tests) must stay green after each phase. Each phase adds new failing tests first (TDD), then turns them green without breaking the baseline. Phases that touch `atomic_write.py`/`_atomic_io.py` (05) and `PUBLIC_ALLOWLIST` (01, 09) must keep the existing `test_atomic_*` and `test_auth_route_enumeration.py` green.

## Validation Log

### Session 2026-05-30
**Verification pass:** SKIPPED per guard — `## Red Team Review` already carries file:line verification evidence from 4 reviewers + lead cross-verification. No `[UNVERIFIED]` tags present. 0 failures to surface.

**Interview — 4 decision points resolved (all previously gated phases now unblocked):**

| Phase | Question | Decision |
|---|---|---|
| 10 (H1) | Groundedness wiring + threshold + retry interaction | Wire `assess_hallucination_score`; threshold **0.5** (named const); **soft-warning + retry** via orchestrator, NOT hard-invalidate; not-found exempt |
| 11 (M5) | `n_ctx` precedence: env vs runtime-config | **env `CTX_LEN` wins** (option A); `app_config.json` = fallback; align docs to single-source-of-truth |
| 12 (M7) | Chunk dedup fix-now vs defer | **Fix now** + `meta.get("chunk_index", 0)` backward default (no forced re-index) |
| 07 (M13) | Single-go-live-KB below-floor handling | **Route to sole KB** (downstream "không tìm thấy" handles relevance); no disambiguate dead-end |

**Propagation:** decisions written into phase-07, phase-10, phase-11, phase-12 (Decision sections + step 1 + todos un-gated). plan.md phase table + confirmation summary updated.

### Whole-Plan Consistency Sweep
Re-read plan.md + all 12 phase files. Checks: (1) no residual `NEEDS USER CONFIRM`/`GATED`/`BLOCKER` in phases 07/10/11/12 — confirmed clean via grep; (2) phase table `Needs Confirm` column matches per-phase Decision sections; (3) no stale positive claims (`calculate_hybrid_score` live, `dead code`, `background thread`, `non-GET only`) — all negated or in Red-Team table only. **Result: 0 unresolved contradictions.** All 12 phases ready to implement.

### Implementation Session 2026-05-31 (TDD `/ck:cook --auto --tdd`)
**All 12 phases complete.** Baseline: 1519 passed, 73 skipped, 0 failed.
- Phases 01-07 implemented in a prior session (verified green on entry).
- Phase 08: prod backgrounding (`routes/background_rebuild.py` + atomic rebuild) already in place; fixed a test-fixture gap (`test_fix_all_returns_immediately` lacked a `kb_manager` stub → 503).
- Phase 09: dropped raw `file_path` reflection (KB delete msg); sanitized chitchat `early_response` at source in `ask_routing.py`; lifted reranker import to module scope (call-time attr access to keep monkeypatch working).
- Phase 10: `GROUNDEDNESS_THRESHOLD=0.5` single-sourced; `is_grounded`/`groundedness_score` added to `ValidationResult` as a **soft** signal (does NOT flip `is_valid`); retry orchestrator triggers on low groundedness; not-found exempt. 102 validation/golden tests green.
- Phase 11: `DEFAULT_CTX_LEN` single-sourced in `config_values`; `resolve_context_length` env-wins; docs aligned.
- Phase 12: `chunk_index` (0-based) added to sub-chunk meta; RRF dedup key → `(source, order, chunk_index)` with `.get(...,0)` backward default.
- **Code-review follow-up (MED accepted):** the same dedup-collision shape existed on the multi-hop path (`core/search.py:602`) — applied the identical 3-tuple key for consistency (one-line, backward-compatible). Other reviewer notes were INFO/LOW (env-wins is user-confirmed; retry not re-gating groundedness is intended soft-signal behavior).
