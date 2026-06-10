---
title: "Remediate 36 full-project code-review findings (TDD)"
description: "TDD-driven, 7-phase remediation of 36 review findings across security, concurrency, API contract, and RAG accuracy."
status: pending
priority: P1
effort: ~26h
branch: master
tags: [security, concurrency, rag-accuracy, api-contract, tdd, remediation]
created: 2026-06-09
---

# Remediate 36 Code-Review Findings (Strict TDD)

Fix 36 review findings in the Vietnamese RAG chatbot (FastAPI, offline CPU, Win+Linux).
Every fix: write a FAILING test first (red) → minimal fix (green) → verify blast radius.

## Hard Rules
- Tests live in `tests/`, snake_case `test_<scenario>.py`, self-contained (no external services).
- Test names & code comments MUST NOT reference plan phases, finding codes, or audit labels — name by scenario.
- After each phase: `pytest tests/ -v` — zero regressions before moving on.
- Update existing files directly; do not create `*_enhanced` / `*_v2` files.

## Verification Status
All cited file:line claims re-verified against live code on 2026-06-09. Notable confirmations:
- `clean_response_text` lives at `core/text_pkg/clean_response.py` (NOT `core/response_pkg/`); calls
  `_normalize_placeholder_citations(..., actions=None)` at line 145 with default `num_passages=0` → no clamp.
- RRF key already includes `chunk_index` (`core/rrf_fusion.py:128-133`); the regression is downstream dedup.

## Phases

| # | Phase | Findings | Status | Depends |
|---|-------|----------|--------|---------|
| 01 | Critical code defects | RATE_LIMITED 500, sub-chunk dedup collapse | pending | — |
| 02 | Critical build/release | requirements.txt + bleach dep | pending | — |
| 03 | Deferred-feature labeling | not-instrumented CRAG validate + routing analytics markers | pending | — |
| 04 | Security / trust-boundary | XSS entity bypass, VN role-prefix corruption, config 3-state | pending | 02 |
| 05 | Concurrency / durable storage | analytics drain, session race, worker guard, SSE per-session | pending | — |
| 06 | API contract / validation | missing status_code, APIError flatten, stream-replace flag, retry FP | pending | 01 |
| 07 | RAG accuracy + minors | citation clamp, token budget, floor, contextual flags, redaction, batch minors | pending | — |

## Dependency Notes
- 01 + 02 land first (02 unblocks 04's bleach allowlist path; 01's ErrorCode + status pattern feeds 06).
- 03, 05, 07 are independent and can parallelize after 01/02 once tests/ merge order is coordinated.
- All phases share `tests/` and `core/responses.py` — serialize edits to shared files; new test files never collide.

## Recommended Execution Order
01 → 02 → (04 ∥ 06) → (05 ∥ 07) → 03 (labeling, lowest risk, last).
