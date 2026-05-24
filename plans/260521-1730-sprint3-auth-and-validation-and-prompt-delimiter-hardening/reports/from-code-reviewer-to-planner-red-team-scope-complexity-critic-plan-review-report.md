# Sprint 3 Plan — Red-Team Review (Scope & Complexity Critic + Contract Verifier)

**Reviewer:** code-reviewer (hostile, YAGNI lens)
**Date:** 2026-05-21
**Scope:** `plans/260521-1730-sprint3-auth-and-validation-and-prompt-delimiter-hardening/` (overview + phase-01..07)
**Codebase root:** `C:\Work\rag_vi_cpu_full`

---

## Finding 1: Phase 01 ships TWO solutions when overview said "ship (2)" only — cookie scheme is YAGNI for product with no user identity model

- **Severity:** Critical
- **Location:** Phase 01, "Overview" + "Architecture" + "Implementation Steps 4-8"
- **Flaw:** Phase 01 own text says: `"This phase ships **(2)** as the immediate fix. Phase notes document **(1)** as Sprint 5 item if user identity is added later (currently no user identity model in this product)."` (lines 22-23). It then proceeds to ALSO build solution (1): HMAC server secret, env var loading, dev fallback, `set_cookie` on `/ask` AND `/ask/stream`, cookie verification helper, body UUID4 validator, secret-rotation risk row. That is the entire (1) implementation, not "documentation". The plan ships BOTH, contradicting its own scoping decision and amplifying surface area for a finding that is "anyone with session UUID reads/wipes that user's history" — gating GET/DELETE behind `require_admin` (which already exists, used 13 places) is the complete fix for D-M-1 in a product with no per-user identity. The cookie path adds: `HVHQ_SESSION_SECRET` env contract, dev-fallback random secret (different per restart → all cookies invalidated → users surprised), HMAC compute on every `/ask`, `Set-Cookie` wiring on streaming response (SSE + cookies has subtle quirks), cookie tampering test, body model UUID4 validator. Five files modified for the cookie path that the overview said was Sprint 5.
- **Failure scenario:** Frontend currently has no admin token client-side (Phase 01 own Risk row "High likelihood / High impact"). Cookie path keeps `clear-history` working, but the team now owns: secret rotation invalidates all in-flight cookies, dev-mode random secret means restart logs out everyone, SameSite=Strict breaks any future cross-origin admin UI. All for an IDOR on session-history-wipe in a product with no users.
- **Evidence:** `phase-01-session-endpoints-auth-gate-and-ownership-binding.md:22-23` declares scope; lines 39-67, 75-77, 105-124, 126-141 implement the rejected scope. Codebase confirms NO `is_admin_request()` helper exists — Phase 01 step 4 invents it (`grep is_admin_request` returns 0 hits in codebase, only the plan).
- **Suggested fix:** Cut the cookie scheme entirely from Phase 01. Gate all three endpoints with `Depends(require_admin)`. If the frontend cannot present an admin token, that is the symptom that the product does not have a user model — surface it as a Sprint 5 item (user identity), not a 60% workaround. 6 tests collapse to 3.

---

## Finding 2: Phase 02 invents `core/api_schemas.py` as "single source of truth" — premature abstraction, FastAPI convention is local schema

- **Severity:** High
- **Location:** Phase 02, "Related Code Files → Create"
- **Flaw:** `core/api_schemas.py (NEW: shared Pydantic models for admin endpoints — single source of truth)`. Across the codebase the existing convention is to define request models in the route file (`routes/ask.py` defines `AskReq`, `routes/ask_session_endpoints.py:39` defines `ClearHistoryRequest`, `routes/ask_session_endpoints.py:88` defines `ClassifyRequest`). Centralising 5-7 admin schemas into one new module creates a circular-import risk (router file imports `core.api_schemas`, schema imports config/types from `core.app_config`), forces editors to hop files, and pre-commits the team to a sharing pattern that has zero current need (none of the 5 admin endpoints share a body shape). DRY violations require ≥3 instances; this has 1.
- **Failure scenario:** Adding a new admin endpoint becomes a 2-file PR. Test maintainers grep `routes/system_config.py` for the schema and don't find it. Renaming a field becomes a cross-module audit.
- **Evidence:** `phase-02-pydantic-strict-schemas-on-admin-config-endpoints.md:75`. Existing convention: `routes/ask_session_endpoints.py:39, 88` (local Pydantic models).
- **Suggested fix:** Drop `core/api_schemas.py`. Define each `ConfigUpdateReq`, `CompareReq`, etc. in the route file that uses it. If two routes ever share a model, hoist then.

---

## Finding 3: Phase 02 step 1 ("enumerate all admin endpoints") deferred to implementation — should be done in planning so test-count claim is verifiable

- **Severity:** Medium
- **Location:** Phase 02, "Implementation Steps → Step 7"
- **Flaw:** Phase 02 step 7: "Enumerate every admin POST/PUT" — but this enumeration is the entire scoping decision for Phase 02. Today the count is grep-able: 19 admin POST/DELETE/PUT decorators across `routes/` (raw count from `grep '@router.(post|put|patch|delete)'`). Of those, the Phase 02 fix list mentions ~6 routes. The plan does not list which 6, does not explain why the other ~13 are exempt, and does not bound test count. Grep confirms `Dict[str, Any]` body annotations exist at 4 sites: `routes/system_config.py:33,72,149` and `routes/models.py:215`. The plan only modifies `routes/system_config.py`, `routes/models.py`, `routes/logging_metrics_routes.py`, `routes/debug.py` — but `logging_metrics_routes.py` and `debug.py` need verification that they have `Dict[str, Any]` bodies (grep shows they do not appear in the `Dict[str, Any]` results).
- **Failure scenario:** Step 7 parametrized test fails on a route the planner did not anticipate; plan timeline slips. Or worse, test passes on a subset and team marks Phase 02 done while 5 admin endpoints still accept `Dict[str, Any]`.
- **Evidence:** `phase-02-pydantic-strict-schemas-on-admin-config-endpoints.md:114-118` (Step 7); grep `Dict[str, Any]` matches only 4 sites in `routes/`, not 6+ as plan implies.
- **Suggested fix:** Replace Step 1 with the actual inventory in the plan body now. List 4-6 endpoints by `path` and `file:line`. Cut endpoints without `Dict[str, Any]` from scope.

---

## Finding 4: Phase 03 Step 4 "audit other path constructions in same file" — open-ended scope creep

- **Severity:** High
- **Location:** Phase 03, "Implementation Steps → Step 4" + "Related Code Files → audit pattern"
- **Flaw:** `Step 4 — Audit other path constructions in same file` and `Related: Same file: every other path-construction site (audit pattern)`. Sprint 3 closes D-M-2 only. An "audit every path construction" expansion is unbounded — `routes/knowledge_base.py` is the largest router (>500 LOC) with multiple `Path(...)` and `os.path.join` sites. Each replacement requires its own regression test. This is the kind of step that turns a 1-day phase into 3 days.
- **Failure scenario:** Team rabbit-holes on cleaning up `kb_data_dir / kb_name` constructions that have a different threat model than the DELETE handler; new bugs introduced because `safe_join` rejects paths that legitimate code wanted (e.g. metadata file in a subdir).
- **Evidence:** `phase-03-knowledge-base-document-delete-realpath-containment-fix.md:60-61, 86-89`.
- **Suggested fix:** Cut Step 4 from this phase. Sprint 3 closes the DELETE handler only. File a Sprint 4+ ticket "audit `routes/knowledge_base.py` path constructions for safe_join coverage" with explicit grep list.

---

## Finding 5: Phase 04 lists model-family detection as "Optional" Requirement — requirements cannot be optional

- **Severity:** Medium
- **Location:** Phase 04, "Requirements → Functional"
- **Flaw:** Functional requirement bullet 2: `"Optional: model-family detection from model name → applies stricter family-specific list"`. A Requirement marked Optional means the planner has not decided. Either the union strict list (Llama2/3 + Qwen + Alpaca + Mistral + Phi + Gemma + ChatML, ~25 tokens) is sufficient and we ship it, OR family detection is needed and we ship it. Both is over-spec for a Medium-severity defence-in-depth fix. Union is simpler (one set, one replace pass) and the test count goes down.
- **Failure scenario:** During implementation an engineer reads "Optional", picks family detection because it sounds smarter, ships a model-name parser, and now we have a coupling between LLM model loader and prompt sanitiser that breaks when a new model appears.
- **Evidence:** `phase-04-prompt-delimiter-multi-model-family-injection-defense.md:28`.
- **Suggested fix:** Drop the optional bullet. Commit to the union strict list per architecture diagram (lines 40-55).

---

## Finding 6: Phase 04 changes `escape_user_query` signature — silently breaks 8 caller sites

- **Severity:** Critical (Contract violation)
- **Location:** Phase 04, "Architecture" code block (lines 60-67)
- **Flaw:** Plan rewrites the function as `def escape_user_query(text: str) -> str:` and the body only does delimiter strip + role-prefix regex. The current signature is `def escape_user_query(query: str | None, max_chars: int = MAX_QUERY_CHARS) -> str` (`core/prompt_safety.py:39`) and the body does (a) None-guard, (b) control-char strip via `_CONTROL_CHARS`, (c) multi-newline collapse, (d) `\r`/`\n` → space, (e) delimiter strip, (f) truncate at `max_chars=2000`. The plan's rewrite drops a, b, c, d, f — keeping only e and adding a role-prefix regex. This is a silent regression, not a "broader strip". 8 caller sites listed below depend on the dropped behaviours; 2000-char truncation in particular protects context-window stuffing (existing test `test_prompt_injection_user_query.py` exercises it).
- **Failure scenario:** Attacker sends 50KB query with no delimiter tokens. Phase 04 version returns the full 50KB; LLM context blown. Or attacker sends `\x00\x01...` control bytes; Phase 04 lets them through; ANSI smuggling lands.
- **Evidence:** Current `core/prompt_safety.py:39-54`. Plan body `phase-04-prompt-delimiter-multi-model-family-injection-defense.md:60-67`. Callers verified by grep: `core/rrf_fusion.py:50, 88`, `core/query.py:123`, `core/crag_evaluation.py:57, 95, 136, 186, 258` = **8 call sites**, none pass `max_chars` explicitly so all rely on the default-truncation behaviour the plan removes.
- **Suggested fix:** Plan must say "ADD delimiter set to existing function, do NOT alter signature, do NOT remove control-char/newline/truncation logic". Update the architecture code block to show the additive diff.

---

## Finding 7: Phase 04 — 6 separate test files for delimiter families, should be one parametrized test

- **Severity:** Medium
- **Location:** Phase 04, "Tests (NEW)" (lines 75-81)
- **Flaw:** 6 test files: `..._strips_qwen_chatml_tokens.py`, `..._strips_alpaca_..._tokens.py`, `..._strips_mistral_tokens.py`, `..._strips_role_prefix_lines.py`, `..._does_not_corrupt_legitimate_vietnamese.py`, `..._logs_when_delimiter_stripped.py`. Five of these are the same test parametrised by family. File-per-test inflates the test count to hit the Sprint goal "≥35 new tests" without adding meaningful coverage and balloons import overhead.
- **Failure scenario:** Adding a new delimiter family becomes a copy-paste-rename ritual instead of one row in a `@pytest.mark.parametrize` table. CI test count grows linearly with families.
- **Evidence:** `phase-04-prompt-delimiter-multi-model-family-injection-defense.md:75-81`.
- **Suggested fix:** One file `tests/test_prompt_safety_strips_chat_template_tokens.py` with parametrize: `(family, payload, must_not_contain)`. One file for negative-VN (different concern). One file for logging assertion. Total = 3 files, ~12 cases.

---

## Finding 8: Phase 05 PDF requirement contradicts itself — "max object-stream nesting depth = 10" while Step 3 punts that check

- **Severity:** High
- **Location:** Phase 05, "Requirements → Functional" vs "Implementation Steps → Step 3"
- **Flaw:** Requirements say `"PDF uploads: max page count = 1000, max object-stream nesting depth = 10"` (line 28). Step 3 says `"(Object-stream nesting depth requires deeper inspection; defer if pypdf doesn't expose easily — document)"` (line 93). Either the requirement is binding (then Step 3 must implement, not punt) or the requirement is aspirational (then Step 3 punt is fine, but the Requirements line is a lie that future-you will read and waste time on). The plan ships an inconsistent contract.
- **Failure scenario:** Reviewer reads Requirements, asks "did you cap nesting?", implementer says "no, pypdf doesn't expose it", reviewer rejects; loop until Requirement is rewritten anyway.
- **Evidence:** `phase-05-upload-safety-docx-pdf-zip-bomb-structural-validation.md:28, 92-93`.
- **Suggested fix:** Cut "max object-stream nesting depth = 10" from Requirements. Page count + per-entry decompression caps are sufficient for "Medium / admin-gated worker OOM" closure.

---

## Finding 9: Phase 05 fixture strategy — "checked in" vs "generated in test, not committed" used in same plan

- **Severity:** Medium
- **Location:** Phase 05, "Test fixtures (NEW)" (lines 75-78) + Step 1 (line 83)
- **Flaw:** Lines 75-78: `tests/fixtures/upload/normal-small.docx` checked in, `zip-bomb-high-ratio.docx (generated in test, not committed)`, `zip-bomb-oversized-entry.docx (generated)`, `tests/fixtures/upload/normal.pdf` checked in. Step 1: `"generate bomb fixtures programmatically (compress 1MB of zeros to ~1KB)"`. Mixed: bombs generated, normals checked in. But normal-small DOCX and normal.pdf are also trivially generatable with `python-docx` and `pypdf` (~5 lines). Why commit any binary fixture? Either commit all or generate all. Mixed strategy means the test depends on both fixture-loading code AND fixture-generation code, doubling the failure surface.
- **Failure scenario:** Someone moves the test, breaks the relative path to `tests/fixtures/upload/`, test mysteriously fails on CI but passes locally because the binary fixture is in `git lfs` or got pruned.
- **Evidence:** `phase-05-upload-safety-docx-pdf-zip-bomb-structural-validation.md:75-78, 83-84`.
- **Suggested fix:** Generate ALL fixtures inline in the test (use `zipfile`, `python-docx`, `pypdf`). Zero binary fixtures committed.

---

## Finding 10: Phase 06 timing test admitted flaky → tagged out of CI → dead test

- **Severity:** High
- **Location:** Phase 06, "Implementation Steps → Step 1" + "Risk Assessment"
- **Flaw:** Step 1 plan: `"timing tests are inherently flaky in CI; mark @pytest.mark.timing and run separately"` (line 86). Risk row: `"Timing test flaky on shared CI / Mitigation: Tag and run on bare-metal runner; not blocking gate"` (line 124). The codebase has no bare-metal runner; the Sprint 3 acceptance gate (`phase-07` step 8) re-runs the same timing test with the same `mark.timing` tag and the same "skip on shared CI" caveat. Net result: the test is written, never executed in CI, never blocks anything. It is documentation pretending to be a test.
- **Failure scenario:** Future regression to non-constant-time auth lands; `@pytest.mark.timing` test would have caught it on bare metal that nobody runs; nobody catches it; Phase 06 was the only defence, now defeated.
- **Evidence:** `phase-06-auth-token-constant-length-comparison-timing-fix.md:86-87, 124`. `phase-07-full-suite-regression-auth-attack-rerun-verification.md:90-95`.
- **Suggested fix:** Pick one — (a) drop the timing test; rely on code-review of `compare_digest` symmetry + a plain functional test for "oversized input rejected"; OR (b) commit to running on bare-metal in CI with a concrete runner spec. Half-measure is waste.

---

## Finding 11: Phase 07 perf-baseline step has no comparison harness or baseline file

- **Severity:** Medium
- **Location:** Phase 07, "Implementation Steps → Step 9"
- **Flaw:** Step 9: `"Compare vs Sprint 2 baseline; assert delta within 5%"`. No mention of where the Sprint 2 baseline lives, what tool measures p95 `/ask` latency, what input set is used, or the CI step that runs both. Grep confirms: zero perf/baseline modules in repo.
- **Failure scenario:** Step 9 becomes a paragraph in the completion report ("perf delta within 5% per ad-hoc local measurement"), unverifiable, claims drift over sprints until someone profiles in prod and finds 30% regression.
- **Evidence:** `phase-07-full-suite-regression-auth-attack-rerun-verification.md:97-98`. Grep `perf.*baseline` in repo: 0 matches.
- **Suggested fix:** Either (a) reference the concrete baseline file + harness (path:line) and a runner command, or (b) cut Step 9. Defence-in-depth Medium sprint does not need a perf assertion if no harness exists.

---

## Finding 12: Overview claims "Phases 01-06 mostly independent" but Phase 02 + 03 + 05 all touch knowledge_base.py / models.py boundary

- **Severity:** Medium
- **Location:** Overview, "Phases" table footer (line 66)
- **Flaw:** `"Phases 01-06 mostly independent (different files); 02 + 03 may touch overlapping route files — coordinate."` Reality: Phase 02 touches `routes/models.py:270` (`/performance/compare`). Phase 03 touches `routes/knowledge_base.py:431-459` (DELETE doc). Phase 05 touches `routes/knowledge_base.py:462-479` (`/kbs/{kb}/upload` calls `save_upload_safely`). All three modify `routes/knowledge_base.py` or `routes/models.py`. "Coordinate" is hand-wave; no ownership rules.
- **Failure scenario:** Two phases land conflicting Pydantic schemas on the same file; merge-conflict; one phase's tests stay red until the other is rebased.
- **Evidence:** Overview line 66; grep confirms Phase 03 + 05 both edit `routes/knowledge_base.py`.
- **Suggested fix:** Either serialise 02 → 03 → 05, or merge 03 into 02 (single PR for all `routes/*` Pydantic + path-safety hardening) and run 05 on `core/upload_safety.py` only.

---

## Finding 13: Phase 03 + Phase 02 should merge — both harden admin route surface, single PR

- **Severity:** Medium
- **Location:** Phase 02 + Phase 03 split
- **Flaw:** Phase 03 fixes ONE handler (`routes/knowledge_base.py:431-459`) for ONE finding (D-M-2). Phase 02 hardens admin POST/PUT inputs across `routes/*`. The DELETE handler in Phase 03 needs the same boundary-validation lens (Pydantic on `kb_name`, regex on `file_path`) that Phase 02 applies. Splitting them means two PRs, two reviewer rounds, two regression suites for the same file (`routes/knowledge_base.py`).
- **Failure scenario:** Phase 02 lands first, picks `kb_name: str = Path(..., regex="...")` constraint; Phase 03 lands later, adds a different regex; inconsistency.
- **Evidence:** Phase 02 modifies routes/system_config.py, routes/models.py; Phase 03 modifies routes/knowledge_base.py — both are "harden admin route input validation". Total split is artificial.
- **Suggested fix:** Merge Phase 03 into Phase 02 as one phase: "admin route input validation hardening (Pydantic + path-safety)". Test count shrinks; review time halves.

---

## Contract Verifier Results

Symbols enumerated and caller counts (grep-verified, not assumed):

| Symbol | Status | Callers |
|---|---|---|
| `is_admin` | **DOES NOT EXIST in codebase** | 0 callers; Phase 06 architecture (line 42, 54) refers to a function that is not present. Real function is `require_admin` (FastAPI dependency, takes `Authorization` header, not `presented: str`). |
| `verify_admin_token` | **DOES NOT EXIST** | 0 callers; phantom symbol named in review prompt but absent in code and plan. |
| `is_admin_request` | **DOES NOT EXIST** | 0 callers; Phase 01 step 4 (line 115) invents this helper. |
| `require_admin` | EXISTS | 13 import sites: `core/app_factory.py:169`, `routes/{api_v1,analytics_routing,analytics,embedding_migration_routes,system_config,debug,system,ask_session_endpoints,prompts,models,logging_metrics_routes,knowledge_base}.py`, `tests/{test_auth_token_edge_cases,test_auth_route_enumeration,test_auth_dependency}.py`. **Phase 06 changes the body of `require_admin` (lines 88-94), affecting all 13 import sites' behaviour. The plan does not list these callers; "no regression on existing auth tests" claim must be backed by running `tests/test_auth_token_edge_cases.py` (which inspects source for the decoy `compare_digest` call — see Phase 06 will need to update this test).** |
| `set_setting` | EXISTS | 5 caller sites: `index_and_run.py:124, 126`, `routes/models.py:186, 192`, `routes/system_config.py:43`, `scripts/update_config.py:25`. **Phase 02 line 62 says `if not app_config.set_setting(k, v): raise HTTPException(400)` — but `set_setting` returns `True` for any non-path key (only the 3 model-path keys are validated by Sprint 1). Plan misrepresents the sink contract; this comment is wrong and will be copy-pasted into code.** |
| `escape_user_query` | EXISTS | 8 call sites: `core/rrf_fusion.py:50, 88`, `core/query.py:123`, `core/crag_evaluation.py:57, 95, 136, 186, 258`. **Phase 04 architecture rewrites the signature (drops `max_chars` default, drops `None` handling, drops control-char strip + truncation). All 8 callers rely on default `max_chars=2000` truncation — silent regression.** See Finding 6. |
| `save_upload_safely` | EXISTS | 2 call sites: `core/app_factory.py:174` (root `/upload`), `routes/knowledge_base.py:479` (`/kbs/{kb}/upload`). Phase 05 adds rejections inside the helper; both callers already raise `HTTPException` from inner exceptions, so no caller change required. **Plan-claim consistent.** |
| `safe_join` | EXISTS | `core/path_safety.py:88`; used by `core/upload_safety.py:76`. Phase 03 reuse is correct. |

**Mismatches with plan claims: 4**
1. Phase 01 invents `is_admin_request` helper that does not exist (plan inconsistent with codebase).
2. Phase 06 architecture renames `require_admin` to `is_admin` (signature drift; plan reads as if a different function).
3. Phase 02 sink-validator narrative claims `set_setting` rejects unknown keys ("sink validator from Sprint 1") — Sprint 1 only validates 3 path keys; for any other key `set_setting` returns success.
4. Phase 04 rewrites `escape_user_query` signature in a way that drops control-char/newline/truncate behaviour, breaking 8 callers.

**Status:** DONE_WITH_CONCERNS
**Summary:** Sprint 3 plan ships measurable defence-in-depth value but adds two clear over-engineering gestures (Phase 01 cookie scheme contradicting its own scoping; Phase 02 `core/api_schemas.py` premature centralisation), one open-ended audit (Phase 03 Step 4), one self-contradicting requirement (Phase 05 PDF nesting), and two contract-breaking rewrites grep would have caught (Phase 04 `escape_user_query` signature, Phase 06 invented `is_admin` helper). Recommend cutting cookie scheme, dropping `core/api_schemas.py`, fixing the `escape_user_query` rewrite to be additive, listing actual admin-endpoint inventory upfront, and either committing to or dropping the timing test + perf baseline. Merge Phase 03 into Phase 02 to remove `routes/knowledge_base.py` cross-phase contention.
