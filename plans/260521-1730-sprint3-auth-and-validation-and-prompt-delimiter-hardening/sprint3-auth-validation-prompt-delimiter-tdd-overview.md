---
name: sprint3-auth-validation-prompt-delimiter-tdd-overview
description: Sprint 3 overview — 7 Medium auth/validation fixes (session auth, Pydantic strict schemas, kb-doc realpath, prompt delimiters multi-family, upload zip-bomb, token timing)
metadata:
  type: project
  status: pending
  priority: Sprint 3 (Medium, defence-in-depth)
  blockedBy: [project:260521-1700-sprint2-data-integrity-and-async-sqlite-sweep]
  blocks: [project:260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening]
---

# Sprint 3 — Auth Gates, Pydantic Validation, Prompt-Delimiter Hardening

**Created:** 2026-05-21
**Methodology:** TDD (`--deep --tdd`)
**Source:** Code-review Medium findings D-M-1, D-M-2, D-M-4, D-M-5, A-M-2, A-M-5, upload-bomb
**Working dir:** `C:\Work\rag_vi_cpu_full`
**blockedBy:** `[260521-1700-sprint2-data-integrity-and-async-sqlite-sweep]` (soft — can run after Sprint 1 if Sprint 2 deferred)
**blocks:** `[260521-1800-sprint4-kb-routing-calibration-and-descriptor-precompute-hardening]`

## Goal

Close 7 Medium auth/validation findings. After Sprint 3, the service:
- Does not allow IDOR on session endpoints (admin-only gate; per-user binding deferred to Sprint 5)
- Does not accept untyped `Dict[str, Any]` on config/admin endpoints (Pydantic + two-phase `extra="ignore" → "forbid"` rollout)
- Strips Qwen2/ChatML/Alpaca/Mistral prompt-injection tokens (not just Llama), and also at conversation-history store boundary
- Refuses `DELETE /kbs/{kb}/documents` path-traversal via `realpath` containment with single-400 collapse
- Bounds `/performance/compare` and similar list inputs
- Refuses DOCX/PDF zip-bombs via per-extension structural validation with cleanup branch
- Has constant-length token comparison verified by structural (AST) test

## Verified context (carries forward)

- Sprint 1 already fixed: citation sanitization (Phase 5), HTML-strip error envelope (Phase 5), public-health model-path leak (Phase 5). Sprint 3 does NOT redo these.
- Sprint 1 already added `_validate_model_path` integration at config sink + startup source.
- Single-worker prod confirmed; rate-limit primitive wired (Sprint 1).

### Prerequisite verification (run BEFORE starting Sprint 3)

1. Check Sprint 1 status — confirm merge / phase completion. If pending, document which carry-forward claims here are unverified.
2. Check Sprint 2 status — same. If pending, the soft `blockedBy` allows running Sprint 3, but flag any cross-sprint dependency in completion notes.
3. Capture pre-Sprint-3 pytest count: `pytest --collect-only -q | wc -l` → save to `reports/sprint3-pretest-baseline-count.txt` (per Phase 07 Step 2).

## Deduplicated against Sprint 1

User-listed Sprint 3 items already done:
- Citation-chunk sanitization → Sprint 1 Phase 5
- HTML strip in error envelope → Sprint 1 Phase 5
- Drop model path from public health → Sprint 1 Phase 5

Sprint 3 retains the genuinely new scope:
- Auth gates on session endpoints (admin-only)
- Pydantic schemas on config/admin endpoints (two-phase rollout)
- Broader prompt-delimiter list (Qwen/ChatML/Alpaca/Mistral) + history-store sanitisation
- Path-traversal fix in `DELETE /kbs/{kb}/documents`
- Bounded list inputs on admin endpoints
- DOCX/PDF zip-bomb structural validators with cleanup
- Constant-length token timing fix verified structurally

## Phases

| # | File | Status | Closes | Blocks |
|---|------|--------|--------|--------|
| 01 | [phase-01-session-endpoints-auth-gate-and-ownership-binding.md](phase-01-session-endpoints-auth-gate-and-ownership-binding.md) | pending | D-M-1 | — |
| 02 | [phase-02-pydantic-strict-schemas-on-admin-config-endpoints.md](phase-02-pydantic-strict-schemas-on-admin-config-endpoints.md) | pending | D-M-4, D-M-5 | — |
| 03 | [phase-03-knowledge-base-document-delete-realpath-containment-fix.md](phase-03-knowledge-base-document-delete-realpath-containment-fix.md) | pending | D-M-2 | — |
| 04 | [phase-04-prompt-delimiter-multi-model-family-injection-defense.md](phase-04-prompt-delimiter-multi-model-family-injection-defense.md) | pending | A-M-2 | — |
| 05 | [phase-05-upload-safety-docx-pdf-zip-bomb-structural-validation.md](phase-05-upload-safety-docx-pdf-zip-bomb-structural-validation.md) | pending | upload-bomb | — |
| 06 | [phase-06-auth-token-constant-length-comparison-timing-fix.md](phase-06-auth-token-constant-length-comparison-timing-fix.md) | pending | A-M-5 | — |
| 07 | [phase-07-full-suite-regression-auth-attack-rerun-verification.md](phase-07-full-suite-regression-auth-attack-rerun-verification.md) | pending | regression | 01-06 |

### Recommended ordering

- **Serial:** 02 → 03 → 05. All three touch `routes/knowledge_base.py` / `routes/models.py` / `routes/system_config.py` boundaries; serial ordering avoids merge conflicts. Phase 03 may be merged into Phase 02's PR for `routes/*` admin-route input hardening.
- **Parallel:** 04 + 06. Different files (`core/prompt_safety.py`, `core/auth.py`); no overlap.
- **Anytime:** 01 (`routes/ask_session_endpoints.py` only).
- **Last:** 07 (full-suite gate; depends on 01-06).

### PR Sequence (Validation Session 1, Q5)

**Hard gate:** Sprint 3 PRs are NOT opened until **Sprint 1 + Sprint 2 are merged to `main`**. Reasons:
1. Phase 07 Step 2 captures `pytest --collect-only` baseline; if Sprint 1/2 land mid-Sprint-3 the baseline drifts and Phase 07 acceptance arithmetic is wrong.
2. Sprint 1 carry-forward claims (citation sanitization, error-envelope HTML strip, public-health model-path leak, `_validate_model_path` integration) are documented as "verified" — running Sprint 3 before they merge means those claims are unverified-in-prod.

**6-PR plan** (one commit per phase, but two phases share one PR for thematic admin-route hardening review):

| PR # | Phase(s) | Files | Why |
|---|---|---|---|
| 1 | 01 | `routes/ask_session_endpoints.py` | Standalone session auth gate |
| 2 | 02 + 03 | `routes/system_config.py`, `routes/models.py`, `core/model_performance_tracker.py`, `core/config_values.py`, `routes/knowledge_base.py` | Both = "admin-route input hardening" theme; reviewer reviews input validation once across both routes. **Each phase = own commit** for per-phase revert. |
| 3 | 04 | `core/prompt_safety.py`, `routes/ask.py`, `routes/ask_streaming_handler.py` | Prompt-injection defense + history-store sanitisation |
| 4 | 05 | `core/upload_safety.py` | Zip-bomb structural validation |
| 5 | 06 | `core/auth.py` | Constant-time token comparison |
| 6 | 07 | `tests/attacks/*`, `reports/*` | Full-suite gate + attack reruns + completion report |

PRs 1, 3, 4, 5 can be opened **in parallel** (no file overlap). PR 2 lands first within its window because Phase 02+03 share review surface. PR 6 lands last (depends on 1-5).

## Out of scope (Sprint 4+)

- KB-routing calibration / tiebreak / PII (Sprint 4)
- Per-user session ownership binding (deferred to **Sprint 5**, requires user-identity model)
- Full `routes/knowledge_base.py` Path-construction audit (Sprint 4 ticket)
- Perf-baseline harness (no harness exists today; Sprint 4+)

## Acceptance for Sprint 3

- 7 Medium findings have a passing regression test
- Existing tests still pass: **(pytest count measured at start of Sprint 3) + ≥30 new + 6 attack tests**, all green
- Hand-run attack reruns: IDOR session, config injection, path-traversal delete, prompt injection via Qwen tokens, DOCX bomb, structural auth-timing — all blocked
- Code-review subagent: 0 Critical accept on Sprint 3 diff
- Per-phase commit revert drill green (each phase reverts cleanly without cascading)

## Red Team Review

### Session — 2026-05-21
**Findings:** 15 capped (5 Critical, 10 High; ~10 Mediums folded as cleanup)
**Reviewers:** Failure Mode Analyst, Assumption Destroyer, Scope & Complexity Critic (Security Adversary report not produced)
**Reports:** `reports/from-code-reviewer-to-planner-red-team-*-plan-review-report.md`

| # | Finding | Severity | Disposition | Applied To |
|---|---------|----------|-------------|------------|
| 1 | Phase 01 cookie scheme contradicts own scope; phantom is_admin_request, missing state.session_secret, mismatched UUID4 regex | Critical | Accept | Phase 01 |
| 2 | Phase 04 escape_user_query rewrite breaks 8 callers (drops max_chars/None-guard/control-char strip) | Critical | Accept | Phase 04 |
| 3 | Phase 04 misses conversation-history bypass: raw question stored, re-injected next turn | Critical | Accept | Phase 04 |
| 4 | Phase 02 set_setting=False maps infra failures to "Invalid value" 400 | High | Accept | Phase 02 |
| 5 | Phase 02 Literal["tokens_per_second"] mismatches prod tokens_per_sec | High | Accept | Phase 02 |
| 6 | Phase 02 no rollback / two-phase deprecation for extra="forbid" | High | Accept | Phase 02 |
| 7 | Phase 02 core/api_schemas.py premature abstraction | High | Accept | Phase 02 |
| 8 | Phase 03 TOCTOU is_file/unlink + 404 info-leak | High | Accept | Phase 03 |
| 9 | Phase 03 Step 4 open-ended audit | High | Accept | Phase 03 |
| 10 | Phase 05 PDF nesting requirement contradicts step 3 punt | High | Accept | Phase 05 |
| 11 | Phase 05 validator placement + cleanup branch unspecified → disk-fill DoS | High | Accept | Phase 05 |
| 12 | Phase 07 ≥633 baseline assumes Sprint 1+2 merged (both pending) | High | Accept | Phase 07, Overview |
| 13 | Phases 02+03+05 all touch routes/knowledge_base.py / models.py | High | Accept | Overview ordering |
| 14 | Phase 06 timing test admittedly flaky → tagged out → dead | High | Accept (replaced with structural) | Phase 06, 07 |
| 15 | Phase 02 endpoint inventory missing /config/ui; deferred to impl | Medium → folded | Accept | Phase 02 |

### Whole-Plan Consistency Sweep

**Files reread (8):**
- `sprint3-auth-validation-prompt-delimiter-tdd-overview.md`
- `phase-01-session-endpoints-auth-gate-and-ownership-binding.md`
- `phase-02-pydantic-strict-schemas-on-admin-config-endpoints.md`
- `phase-03-knowledge-base-document-delete-realpath-containment-fix.md`
- `phase-04-prompt-delimiter-multi-model-family-injection-defense.md`
- `phase-05-upload-safety-docx-pdf-zip-bomb-structural-validation.md`
- `phase-06-auth-token-constant-length-comparison-timing-fix.md`
- `phase-07-full-suite-regression-auth-attack-rerun-verification.md`

**Decision deltas checked:** 15 (one per finding above)

**Stale-term grep targets and resolution (10 patterns):**
- `is_admin_request` — fully removed from Phase 01 (cookie-scheme cut)
- `state.session_secret` — fully removed from Phase 01
- `HVHQ_SESSION_SECRET` — fully removed from Phase 01
- `core/api_schemas` — replaced with per-route convention in Phase 02
- `tokens_per_second` (in Literal context) — kept ONLY inside the dual-acceptance Literal in Phase 02 Step 6 (intentional transitional window); no other phase claims canonicalisation as `tokens_per_second`
- `≥633` — removed; Phase 07 + Overview use measured baseline + ≥30 new + 6 attack
- `is_admin(presented` — replaced with `require_admin` (correct symbol per `core/auth.py:57`) in Phase 06
- `verify_session_cookie` — removed from Phase 01
- `MAX_TOKEN_LEN` — renamed to `MAX_ADMIN_TOKEN_LEN` in Phase 06 (no name collision with `MAX_TOKENS` in `core/config_values.py:103`)
- `max object-stream nesting depth` — removed from Phase 05 Requirements; acknowledged in Security Considerations as out-of-scope, page-count is secondary, raw-byte cap is primary defence
- `Step 4 — Audit other path` — cut from Phase 03; logged as Sprint 4 ticket

**Reconciled stale references:** 0 surviving stale terms after sweep.

**Unresolved contradictions:** 0.

## Validation Log

### Session 1 — 2026-05-21
**Trigger:** `/ck:plan validate` (post red-team gate before recommending `/ck:cook`)
**Questions asked:** 5
**Verification tier:** Skipped (Step 2.5 guard — `## Red Team Review` already present with full evidence; no `[UNVERIFIED]` tags remained)

#### Questions & Answers

1. **[Assumption]** Frontend admin token cho `POST /ask/clear-history` (Phase 01) — Phase 01 admin-gates 3 endpoints; `static/` không có `Authorization`/`Bearer` header → liệu UI có gọi endpoint này không?
   - Options: A. Ship admin-only như plan (Recommended) | B. Ẩn nút frontend rồi gate | C. Giữ public-by-session-id | D. Other
   - **Answer:** A
   - **Verified at:** `static/index.html:2166-2174` — `clearChatHistory()` chỉ làm `chatHistory = []` + `saveChatHistory()` (localStorage). KHÔNG fetch backend. Endpoint là dead-code đối với UI shipped today.
   - **Rationale:** Admin-only đóng IDOR mà không có UI regression risk. Sprint 5 sẽ xử lý per-user binding khi có user-identity model.

2. **[Architecture]** `STRICT_CONFIG_SCHEMA=warn → forbid` flip timeline (Phase 02) — Plan ship default `warn`, không nói rõ khi nào flip.
   - Options: A. Default `warn`; flip thủ công sau 7 ngày zero counter (Recommended) | B. Ship thẳng `forbid` | C. Giữ `warn` vĩnh viễn | D. Other
   - **Answer:** A
   - **Rationale:** B quá rủi ro vì single-worker prod không có canary. C vứt defense-in-depth. A pragmatic + có 30-day audit gate fallback. Plan thêm Step 11 flip checklist cụ thể.

3. **[Tradeoff]** `metric_type` rename canonical hướng nào (Phase 02 Step 0).
   - Options: A. Canonical `tokens_per_sec` (write-path = SoT), dual-Literal như plan (Recommended) | B. Đảo: canonical `tokens_per_second`, đổi write-path | C. Không canonicalize, dual sống dài hạn | D. Other
   - **Answer:** A
   - **Rationale:** B yêu cầu UPDATE existing SQLite rows → data-integrity risk. C vi phạm KISS, technical debt vĩnh viễn. A đúng như plan đã quyết.

4. **[Risk]** `MAX_PDF_PAGES` cap cho VN legal corpus (Phase 05).
   - Options: A. Giữ 1000 trang | B. Nâng 5000 | C. Bỏ check | D. Other → custom: 2000
   - **Answer:** D → 2000
   - **Rationale:** Bộ luật Dân sự ~689pp, hợp nhất thông tư có thể chạm ~1500-1800pp; 1000 chặn legitimate corpus. 5000 quá rộng. 2000 cover 99% VN legal docs, raw 50 MiB cap vẫn là primary defense vs complexity bombs.

5. **[Scope]** PR granularity & sprint ordering (Overview + Phase 07).
   - Options: A. 7 PR (1/phase), serial, sau Sprint 1+2 | B. 1 PR cả Sprint 3, sau Sprint 1+2 | C. 1 PR, song song với Sprint 1+2 | D. 6 PR (P02+P03 gộp), sau Sprint 1+2 | E. Other
   - **Answer:** D
   - **Rationale:** P02+P03 cùng theme "admin-route input hardening", reviewer review 1 lần. Vẫn 1 commit/phase để revert per-phase. 7 PR riêng = 7 review cycle chậm; 1 PR khổng lồ = miss surface lớn. Sprint 1+2 phải merge trước để baseline pytest count Phase 07 ổn định + carry-forward claims (citation sanitization, error-envelope strip, public-health leak) verified-in-prod.

#### Confirmed Decisions

- **Q1:** Admin-only gate Phase 01 ship-as-is; verified zero UI regression
- **Q2:** Default `STRICT_CONFIG_SCHEMA=warn`; flip → `forbid` thủ công sau 7 ngày zero `config_unknown_keys_total`; 30-day audit gate
- **Q3:** Canonical `tokens_per_sec` (write-path SoT); dual-Literal acceptance retained for transitional window
- **Q4:** `MAX_PDF_PAGES = 2000` (was 1000)
- **Q5:** 6-PR plan (PR 2 = Phase 02 + Phase 03 cùng review surface, 2 commits riêng); Sprint 1+2 phải merge trước

#### Action Items

- [x] Phase 01: cập nhật Risk Assessment + Key Insights với evidence `static/index.html:2166-2174`
- [x] Phase 02: thêm Step 11 "Warn → Forbid flip checklist" + todo item documenting `INSTALLATION.md` post-ship action
- [x] Phase 05: bump constant `MAX_PDF_PAGES` 1000 → 2000 (Requirements + Step 3 + Success Criteria + fixture text); thêm risk row VN legal
- [x] Overview: thêm "PR Sequence" subsection với hard gate Sprint 1+2 merge trước; mô tả 6-PR plan
- [x] Phase 07: rewrite Rollback Strategy theo 6-PR plan; nhấn baseline re-capture ngay trước PR 1

#### Impact on Phases

- **Phase 01:** Risk Assessment row "Frontend breaks" hạ likelihood High → None (verified evidence). Key Insights bổ sung verification note.
- **Phase 02:** Implementation Steps thêm Step 11 (flip checklist). Todo List + 1 mục.
- **Phase 05:** Requirements thay đổi PDF cap. Step 3 thay constant. Success Criteria + fixture mô tả thay 1001 → 2001. Risk Assessment bảng thêm row VN legal.
- **Phase 07:** Rollback Strategy rewrite hoàn toàn theo 6-PR plan + Sprint 1+2 hard gate.
- **Overview:** "Recommended ordering" giữ nguyên + thêm "PR Sequence" subsection mới phía dưới.

### Whole-Plan Consistency Sweep — Validation Session 1

**Files reread (8):** overview + phase-01..07.

**Stale-term grep targets sau propagation:**
- `1000` page (cũ) — không còn match nào trong phase-05 nội dung quy định (chỉ còn nội dung text trong Risk row đã tự xoá hoặc trong reports/ — reports immutable).
- `1001-page` — đổi thành `2001-page` ở 2 vị trí phase-05.
- `Frontend currently has no admin token` — đổi thành verified note Phase 01.
- "Phase 03 may be merged into Phase 02's PR" — vẫn còn ở overview "Recommended ordering" + phase-03 "Next Steps"; nhất quán với "PR Sequence" mới (PR 2 chứa cả 02 + 03).
- `≥633` baseline — không còn match (đã bỏ trong sweep cũ).
- `STRICT_CONFIG_SCHEMA` — chỉ xuất hiện ở phase-02 + phase-07 Step 5; thống nhất default `warn`.
- `MAX_PDF_PAGES` — chỉ phase-05; consistent `2000`.

**Reconciled stale references:** 0.
**Unresolved contradictions:** 0.

**Verdict:** Plan eligible cho `/ck:cook` recommendation.
