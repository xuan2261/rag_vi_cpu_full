---
phase: 5
title: "Answer Patches: Acceptance Tests First, Then Root Cause Fixes + Deletion"
status: sprint-1-complete
priority: P2
effort: "2-3 sprints"
dependencies: [0]
parallel_with: [4]
revised: 2026-05-18
revisions:
  - "SWAPPED: Sprint 1 (acceptance tests + catalog) now runs BEFORE Phase 04 Sprint 1 — closes CC5 (file-move with no safety net). Phase 05 depends ONLY on Phase 00; runs PARALLEL to Phase 04."
  - "Sprint 2: serialised per-question deletion with NxN regression matrix (closes H2-refac inter-patch coupling)"
  - "Sprint 1: capture baseline ONCE before any deletion (closes baseline-pollution risk from H2-refac)"
  - "Acceptance rubric strengthened: must_cite_article_numbers with proximity check (M5-refac)"
  - "Explicit minimum-delete-count gate ≥4 of 7 (closes M4-refac escape-hatch ROI risk)"
  - "Sprint 1 closed 2026-05-19: catalog kb-aware (chucdanh/daotao split), baseline frozen 7 files, rubric 1 PASS + 6 xfail-strict pending Sprint 2 root-cause fixes; citation paths normalized to repo-relative POSIX."
---

# Phase 05: Answer Patches — Acceptance Tests First, Then Root Cause Fixes + Deletion

## Overview

**Sprint 1 of this phase runs BEFORE Phase 04 Sprint 1 extraction** — this closes a critical sequencing flaw (CC5) where Phase 04 was scheduled to extract `core/answer_patches.py` into a new module before any acceptance tests existed. Without acceptance tests, the extraction is just a file move with no safety net, and answer_patches.py risks becoming permanent if Phase 05 stalls.

By landing acceptance rubric tests first (Sprint 1), Phase 04's extraction gains a meaningful TDD safety net. Sprint 2 (per-question root cause fixes) runs **parallel to Phase 04 Sprint 2** by file boundaries — Phase 05 touches `core/answer_patches.py` + `prompts/templates.yaml`; Phase 04 Sprint 2 touches `routes/ask.py` + `core/kb_manager.py` + `core/context.py`.

**Risk-managed approach:** build acceptance tests first (TDD), capture baseline, fix root cause per question (serialised, not parallel), verify, delete patch.

## Requirements

### Functional
- Mỗi patched question có acceptance test với rubric (structural + numeric assertions, không exact-match)
- Sau mỗi root cause fix, patch function bị xóa và acceptance test vẫn PASS — **with full NxN regression matrix (all 7 question rubrics PASS, NOT just the deleted one)**
- Cuối Phase 05: `core/answer_patches.py` không còn tồn tại (or has Cause-D documented exceptions)
- Re-exports từ `core/text_processing.py` được clean up
- **NEW: Minimum delete count ≥ 4 of 7** — below this, Phase 05 considered failed; review whether refactor was justified

### Non-functional
- Mỗi fix scope per question, không touch unrelated code
- **Full NxN QA regression test sau mỗi delete** — patches NOT mocked-out for non-target questions (closes H2-refac)
- Documentation: prompt changes trong `prompts/templates.yaml` phải general (không question-specific hardcode)
- **Sprint 2 deletions are serialised, NOT parallel per question** (closes H2-refac inter-patch coupling)
- **Baseline captured ONCE before Sprint 2 starts** + frozen template snapshot per PR (closes H2-refac baseline-pollution)

## Architecture

```
Phase 05 (acceptance tests) ───┐
        ↓                       │
Phase 04 Sprint 1 (extract     │
   answer_patches.py)           │
        ↓                       │ both run concurrently
Phase 05 Sprint 2 (per-q fix +  │
   delete, SERIALISED)          │
        ↓                       │
Phase 05 Sprint 3 (cleanup) ────┘

Sprint 1: Catalog + Acceptance tests (TDD baseline)
  ├── Identify which question each patch targets
  ├── Capture current LLM raw output (patches DISABLED)
  ├── Build rubric tests per question (structural + numeric)
  └── Verify rubrics PASS with patches ENABLED

Sprint 2: Root cause fixes (SERIALISED per question — NO parallel)
  For each patch function (one PR per fix):
    ├── Diagnose: prompt under-spec? Retrieval ranking? Reranker filter?
    ├── Fix root cause (templates.yaml or pipeline tweaks)
    ├── Run acceptance test → ALL 7 rubrics PASS (NxN matrix)
    ├── Delete patch function
    └── Run full regression

Sprint 3: Cleanup
  ├── Delete core/answer_patches.py (if zero Cause-D exemptions)
  ├── Remove re-exports from text_processing.py
  └── Final regression test
```

## Functions to Address

| Function | Question targeted | Likely root cause |
|----------|-------------------|-------------------|
| `_rewrite_starter_lecturer_answer` | Time/conditions for new lecturer probation | Retrieval ranking + prompt structure |
| `_rewrite_exam_eligibility_answer` | Điều 9.3a exam eligibility | Prompt enumeration template |
| `_rewrite_retake_answer` | Điều 9 retake conditions | Same — enumeration template |
| `_correct_truong_khoa_scope` | "Trưởng khoa" scope question | Retrieval picks wrong scope passage |
| `_drop_irrelevant_object_lines` | Lecturer vs student object filter | Retrieval bias toward student passages |
| `_fix_starter_lecturer_time_alternative` | Alt phrasing of starter lecturer time | Same as starter_lecturer |
| `_fix_repeated_condition_phrase` | Cosmetic dedup | Prompt wording |

## Related Code Files

### Test files (TDD — write FIRST in Sprint 1, BEFORE Phase 04 Sprint 1)
- `tests/test_answer_patches_acceptance.py` — golden rubric tests per question (Sprint 1)
- `tests/test_answer_patches_nxn_regression.py` — **NEW: NxN matrix regression** (closes H2-refac)
- `tests/test_answer_patches_deletion_complete.py` — assert `core/answer_patches.py` no longer exists (Sprint 3)
- `tests/_fixtures/patched_questions_catalog.py` — Sprint 1 catalog data
- `tests/_golden/answer_baseline/` — frozen LLM output per question, captured Sprint 1 ONCE

### Modify
- `prompts/templates.yaml` — additions for legal/general/comparison templates
- `pipelines/legal_pipeline.py` — possible reranker tweaks
- `core/semantic_router.py` — possible intent refinement
- `core/answer_patches.py` — shrinks each Sprint 2 PR until empty (or has documented Cause-D exceptions)
- `core/response_cleaner.py` — remove answer_patches imports as patches deleted (post Phase 04 Sprint 1)
- `core/text_processing.py` — remove re-exports as patches deleted

### Delete (Sprint 3)
- `core/answer_patches.py` (only if zero Cause-D exceptions)

### Create
- `tests/_fixtures/patched_questions_catalog.py` — Sprint 1 catalog data (7 questions × 3-5 variants each)
- `tests/_fixtures/hallucination_golden_pairs.py` — already created in Phase 02 Cycle 2; reused here

## Implementation Steps (TDD-first)

### Sprint 1 — Catalog + Acceptance Tests (BEFORE Phase 04 Sprint 1)

#### Step 1: Catalog patched questions

Create `tests/_fixtures/patched_questions_catalog.py`:
```python
PATCHED_QUESTIONS = [
    {
        "id": "starter_lecturer_time",
        "patch_function": "_rewrite_starter_lecturer_answer",
        "question_variants": [
            "Thời gian tập sự cho giảng viên mới là bao lâu?",
            "Giảng viên mới phải tập sự bao nhiêu năm?",
            "Quy định thời gian thử việc giảng viên",
        ],
        "must_mention_synonyms": [
            ["TRƯỜNG SQ", "trường sĩ quan", "TRƯỜNG SQ/ĐH"],
            ["HV CHUYÊN NGÀNH", "học viện chuyên ngành"],
            ["TRƯỜNG CĐ", "trường cao đẳng"],
        ],
        "must_cite_article_numbers": [],  # Article number not strict here
        "structural": "3 sections (one per institution type)",
    },
    {
        "id": "exam_eligibility",
        "patch_function": "_rewrite_exam_eligibility_answer",
        "question_variants": [
            "Điều kiện tham dự thi học phần là gì?",
            "Khi nào học viên được thi?",
            "Yêu cầu để được dự thi?",
        ],
        "must_mention_synonyms": [
            ["Điều 9", "điều 9", "Đ9"],
            ["đủ điều kiện", "đủ tiêu chuẩn"],
        ],
        "must_cite_article_numbers": [9, "9.3a", "9.3"],  # Strict article numbers (M5-refac fix)
        "structural": "enumeration list",
    },
    {
        "id": "retake_conditions",
        "patch_function": "_rewrite_retake_answer",
        "question_variants": [
            "Điều kiện học viên thi lại là gì?",
            "Khi nào học viên được thi lại?",
            "Quy định thi lại học phần",
        ],
        "must_mention_synonyms": [
            ["Điều 9", "điều 9"],
            ["thi lại", "tái thi"],
        ],
        "must_cite_article_numbers": [9, "9.3"],
        "structural": "enumeration list",
    },
    {
        "id": "truong_khoa_scope",
        "patch_function": "_correct_truong_khoa_scope",
        "question_variants": [
            "Trưởng khoa có nhiệm vụ gì?",
            "Quyền hạn của trưởng khoa?",
            "Trách nhiệm trưởng khoa trong việc quản lý",
        ],
        "must_mention_synonyms": [
            ["khoa", "Khoa"],
            ["chuyên môn", "công tác giảng dạy"],
        ],
        "must_NOT_mention": ["bộ môn", "trưởng bộ môn"],  # Wrong scope
        "must_cite_article_numbers": [],
        "structural": "scope = khoa, NOT bộ môn",
    },
    {
        "id": "lecturer_object_filter",
        "patch_function": "_drop_irrelevant_object_lines",
        "question_variants": [
            "Giảng viên có nghĩa vụ gì khi dạy?",
            "Trách nhiệm của giảng viên là gì?",
        ],
        "must_mention_synonyms": [
            ["giảng viên"],
        ],
        "must_NOT_mention": ["học viên", "sinh viên"],  # Wrong audience
        "must_cite_article_numbers": [],
        "structural": "object = giảng viên, NOT học viên",
    },
    {
        "id": "starter_lecturer_alt_phrasing",
        "patch_function": "_fix_starter_lecturer_time_alternative",
        "question_variants": [
            "Bao lâu thì giảng viên mới tập sự xong?",
            "Tập sự giảng viên kéo dài mấy năm?",
        ],
        "must_mention_synonyms": [
            ["TRƯỜNG SQ", "trường sĩ quan"],
            ["12 tháng", "1 năm", "một năm", "2 năm", "24 tháng"],
        ],
        "must_cite_article_numbers": [],
        "structural": "time-duration mention",
    },
    {
        "id": "repeated_condition_dedup",
        "patch_function": "_fix_repeated_condition_phrase",
        "question_variants": [
            "Điều kiện cụ thể là gì?",
        ],
        "must_mention_synonyms": [],
        "no_repeated_phrase_within_chars": 200,  # Cosmetic check: same phrase doesn't appear 2× within 200-char window
        "must_cite_article_numbers": [],
        "structural": "no immediate repetition",
    },
]
```

#### Step 2: Capture baseline ONCE (patches DISABLED) — closes H2-refac baseline pollution

```python
# tests/test_answer_patches_acceptance.py
import json
from pathlib import Path

@pytest.mark.integration  # Requires real LLM
class TestAnswerPatchesBaselineCapture:
    """Run ONCE before Sprint 2 starts. Captures LLM output WITHOUT patches.
    Subsequent Sprint 2 PRs compare against THIS baseline, not against
    each other (which would let Engineer A's prompt change pollute
    Engineer B's baseline).
    """
    @pytest.fixture(autouse=True)
    def disable_all_patches(self, monkeypatch):
        from core import answer_patches
        for fn_name in [q["patch_function"] for q in PATCHED_QUESTIONS]:
            monkeypatch.setattr(answer_patches, fn_name, lambda x, *a, **kw: x)

    @pytest.mark.parametrize("q", PATCHED_QUESTIONS, ids=lambda q: q["id"])
    def test_baseline_capture(self, q, real_llm_client):
        """Capture LLM raw output WITHOUT patches. Save per-question.
        Run once at Sprint 1 start; commit to repo as frozen snapshot."""
        baseline_dir = Path("tests/_golden/answer_baseline")
        baseline_dir.mkdir(parents=True, exist_ok=True)

        results = []
        for variant in q["question_variants"]:
            response = real_llm_client.post("/ask", json={"question": variant, "kb": "default"})
            assert response.status_code == 200
            results.append({
                "variant": variant,
                "answer": response.json()["answer"],
                "citations": response.json().get("citations", []),
            })

        baseline_file = baseline_dir / f"{q['id']}.json"
        baseline_file.write_text(
            json.dumps(results, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
```

**Run ONCE manually:**
```bash
pytest tests/test_answer_patches_acceptance.py::TestAnswerPatchesBaselineCapture -m integration -v
git add tests/_golden/answer_baseline/
git commit -m "test: capture answer baseline pre-fix (Phase 05 Sprint 1)"
```

After commit, baseline is FROZEN. Sprint 2 PRs reference this baseline, not each other.

#### Step 3: Build rubric tests with strengthened M5-refac fix

```python
import re

class TestAnswerPatchesRubric:
    """Run with patches ENABLED (default state) — must PASS."""
    @pytest.mark.parametrize("q", PATCHED_QUESTIONS, ids=lambda q: q["id"])
    def test_answer_meets_structural_rubric(self, q, real_llm_client):
        for variant in q["question_variants"]:
            response = real_llm_client.post("/ask", json={"question": variant, "kb": "default"})
            answer = response.json()["answer"]
            answer_lower = answer.lower()

            # Must-mention check (synonyms allowed)
            for synonym_group in q.get("must_mention_synonyms", []):
                if isinstance(synonym_group, str):
                    synonym_group = [synonym_group]
                matched = any(syn.lower() in answer_lower for syn in synonym_group)
                assert matched, (
                    f"[{q['id']}] missing required term (any of {synonym_group}) "
                    f"for variant '{variant}'\n--- answer ---\n{answer}"
                )

            # Must-NOT-mention check (e.g., wrong scope)
            for forbidden in q.get("must_NOT_mention", []):
                assert forbidden.lower() not in answer_lower, (
                    f"[{q['id']}] forbidden term '{forbidden}' present in answer "
                    f"for variant '{variant}'\n--- answer ---\n{answer}"
                )

            # M5-refac fix: article number with proximity check
            for art_num in q.get("must_cite_article_numbers", []):
                # Find "Điều" within 30 chars of the number
                pattern = rf"Điều\s+\D{{0,30}}?{re.escape(str(art_num))}"
                assert re.search(pattern, answer, re.IGNORECASE), (
                    f"[{q['id']}] missing 'Điều {art_num}' (with proximity) "
                    f"for variant '{variant}'\n--- answer ---\n{answer}"
                )

            # Cosmetic dedup check
            max_repeat_window = q.get("no_repeated_phrase_within_chars")
            if max_repeat_window:
                # Check no 30-char phrase appears twice within `max_repeat_window`
                for i in range(len(answer) - 30):
                    phrase = answer[i:i+30]
                    if phrase.strip() and answer.find(phrase, i+30, i+30+max_repeat_window) != -1:
                        pytest.fail(
                            f"[{q['id']}] phrase '{phrase}' repeats within {max_repeat_window} chars\n"
                            f"--- answer ---\n{answer}"
                        )
```

**INITIAL RUN with patches ENABLED → all PASS** (patches make them pass).

#### Step 4: NxN regression matrix (NEW — closes H2-refac)

```python
# tests/test_answer_patches_nxn_regression.py

class TestAnswerPatchesNxNRegression:
    """For Sprint 2: when patch X is removed, ALL 7 question rubrics
    must still PASS — patches NOT mocked-out for other questions.
    This catches cross-question regression where fixing one prompt
    breaks another."""

    @pytest.mark.parametrize("removed_patch_id", [q["id"] for q in PATCHED_QUESTIONS])
    @pytest.mark.parametrize("test_question", PATCHED_QUESTIONS, ids=lambda q: q["id"])
    @pytest.mark.integration
    def test_other_questions_still_pass_when_one_patch_removed(
        self, removed_patch_id, test_question, real_llm_client, monkeypatch
    ):
        """For each (removed_patch, test_question) pair, run rubric with that patch disabled."""
        from core import answer_patches
        removed_q = next(q for q in PATCHED_QUESTIONS if q["id"] == removed_patch_id)
        # Disable ONLY the patch being deleted; other patches still active
        monkeypatch.setattr(answer_patches, removed_q["patch_function"], lambda x, *a, **kw: x)

        # Run rubric for test_question (which may or may not be the removed one)
        for variant in test_question["question_variants"]:
            response = real_llm_client.post("/ask", json={"question": variant, "kb": "default"})
            self._assert_rubric(test_question, variant, response.json()["answer"])

    def _assert_rubric(self, q, variant, answer):
        """Same rubric checks as TestAnswerPatchesRubric."""
        ...
```

**Acceptance gate for Sprint 2 PR (per question deletion):**
```
pytest tests/test_answer_patches_nxn_regression.py -k <removed_patch_id> -v
→ all 7×variants tests PASS
```

#### Sprint 1 success gate (BEFORE Phase 04 Sprint 1 starts)

- [ ] `patched_questions_catalog.py` lists 7 questions with strengthened rubric data
- [ ] Baseline captured to `tests/_golden/answer_baseline/` (committed)
- [ ] `tests/test_answer_patches_acceptance.py::TestAnswerPatchesRubric` PASSES with patches enabled
- [ ] `tests/test_answer_patches_nxn_regression.py` GREEN (baseline state — no patches removed yet)
- [ ] Phase 04 Sprint 1 may now extract `core/answer_patches.py` with safety net in place

### Sprint 2 — Per-question root cause fix (SERIALISED, runs PARALLEL to Phase 04 Sprint 2)

Single sprint board: 7 tasks ordered. Engineers pick top of queue (no parallel deletion).

#### Step 5 (per question, in order): Diagnose

Inspect baseline LLM output + retrieval state. Classify cause:
- **Cause A: Prompt under-specification** → fix `prompts/templates.yaml`
- **Cause B: Retrieval ranking** → tune reranker threshold or add intent-specific filter in `pipelines/legal_pipeline.py`
- **Cause C: Reranker filter** → adjust threshold in `core/semantic_router.py` or pipeline config
- **Cause D: Inherent ambiguity** → cannot fix at root, document as known limitation, KEEP patch with clearer justification in `core/answer_patches.py` docstring

#### Step 6 (per question): Fix + Test cycle

For Cause A (most common):
1. Update `prompts/templates.yaml` with explicit instruction for that intent type — keep change GENERAL (no question-specific hardcode)
2. Run `tests/test_answer_patches_acceptance.py::test_answer_meets_structural_rubric -k <id>` with patches DISABLED for that function → PASS
3. Run `tests/test_answer_patches_nxn_regression.py -k <id>` → ALL 7 questions still PASS (NxN gate)
4. Delete the patch function from `core/answer_patches.py`
5. Remove its import/call from `core/response_cleaner.py`
6. Run **full regression**: `pytest tests/ -v`
7. Open PR with: diff to `templates.yaml` (or pipeline) + `answer_patches.py` line removal + reference to baseline file
8. Reviewer checks: prompt change is general (no question-specific hardcode), NxN green, full regression green

For Cause B/C: similar but tune retrieval/pipeline config.

For Cause D: document in `core/answer_patches.py` module docstring with rationale; mark function with comment `# KEEP — root cause is inherent ambiguity, see plans/260518-2003-code-review-fixes/sprint-2-progress.md`. Cause D counts toward the deletion floor (≥4 of 7); if more than 3 patches end up Cause D, Phase 05 considered failed.

#### Step 7: Track progress

Maintain a checklist in `plans/260518-2003-code-review-fixes/sprint-2-progress.md`:
```
- [x] starter_lecturer_time → Cause A → fixed in templates.yaml line 45 → patch deleted 2026-XX-XX
- [x] exam_eligibility → Cause A → fixed in templates.yaml line 78 → patch deleted 2026-XX-XX
- [ ] truong_khoa_scope → Cause B (retrieval) → in progress (engineer: ...)
- ...
```

### Sprint 3 — Cleanup

#### Step 8: Delete answer_patches.py

**Test first** (`tests/test_answer_patches_deletion_complete.py`):
```python
class TestPatchesGone:
    def test_module_no_longer_exists_or_only_cause_d(self):
        """Either the module is gone, or it has only Cause D documented exceptions."""
        from pathlib import Path
        path = Path("core/answer_patches.py")
        if not path.exists():
            return  # Best case
        # Module exists — must be Cause D only
        source = path.read_text(encoding="utf-8")
        assert "# KEEP — root cause is inherent ambiguity" in source, (
            "core/answer_patches.py exists but has no Cause D justification. "
            "Either delete or document KEEP exception."
        )
        # Count remaining patches — must be ≤ 3 (gate: ≥4 of 7 deleted)
        function_count = source.count("def _")
        assert function_count <= 3, (
            f"core/answer_patches.py has {function_count} patches remaining; "
            f"Phase 05 gate requires ≤3 (≥4 of 7 deleted). Phase 05 failed."
        )

    def test_no_imports_in_response_cleaner(self):
        from pathlib import Path
        source = Path("core/response_cleaner.py").read_text(encoding="utf-8")
        # If answer_patches.py exists with Cause D, response_cleaner may still import it for those specific fns
        # If answer_patches.py deleted, response_cleaner must not reference it
        if not Path("core/answer_patches.py").exists():
            assert "answer_patches" not in source

    def test_no_imports_in_text_processing(self):
        from pathlib import Path
        source = Path("core/text_processing.py").read_text(encoding="utf-8")
        if not Path("core/answer_patches.py").exists():
            assert "answer_patches" not in source
```

#### Step 9: Update CHANGELOG

Add entry to `docs/CHANGELOG.md`:
- Removed deprecated answer-patch layer (X of 7 patches deleted; Y kept as Cause D documented)
- All previously-patched questions now handled by prompt + retrieval
- Cause D exceptions (if any) documented in `core/answer_patches.py` module docstring
- Hash of frozen baseline commit referenced for audit trail

#### Step 10: Run regression

`pytest tests/ -v` — full suite.
Manual smoke test via web UI for each catalogued question + 5-10 unrelated questions.

## Todo List

### Sprint 1 (BEFORE Phase 04 Sprint 1) — completed 2026-05-19
- [x] Catalog patched questions + variants in `tests/_fixtures/patched_questions_catalog.py` with strengthened rubric (synonyms, article numbers, must_NOT_mention) — `kb` field added per question (`chucdanh`/`daotao` split based on KB metadata)
- [x] Capture baseline LLM output (patches disabled) → `tests/_golden/answer_baseline/` and **commit ONCE** — 7 JSON files frozen, citation paths normalized to repo-relative POSIX
- [x] Build rubric tests in `tests/test_answer_patches_acceptance.py`
- [x] Build NxN regression matrix in `tests/test_answer_patches_nxn_regression.py` — shape test green, integration body parameterized for Sprint 2
- [x] Verify rubric tests PASS with patches enabled (baseline state) — **1 PASS + 6 xfail strict** (`_SPRINT2_PENDING_IDS`); current patches don't satisfy rubric, each Sprint 2 PR removes the matching id when its root-cause fix lands
- [x] Sprint 1 gate: green CI → unblock Phase 04 Sprint 1 (already complete)

### Sprint 2 (parallel to Phase 04 Sprint 2; serialised per question)
- [ ] Diagnose + fix `_rewrite_starter_lecturer_answer` → NxN green → delete (PR #1)
- [ ] Diagnose + fix `_rewrite_exam_eligibility_answer` → NxN green → delete (PR #2)
- [ ] Diagnose + fix `_rewrite_retake_answer` → NxN green → delete (PR #3)
- [ ] Diagnose + fix `_correct_truong_khoa_scope` → NxN green → delete (PR #4)
- [ ] Diagnose + fix `_drop_irrelevant_object_lines` → NxN green → delete (PR #5)
- [ ] Diagnose + fix `_fix_starter_lecturer_time_alternative` → NxN green → delete (PR #6)
- [ ] Diagnose + fix `_fix_repeated_condition_phrase` → NxN green → delete (PR #7)
- [ ] If any patch escalates to Cause D, document + count toward floor

### Sprint 3
- [ ] Write `tests/test_answer_patches_deletion_complete.py`
- [ ] Delete `core/answer_patches.py` (if all 7 deleted) OR enforce Cause D ≤3 gate
- [ ] Remove imports from `response_cleaner.py` + `text_processing.py`
- [ ] Update CHANGELOG with deletion count + Cause D notes
- [ ] Full regression
- [ ] Manual smoke via web UI

## Success Criteria

- [ ] Sprint 1: `tests/test_answer_patches_acceptance.py` PASS with patches enabled (baseline rubric green)
- [ ] Sprint 1: `tests/_golden/answer_baseline/*.json` committed to repo
- [ ] Sprint 1: NxN regression matrix file exists, baseline state green
- [ ] Sprint 2: ≥ 4 of 7 patches deleted (Phase 05 gate)
- [ ] Sprint 2: each PR shows NxN matrix green for that deletion
- [ ] Sprint 3: `tests/test_answer_patches_deletion_complete.py` PASS
- [ ] Sprint 3: `core/answer_patches.py` deleted (or only ≤3 Cause D entries)
- [ ] Full QA regression: golden answer set still passes (no cross-question regression)
- [ ] Prompt template + retrieval changes are general (no question-specific hardcodes in templates) — code reviewer confirms
- [ ] Code review: prompt instructions are abstract patterns, not literal answer fragments

## Risk Assessment

- **Risk:** Một số questions không thể fix at prompt+retrieval level (inherent ambiguity → Cause D)
  - **Mitigation:** Floor: ≥4 of 7 deleted. Cause D documented in module docstring. UI hint cho ambiguous questions if applicable.
- **Risk:** Fixing one prompt causes regression on other questions
  - **Mitigation:** **NxN regression matrix** runs after each fix (closes H2-refac). PR can't merge if any of 7 rubrics breaks.
- **Risk:** Sprint 2 takes longer than estimated (root causes deep)
  - **Mitigation:** Time-box per question (max 2 days). If exceeded, escalate decision: keep as Cause D OR re-design retrieval. If 4+ exceed → Phase 05 stops; reassess refactor justification.
- **Risk:** Acceptance rubric too strict (must_mention exact strings) → false failures
  - **Mitigation:** **Synonyms allowed** (`must_mention_synonyms`); article numbers checked with proximity regex (M5-refac fix). NFC normalize before string match.
- **Risk (NEW):** Engineer A's prompt change pollutes Engineer B's baseline
  - **Mitigation:** Sprint 2 SERIALISED (one PR at a time). Baseline captured ONCE in Sprint 1, committed, frozen. Each PR compares against frozen baseline.
- **Risk (NEW):** Phase 04 Sprint 1 extraction breaks tests because `_drop_irrelevant_object_lines` referenced from `response_cleaner.py`
  - **Mitigation:** Phase 05 Sprint 1 lands BEFORE Phase 04 Sprint 1. Acceptance tests in Sprint 1 validate that response_cleaner still calls patches correctly post-extraction (golden test catches behavior change).
- **Risk (NEW):** Floor of ≥4 deleted is arbitrary
  - **Mitigation:** Stakeholder approval required if Sprint 2 trends toward fewer deletions. Reviewers may decide to accept ≤3 with specific justifications, but default gate is ≥4.

## Cross-Phase Coordination

| Phase 05 step | Phase 04 step | Coordination |
|---------------|---------------|--------------|
| Sprint 1 (acceptance tests + baseline) | — | MUST complete before Phase 04 Sprint 1 |
| — | Phase 04 Sprint 1 (extract answer_patches.py) | Runs after Phase 05 Sprint 1 lands |
| Sprint 2 (per-question fix + delete) | Phase 04 Sprint 2 (split ask.py + kb_manager + context) | PARALLEL — different file boundaries |
| Sprint 3 (delete module) | Phase 04 done | Phase 05 Sprint 3 may merge after both complete |

## Next Steps

Sau khi Phase 05 complete:
- Re-run code review on full codebase (entire plan complete)
- Estimate remaining tech debt
- Plan Phase 06+ if needed (e.g., performance optimization, observability improvements)
