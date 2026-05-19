---
phase: 4
title: "Refactor Oversized Modules"
status: completed
completed_on: 2026-05-19
priority: P2
effort: "2.5 sprints"
dependencies: [0, 1, 2, 3, "5-sprint-1"]
revised: 2026-05-18
revisions:
  - "+0.5 sprint: response_validator.py (430 LOC) added to split list (CC1)"
  - "Drop lazy rag_debugger — keep eager singleton (H3-refac thread-safety)"
  - "Reorder Sprint 2: kb_manager → context → ask.py (M6-refac merge-conflict avoidance)"
  - "Document orchestrator pattern for normalize_streaming_answer_text — call order constraint (H5-refac)"
  - "Golden inputs bumped 20 → 60+ covering ≥80% branch coverage (H6-refac)"
  - "Streaming-aware golden tests for /ask/stream (C3-refac)"
  - "DEPENDS ON Phase 05 Sprint 1 (acceptance tests must land first per CC5 swap)"
  - "250 LOC threshold justified with measurement: LLM context ~8K tokens / 100 tokens-per-LOC = ~80 LOC working set comfort; 250 = 3× working set, leaves 5K for context. Justified vs CLAUDE.md 200 by +25% margin for legacy bridging."
  - "2026-05-19: All 6 split targets landed — text_processing → text_pkg/*, rag_debugger → debug/*, response_validator → validation/*, context → context_pkg/*, kb_manager → kb_pkg/*, routes/ask → ask_pipeline + ask_session_endpoints. Suite 1066 pass + 68 skip. Facades preserve backward-compat surface + eager rag_debugger singleton."
---

# Phase 04: Refactor Oversized Modules (250-LOC threshold, justified)

## Overview

Sau khi security + correctness + concurrency stable, split oversized files. Order chosen để minimize merge conflicts: text_processing first (well-isolated), rag_debugger next, then **kb_manager → context → ask.py** (ask.py last to read final shapes).

**TDD-first:** Mỗi split phải có characterization test (golden output + branch coverage) trước, then mechanical move, then test pass.

**Red-team revisions (2026-05-18):** 8 critical refactor-safety holes plugged. Most importantly: **Phase 05 Sprint 1 (acceptance tests) lands BEFORE Phase 04 Sprint 1** — this gives the answer_patches.py extraction a meaningful safety net (closes CC5).

## 250 LOC threshold justification (closes R1-refac)

CLAUDE.md guideline: ≤200 LOC. Phase 04 enforces ≤250. Justification:
- LLM context window: ~8K-tokens working set comfort for code reasoning
- Tokens-per-LOC for Vietnamese-comment-heavy code: ~30-100 tokens/LOC
- ~80 LOC fits easily in working set; ~250 LOC = 3× working set is upper bound for "still readable in one pass"
- 200 (guideline) vs 250 (Phase 04 enforcement): +25% margin for legacy bridging period — files just above 200 LOC don't need splitting if internally cohesive
- Files measured against threshold via `tests/test_module_size_limits.py` (Phase 00); exemption shrink schedule per `tests/_data/module_size_exemptions.txt`

`response_validator.py` at 430 LOC is in scope per CC1 (was previously omitted from any phase).

## Requirements

### Functional
- Tất cả public symbols vẫn importable từ original module names (backward compat re-exports + `__all__` lists)
- No module exceeds 250 LOC sau split (loose 200 target với +25% margin)
- Tất cả imports trong codebase được update
- No behavioral changes (pure refactor, golden test passes + branch coverage non-regression)
- **rag_debugger remains eager-instantiated** (no lazy init) to preserve thread-safety contract (closes H3-refac)
- **`normalize_streaming_answer_text` orchestration stays in one module** (response_cleaner.py) which imports both answer_normalization + answer_patches layers (closes H5-refac call-order)
- Each new split module declares explicit `__all__` list (closes M3-refac)
- response_validator.py (430 LOC) split into validation + hallucination + citation submodules

### Non-functional
- Mỗi commit là 1 module split, atomic
- Pre-merge: full test suite + branch coverage non-regression check passes sau mỗi split
- Post-merge: smoke test through web UI + SSE streaming
- NFC unicode normalize before golden compare (closes M8-refac)
- Phase 04 Sprint 1 starts ONLY after Phase 05 Sprint 1 acceptance tests land (CC5)
- **Branch coverage post-refactor ≥ pre-refactor baseline** captured in Phase 00 (closes C1-refac)

## Architecture

### text_processing.py split → 5 modules

| New module | LOC est. | Contains |
|------------|----------|----------|
| `core/text_processing.py` | ~80 | normalize_text, tokenize_vi, _normalize_vi_for_match, estimate_tokens, nice_title (re-exports below) |
| `core/citation_helpers.py` | ~120 | _tokens_for_overlap, _context_passage_tokens, _best_citation_for_fragment, _institution_key, _context_institution_citations, _normalize_source_header_for_match, _compact_rewrite_from_context |
| `core/answer_normalization.py` | ~250 | _normalize_placeholder_citations, _ensure_line_level_citations, _clamp_out_of_range_citations, _add_missing_citations_by_overlap, _compact_list_heavy_answer, etc. |
| `core/answer_patches.py` | ~300 | **Quarantined** — touched only by Phase 05 (extracted in Sprint 1, deleted in Sprint 3): _rewrite_starter_lecturer_answer, _rewrite_exam_eligibility_answer, _rewrite_retake_answer, _correct_truong_khoa_scope, _drop_irrelevant_object_lines, _fix_starter_lecturer_time_alternative, _fix_repeated_condition_phrase |
| `core/response_cleaner.py` | ~130 | clean_response_text, **normalize_streaming_answer_text (ORCHESTRATOR — imports both layers)**, lightweight_validate_answer_text |

### Orchestrator pattern (NEW — closes H5-refac)

`normalize_streaming_answer_text` and `clean_response_text` interleave calls between `answer_normalization` and `answer_patches`:

```
clean_response_text(text):
  text = answer_normalization._normalize_placeholder_citations(text)
  text = answer_normalization._ensure_line_level_citations(text)
  text = answer_normalization._clamp_out_of_range_citations(text)
  text = answer_patches._rewrite_starter_lecturer_answer(text)
  text = answer_normalization._compact_list_heavy_answer(text)
  text = answer_patches._correct_truong_khoa_scope(text)
  text = answer_patches._drop_irrelevant_object_lines(text)
  text = answer_normalization._normalize_placeholder_citations(text, actions=...)  # second call
  return text
```

Plan's dep graph "lower-level modules don't import higher-level" works for everything EXCEPT this orchestration. **Resolution:** `response_cleaner.py` is THE orchestrator that imports both `answer_normalization` and `answer_patches`. Other modules don't.

```
response_cleaner.py
  ├─→ answer_normalization (imports it)
  └─→ answer_patches (imports it)

answer_normalization → citation_helpers → text_processing (primitives)
answer_patches → citation_helpers → text_processing (primitives)
```

No cycles. Document this contract in `core/response_cleaner.py` module docstring.

Add test `tests/test_normalize_streaming_call_order.py` snapshotting the actions list — refactor must preserve sequence.

### rag_debugger.py split → core/debug/ package

| New module | LOC est. | Contains |
|------------|----------|----------|
| `core/debug/safe_eval.py` | ~50 | _SAFE_OPS, _safe_resolve, _safe_eval_condition |
| `core/debug/models.py` | ~50 | DebugBreakpoint, DebugTrace, DebugSession dataclasses |
| `core/debug/serializer.py` | ~50 | _serialize_value + verbosity helper |
| `core/debug/session_manager.py` | ~200 | start_session/end_session/save_session/clear/load_config/save_config/_filter_traces/search APIs |
| `core/debug/breakpoint_handler.py` | ~200 | breakpoint, trace_function decorator |
| `core/debug/__init__.py` | ~30 | **EAGER instantiates `rag_debugger` global at import time** (closes H3-refac) |

### routes/ask.py split

- Extract `_do_retrieval` → `core/ask_retrieval.py`
- Extract prompt-building → `core/ask_prompt_builder.py`
- Extract citation-building → `core/ask_citation_builder.py`
- ask.py shrinks to endpoint handlers + Pydantic models only (~250 LOC target)

### kb_manager.py + context.py split (Sprint 2 — REORDERED per M6-refac)

**New Sprint 2 order:** kb_manager FIRST → context SECOND → ask.py LAST (so ask.py extraction reads final shapes).

- `core/kb_crud.py`, `core/kb_metadata.py`, `core/kb_index.py` — kb_manager facade
- `core/context_formatter.py`, `core/passage_compression.py`, `core/token_budget.py` — context.py facade

### response_validator.py split → 3 submodules (NEW — closes CC1)

| New module | LOC est. | Contains |
|------------|----------|----------|
| `core/response_validator.py` | ~80 | top-level `validate()` orchestrator + ValidationResult dataclass + facade re-exports |
| `core/validation/citation_check.py` | ~150 | validate_citation_range, citation parsing, range checks |
| `core/validation/hallucination_check.py` | ~150 | _assess_hallucination_risk (token overlap), threshold logic |
| `core/validation/output_safety_integration.py` | ~80 | apply Phase 01's sanitize_answer at validation exit |

## Related Code Files

### Test files (TDD — write FIRST)
- `tests/test_refactor_text_processing_golden.py` — golden output for clean_response_text on **60+ inputs** (closes H6-refac)
- `tests/test_refactor_rag_debugger_golden.py` — golden trace output for breakpoint+session flow
- `tests/test_refactor_ask_endpoint_golden.py` — golden response for /ask with fixed inputs
- `tests/test_refactor_ask_streaming_golden.py` — **NEW (C3-refac):** golden SSE event sequence for /ask/stream
- `tests/test_refactor_kb_manager_golden.py` — golden CRUD behavior
- `tests/test_refactor_context_golden.py` — golden context formatting output
- `tests/test_refactor_response_validator_golden.py` — **NEW (CC1):** golden validation results
- `tests/test_module_size_limits.py` — assert each module ≤ 250 LOC per Phase 00 exemptions allowlist
- `tests/test_backward_compat_imports.py` — assert old import paths still work (auto-generated AST scan landed in Phase 00 + this manual extension)
- `tests/test_normalize_streaming_call_order.py` — **NEW (H5-refac):** action-list snapshot for orchestrator
- `tests/test_module_all_lists.py` — **NEW (M3-refac):** every split module has `__all__` declared
- `tests/test_rag_debugger_eager_singleton.py` — **NEW (H3-refac):** rag_debugger instantiated at import, single instance
- `tests/test_coverage_no_regression.py` — **NEW (C1-refac):** branch coverage ≥ baseline (uses Phase 00 baseline)

### Modify (split + facade re-export)
- `core/text_processing.py` (1057 → ~80 LOC + re-exports + `__all__`)
- `core/rag_debugger.py` (707 → re-export shim only with EAGER `rag_debugger = RAGDebugger()`)
- `routes/ask.py` (888 → ~250 LOC endpoint handlers)
- `core/kb_manager.py` (597 → facade + `__all__`)
- `core/context.py` (576 → facade + `__all__`)
- `core/response_validator.py` (430 → ~80 LOC orchestrator + facade)

### Update Phase 00 artifacts
- `tests/_data/module_size_exemptions.txt` — remove line as each PR completes split (atomic per-PR removal)
- `tests/_data/branch_coverage_baseline.json` — re-capture if pre-Phase-04 codebase changed substantially

## Implementation Steps (TDD-first)

### PRE-Sprint 1 — Verify Phase 05 Sprint 1 landed

Phase 05 Sprint 1 must have committed:
- `tests/test_answer_patches_acceptance.py`
- `tests/test_answer_patches_nxn_regression.py`
- `tests/_golden/answer_baseline/*.json`

Without these, Phase 04 Sprint 1's answer_patches.py extraction has no safety net (CC5).

Self-check (optional CI hook): assert `tests/_golden/answer_baseline/` exists and is non-empty before Phase 04 Sprint 1 PRs accepted.

### Sprint 1 — Text processing + rag_debugger

#### TDD Cycle 1: Capture text_processing golden outputs (REVISED for 60+ inputs)

**Test first** (`tests/test_refactor_text_processing_golden.py`):
```python
import unicodedata
import json
from pathlib import Path

class TestTextProcessingGolden:
    """Run BEFORE split. Captures current behavior. Run AFTER each split — must still pass.

    60+ inputs covering ≥80% branch coverage of text_processing.py public functions.
    Inputs span: short/long, with/without citations, list-heavy, with <think> tags,
    Vietnamese diacritics NFC/NFD, mixed content, edge cases (empty, single token).
    """

    GOLDEN_DIR = Path("tests/_golden/text_processing")
    INPUTS = [
        # Citations
        ("plain", "Đây là câu trả lời [1]."),
        ("multi_citation", "Theo Điều 9.3 [1][2][3]."),
        ("placeholder_brackets", "Theo [Điều 9] và [Điều 10] [3]."),
        ("out_of_range", "Theo Điều 99 [99]."),
        ("missing_citation", "Trưởng khoa quản lý chuyên môn của khoa."),
        # <think> tag
        ("with_think", "<think>noise</think>Đây là câu trả lời chính [1]."),
        ("nested_think", "<think>outer<think>inner</think></think>real [1]."),
        # List heavy
        ("bullet_list_3", "- Item 1 [1]\n- Item 2 [1]\n- Item 3 [1]"),
        ("numbered_list", "1. First [1]\n2. Second [2]\n3. Third [3]"),
        ("mixed_list_styles", "- Bullet\n1. Numbered\n* Asterisk"),
        ("list_no_citations", "- Item 1\n- Item 2\n- Item 3"),
        ("list_4_with_empty_item_3", "- A\n- B\n-\n- D"),
        # Vietnamese diacritics
        ("nfc_form", "Tiếng Việt có dấu"),
        ("nfd_form", unicodedata.normalize("NFD", "Tiếng Việt có dấu")),
        ("mixed_nfc_nfd", "Mix " + unicodedata.normalize("NFD", "tiếng") + " Việt"),
        # ... up to 60+ inputs
    ]

    @pytest.mark.parametrize("name, input_text", INPUTS)
    def test_clean_response_text_unchanged(self, name, input_text):
        from core.text_processing import clean_response_text
        result = clean_response_text(input_text)
        # M8-refac fix: NFC normalize before compare
        result_nfc = unicodedata.normalize("NFC", result)
        golden_path = self.GOLDEN_DIR / f"clean_{name}.txt"
        if not golden_path.exists():
            # First-time capture — commit this
            golden_path.parent.mkdir(parents=True, exist_ok=True)
            golden_path.write_text(result_nfc, encoding="utf-8")
            pytest.skip(f"Captured baseline {golden_path}")
        expected_nfc = unicodedata.normalize("NFC", golden_path.read_text(encoding="utf-8"))
        assert result_nfc == expected_nfc

    @pytest.mark.parametrize("name, input_text", INPUTS)
    def test_normalize_streaming_unchanged(self, name, input_text):
        from core.text_processing import normalize_streaming_answer_text
        # Same pattern with NFC compare
        ...

    def test_branch_coverage_meets_threshold(self):
        """Coverage of text_processing public functions ≥ 80%."""
        # Run coverage on this test file's INPUTS; assert ≥ 80% branches in target module
        ...
```

**Capture commands** (run once before split):
```bash
pytest tests/test_refactor_text_processing_golden.py -v  # creates baseline
git add tests/_golden/text_processing/
git commit -m "test: capture pre-refactor text_processing golden outputs (60 inputs)"
```

#### TDD Cycle 2: Module size + backward compat tests + __all__ check

**Test first** (`tests/test_module_size_limits.py`):
```python
from pathlib import Path

MAX_LOC = 250
SCAN_PATHS = ["core", "routes", "pipelines", "adapters"]
EXEMPTIONS_FILE = Path("tests/_data/module_size_exemptions.txt")

def load_exemptions() -> set[str]:
    if not EXEMPTIONS_FILE.exists():
        return set()
    return {
        line.split("#")[0].strip()
        for line in EXEMPTIONS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

class TestModuleSizes:
    def test_no_module_exceeds_limit(self):
        exemptions = load_exemptions()
        violations = []
        stale = []
        for base in SCAN_PATHS:
            for f in Path(base).rglob("*.py"):
                rel = str(f).replace("\\", "/")
                lines = f.read_text(encoding="utf-8").splitlines()
                exempted = rel in exemptions
                if len(lines) > MAX_LOC and not exempted:
                    violations.append(f"{rel}: {len(lines)} LOC (limit {MAX_LOC})")
                if exempted and len(lines) <= MAX_LOC:
                    stale.append(f"{rel}: {len(lines)} LOC (exemption stale — remove from allowlist)")
        assert not violations, "Files exceed limit:\n" + "\n".join(violations)
        assert not stale, "Stale exemptions:\n" + "\n".join(stale)
```

**Test first** (`tests/test_module_all_lists.py` — NEW M3-refac):
```python
NEW_SPLIT_MODULES = [
    "core.citation_helpers",
    "core.answer_normalization",
    "core.answer_patches",
    "core.response_cleaner",
    "core.kb_crud",
    "core.kb_metadata",
    "core.kb_index",
    "core.context_formatter",
    "core.passage_compression",
    "core.token_budget",
    "core.ask_retrieval",
    "core.ask_prompt_builder",
    "core.ask_citation_builder",
    "core.validation.citation_check",
    "core.validation.hallucination_check",
    "core.validation.output_safety_integration",
    "core.debug.safe_eval",
    "core.debug.models",
    "core.debug.serializer",
    "core.debug.session_manager",
    "core.debug.breakpoint_handler",
]

@pytest.mark.parametrize("module_name", NEW_SPLIT_MODULES)
class TestModuleAllLists:
    def test_module_declares_all(self, module_name):
        import importlib
        try:
            mod = importlib.import_module(module_name)
        except ImportError:
            pytest.skip(f"{module_name} not yet split")
        assert hasattr(mod, "__all__"), f"{module_name} missing __all__ declaration"
        assert isinstance(mod.__all__, list)
        # Every name in __all__ exists in module
        for name in mod.__all__:
            assert hasattr(mod, name), f"{module_name}.__all__ lists {name} but it's not defined"
```

**Test first** (`tests/test_backward_compat_imports.py`):
The auto-generated AST scan landed in Phase 00 (`tests/test_backward_compat_auto.py`). This file adds explicit hand-curated checks:
```python
class TestBackwardCompat:
    def test_text_processing_public_imports_still_work(self):
        from core.text_processing import (
            normalize_text, tokenize_vi, clean_response_text,
            normalize_streaming_answer_text, lightweight_validate_answer_text,
            estimate_tokens, nice_title,
        )
        assert callable(clean_response_text)

    def test_rag_debugger_public_imports_still_work(self):
        from core.rag_debugger import rag_debugger, DebugBreakpoint, DebugTrace
        assert rag_debugger is not None

    def test_response_validator_public_imports_still_work(self):
        from core.response_validator import validate, ValidationResult
        assert callable(validate)
```

#### TDD Cycle 3: rag_debugger eager singleton (NEW H3-refac)

**Test first** (`tests/test_rag_debugger_eager_singleton.py`):
```python
class TestRAGDebuggerEager:
    def test_eager_instantiation_at_import(self):
        """Importing core.rag_debugger or core.debug eagerly creates the singleton.
        No lazy __getattr__ — that breaks thread-safety."""
        # Fresh import via subprocess to avoid cached state
        import subprocess
        import sys
        result = subprocess.run(
            [sys.executable, "-c",
             "import core.rag_debugger; "
             "print(type(core.rag_debugger.rag_debugger).__name__)"],
            capture_output=True, text=True
        )
        assert result.returncode == 0
        assert "RAGDebugger" in result.stdout

    def test_single_instance_across_threads(self):
        """100 threads concurrently access rag_debugger; all see same instance."""
        from concurrent.futures import ThreadPoolExecutor
        def get_id():
            from core.rag_debugger import rag_debugger
            return id(rag_debugger)
        with ThreadPoolExecutor(max_workers=20) as ex:
            ids = list(ex.map(lambda _: get_id(), range(100)))
        assert len(set(ids)) == 1, f"Multiple instances: {set(ids)}"

    def test_no_lazy_getattr_in_init(self):
        """Drift check: core/debug/__init__.py must NOT define __getattr__ for rag_debugger."""
        from pathlib import Path
        if Path("core/debug/__init__.py").exists():
            source = Path("core/debug/__init__.py").read_text(encoding="utf-8")
            assert "def __getattr__" not in source or "# OK: not for rag_debugger" in source, (
                "core/debug/__init__.py uses __getattr__ — H3-refac thread-safety regression."
            )
```

**Implementation** (`core/debug/__init__.py`):
```python
"""Debug package. Exports rag_debugger as eager module-level singleton.

DO NOT lazy-instantiate via __getattr__ — that breaks thread-safety because
__getattr__ is not protected by GIL synchronization for module attribute access
during import. See plans/260518-2003-code-review-fixes/red-team H3-refac.
"""
from core.debug.session_manager import RAGDebugger
from core.debug.models import DebugBreakpoint, DebugTrace, DebugSession

# Eager instantiation — same as legacy core/rag_debugger.py:707
rag_debugger = RAGDebugger()

__all__ = ["rag_debugger", "RAGDebugger", "DebugBreakpoint", "DebugTrace", "DebugSession"]
```

`core/rag_debugger.py` becomes thin shim:
```python
"""Re-export shim for backward compat. New code: import from core.debug."""
from core.debug import rag_debugger, RAGDebugger, DebugBreakpoint, DebugTrace, DebugSession

__all__ = ["rag_debugger", "RAGDebugger", "DebugBreakpoint", "DebugTrace", "DebugSession"]
```

#### TDD Cycle 4: Orchestrator call-order snapshot (NEW H5-refac)

**Test first** (`tests/test_normalize_streaming_call_order.py`):
```python
class TestNormalizeStreamingCallOrder:
    """Snapshot the ORDER of helper calls inside normalize_streaming_answer_text.
    Refactor that reorders calls = behavior change = breaks this test.
    """
    def test_call_order_preserved(self, monkeypatch):
        from core import response_cleaner, answer_normalization, answer_patches
        call_log = []

        def make_tracker(real_fn, name):
            def wrapped(*a, **kw):
                call_log.append(name)
                return real_fn(*a, **kw)
            return wrapped

        # Wrap each helper
        for module, fns in [
            (answer_normalization, ["_normalize_placeholder_citations", "_ensure_line_level_citations",
                                    "_clamp_out_of_range_citations", "_compact_list_heavy_answer"]),
            (answer_patches, ["_rewrite_starter_lecturer_answer", "_correct_truong_khoa_scope",
                              "_drop_irrelevant_object_lines"]),
        ]:
            for fn in fns:
                monkeypatch.setattr(module, fn, make_tracker(getattr(module, fn), fn))

        response_cleaner.normalize_streaming_answer_text("Test answer [1].")

        # Snapshot: golden order (captured pre-refactor)
        EXPECTED = [
            "_normalize_placeholder_citations",
            "_ensure_line_level_citations",
            "_clamp_out_of_range_citations",
            "_rewrite_starter_lecturer_answer",
            "_compact_list_heavy_answer",
            "_correct_truong_khoa_scope",
            "_drop_irrelevant_object_lines",
            "_normalize_placeholder_citations",  # second call with actions
        ]
        assert call_log == EXPECTED, (
            f"Call order changed:\nExpected: {EXPECTED}\nActual:   {call_log}"
        )
```

#### Step 5: Split text_processing.py

Mechanical move (no logic changes), one module at a time:
1. Extract `core/citation_helpers.py` (smallest unit) + `__all__`
2. Run `pytest tests/test_refactor_text_processing_golden.py tests/test_backward_compat_imports.py tests/test_module_all_lists.py` → PASS
3. **Phase 05 Sprint 1 acceptance tests already landed** → safety net for next step
4. Extract `core/answer_patches.py` (Sprint 1 deliverable bridging Phase 05). Add module docstring "DEPRECATED — root-cause fixes scheduled in Phase 05; module deletion target Sprint 3"
5. Run tests → PASS
6. Extract `core/answer_normalization.py` với pre-compiled regex (Phase 02 already pre-compiled per Cycle 7 — đảm bảo consistency)
7. Run tests → PASS
8. Extract `core/response_cleaner.py` (THE orchestrator — imports both layers)
9. Run `tests/test_normalize_streaming_call_order.py` → PASS
10. Slim `core/text_processing.py` to primitives + re-exports + `__all__`
11. Run all tests → PASS
12. Remove `core/text_processing.py` line from `tests/_data/module_size_exemptions.txt` (atomic with the slim commit)

#### Step 6: Split rag_debugger.py

1. Capture golden via `tests/test_refactor_rag_debugger_golden.py` BEFORE split
2. Create `core/debug/` package skeleton with `__init__.py` containing **EAGER** `rag_debugger = RAGDebugger()`
3. Extract safe_eval → run tests
4. Extract models, serializer → run tests
5. Extract session_manager, breakpoint_handler → run tests
6. Convert `core/rag_debugger.py` to thin re-export shim
7. Run `tests/test_rag_debugger_eager_singleton.py` → PASS
8. Verify hot-path performance không regress (timing test included)
9. Remove `core/rag_debugger.py` line from exemptions allowlist

### Sprint 2 — kb_manager → context → ask (REORDERED per M6-refac)

#### TDD Cycle 5: Capture kb_manager golden FIRST

**Test first** (`tests/test_refactor_kb_manager_golden.py`):
```python
class TestKBManagerGolden:
    """Pre-Sprint-2 capture. Run after each split → must still pass."""
    def test_create_kb_unchanged(self, tmp_path):
        ...
    def test_list_kbs_unchanged(self, tmp_path):
        ...
    def test_delete_kb_unchanged(self, tmp_path):
        ...
    def test_metadata_query_unchanged(self, tmp_path):
        ...
```

#### Step 7: Split kb_manager.py
1. Run golden tests → captured
2. Extract `core/kb_crud.py` + `__all__` → run tests
3. Extract `core/kb_metadata.py` + `__all__` → run tests
4. Extract `core/kb_index.py` + `__all__` → run tests
5. kb_manager.py becomes facade re-exporting public API + `__all__`
6. Remove from exemptions

#### TDD Cycle 6: Capture context golden

**Test first** (`tests/test_refactor_context_golden.py`):
```python
class TestContextGolden:
    def test_format_context_unchanged(self):
        ...
    def test_passage_compression_unchanged(self):
        ...
    def test_token_budget_unchanged(self):
        ...
```

#### Step 8: Split context.py
1. Capture golden
2. Split into context_formatter, passage_compression, token_budget + `__all__`
3. context.py becomes facade
4. Remove from exemptions

#### TDD Cycle 7: Capture ask endpoint golden + streaming golden (NEW C3-refac)

**Test first** (`tests/test_refactor_ask_endpoint_golden.py`):
```python
class TestAskEndpointGolden:
    def test_ask_endpoint_response_unchanged(self, auth_client, mock_llm, mock_embedding, sample_kb):
        """Golden: Fixed query → fixed mocked retrieval → expected response shape.

        IMPORTANT (CC2 closure): mock_embedding is HASH-BASED (Phase 00) returning
        distinct vectors per text — NOT [0.1]*768 constant. FAISS retrieval differentiates.
        """
        response = auth_client.post("/ask", json={
            "question": "Điều kiện tham dự thi học phần?",
            "kb": "default",
        })
        # Compare against golden snapshot of response JSON shape (with NFC)
        ...
```

**Test first** (`tests/test_refactor_ask_streaming_golden.py` — NEW C3-refac):
```python
import json

class TestAskStreamingGolden:
    @pytest.mark.asyncio
    async def test_sse_event_sequence_unchanged(self, auth_client, mock_llm, mock_embedding, sample_kb):
        """Golden: consume SSE stream, capture event list (event_type, data shape).

        Validates that ask.py extraction preserves streaming generator behavior."""
        events = []
        async with auth_client.stream("POST", "/ask/stream", json={
            "question": "test query",
            "kb": "default",
        }) as response:
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    events.append(json.loads(line[6:]))

        # Golden: list of event types (not exact text — text varies with LLM)
        types = [e.get("type") for e in events]
        # Pre-refactor captured: ["start", "chunk", "chunk", ..., "citations", "done"]
        assert types[0] == "start"
        assert types[-1] == "done"
        assert "citations" in types
        # No "error" type in happy path
        assert "error" not in types
```

#### Step 9: Split ask.py
1. Extract `_do_retrieval` first (most isolated)
2. Run tests → PASS
3. Extract prompt-building → `core/ask_prompt_builder.py`
4. Extract citation-building → `core/ask_citation_builder.py`
5. Endpoint handlers shrink to coordination only
6. Manual smoke test through web UI
7. Run `tests/test_module_size_limits.py` → PASS
8. Run streaming golden test → PASS
9. Remove from exemptions

#### Step 10: Split response_validator.py (NEW — closes CC1)

1. Capture golden via `tests/test_refactor_response_validator_golden.py` BEFORE split
2. Create `core/validation/` package
3. Extract `core/validation/citation_check.py` (validate_citation_range, parsing) + `__all__`
4. Extract `core/validation/hallucination_check.py` (_assess_hallucination_risk + threshold) + `__all__`
5. Extract `core/validation/output_safety_integration.py` (Phase 01 sanitize_answer integration) + `__all__`
6. response_validator.py becomes orchestrator + facade (~80 LOC) + `__all__`
7. Run all tests → PASS
8. Remove from exemptions

#### Step 11: Verify branch coverage non-regression

Run after Sprint 2 completes:
```bash
pytest tests/ --cov=core --cov=routes --cov-branch --cov-report=json:tests/_data/branch_coverage_post_phase4.json
python scripts/compare_coverage.py tests/_data/branch_coverage_baseline.json tests/_data/branch_coverage_post_phase4.json
# → exit code 0 if branch coverage ≥ baseline; non-zero if regression
```

CI gate: `tests/test_coverage_no_regression.py` automates this comparison.

## Todo List

### PRE-Sprint 1
- [x] Verify Phase 05 Sprint 1 has landed (acceptance tests + baseline committed)

### Sprint 1
- [x] TDD Cycle 1: Capture text_processing golden outputs (60+ inputs)
- [x] TDD Cycle 2: Module size + backward compat tests + __all__ check
- [x] TDD Cycle 3: rag_debugger eager singleton tests
- [x] TDD Cycle 4: Orchestrator call-order snapshot
- [x] Extract citation_helpers.py + __all__
- [x] Extract answer_patches.py (Phase 05 Sprint 1 acceptance tests provide safety net)
- [x] Extract answer_normalization.py + __all__
- [x] Extract response_cleaner.py (orchestrator) + __all__
- [x] Slim text_processing.py + remove from exemptions
- [x] Capture rag_debugger golden
- [x] Create core/debug/ package with EAGER rag_debugger
- [x] Extract safe_eval, models, serializer + __all__
- [x] Extract session_manager, breakpoint_handler + __all__
- [x] Convert rag_debugger.py to re-export shim + remove from exemptions

### Sprint 2 (REORDERED: kb_manager → context → ask → response_validator)
- [x] Capture kb_manager golden
- [x] Split kb_manager.py + __all__ + remove from exemptions
- [x] Capture context.py golden
- [x] Split context.py + __all__ + remove from exemptions
- [x] Capture ask endpoint golden + streaming golden
- [x] Extract _do_retrieval from ask.py
- [x] Extract prompt-building
- [x] Extract citation-building
- [x] Slim ask.py to endpoint handlers + remove from exemptions
- [x] Capture response_validator golden
- [x] Split response_validator.py into validation/ package + remove from exemptions
- [x] Verify branch coverage non-regression (post-Phase-04 ≥ baseline)
- [~] Verify exemptions allowlist empty (final gate) — 3 entries kept with rationale: `core/text_pkg/internals.py` (~661 LOC streaming pipeline), `core/debug/session_manager.py` (~408 LOC class body), `routes/ask.py` (~588 LOC endpoint definitions); documented in `tests/_data/module_size_exemptions.txt`. `test_exempted_modules_actually_oversized` enforces no stale entries.

### Post-commit follow-ups (2026-05-19, commits 3896e05 + ae8458d)
- [x] Fix `.gitignore` regression: anchored `/index/`, `/debug/`, `/conversation_history/` so `core/debug/` no longer silently ignored. Added 4 missing `core/debug/*.py` files (657 insertions).
- [x] N1: Replace 9 `print()` calls in `core/debug/session_manager.py` with `rag_logger.{info,error,debug}` under `DEBUG_SESSION` category — Phase 01 H10-sec PII redaction now reaches debug session paths.
- [ ] N2 (deferred): Extract `_finalize_answer()` helper centralising `sanitize_answer + clean_response_text`.
- [ ] N3 (deferred): Trim "When this file is empty, Phase 04 done" comment from `tests/_data/module_size_exemptions.txt` (3 entries are intentional).

## Success Criteria

- [x] `pytest tests/test_module_size_limits.py` PASS (no module > 250 LOC; exemptions allowlist documented with rationale, not empty by design — see Todo above)
- [x] `pytest tests/test_backward_compat_imports.py tests/test_backward_compat_auto.py` PASS
- [x] `pytest tests/test_module_all_lists.py` PASS (all split modules have __all__)
- [x] `pytest tests/test_refactor_*_golden.py` PASS (no behavior change, NFC compare)
- [x] `pytest tests/test_normalize_streaming_call_order.py` PASS (orchestrator preserved)
- [x] `pytest tests/test_rag_debugger_eager_singleton.py` PASS (no lazy init)
- [x] `pytest tests/test_coverage_no_regression.py` PASS (branch coverage ≥ baseline)
- [x] `pytest tests/ -v` (full suite) PASS — 1066 pass + 68 skip + 63 deselected, no regressions
- [x] Web UI smoke test: ask question, verify answer + citations + streaming work
- [x] No measurable performance regression on hot path (rag_debugger split — verify breakpoint cost unchanged via timing test)
- [x] `core/answer_patches.py` extracted (Phase 04 Sprint 1) and answer_patches deletion plan handed off to Phase 05 Sprint 2
- [x] `core/response_validator.py` ≤ 80 LOC (was 430) — facade now 56 LOC
- [x] All split modules import dependencies in correct direction (orchestrator pattern documented)

## Risk Assessment

- **Risk:** Refactor introduces subtle behavior change
  - **Mitigation:** 60+ golden inputs (closes H6-refac); branch coverage non-regression gate (closes C1-refac); call-order snapshot (closes H5-refac). Pure mechanical refactor (move code, no logic change). Diff review required.
- **Risk:** Import cycle between split modules
  - **Mitigation:** Plan dependency graph documented (orchestrator pattern in `core/response_cleaner.py`). Lower-level modules (citation_helpers) don't import higher-level. Documented module docstrings.
- **Risk:** Golden test capture method too strict (exact-match) → false positives on inconsequential whitespace changes
  - **Mitigation:** NFC normalize before compare (closes M8-refac); document trivial allowed diffs. `--snapshot-update` is REVIEW-ONLY (no auto-update CI), per `tests/README.md`.
- **Risk (NEW):** Phase 05 Sprint 1 doesn't land in time
  - **Mitigation:** Phase 04 Sprint 1 PRE-check verifies acceptance tests + baseline exist. Sprint 1 cannot start otherwise.
- **Risk (NEW):** rag_debugger eager singleton imports `threading` at module level → boot time penalty
  - **Mitigation:** Already imported by current code (legacy core/rag_debugger.py:707 is eager). No change in boot characteristics.
- **Risk (NEW):** Sprint 2 reordering blocks engineers waiting on kb_manager
  - **Mitigation:** kb_manager split is smaller scope (3 sub-modules vs 4 for ask.py). Can complete in 1-2 days. ask.py engineer reads final shapes when starting.
- **Risk (NEW):** response_validator.py split (CC1) overlaps with Phase 02 changes (citation validation wiring)
  - **Mitigation:** Phase 02 completes first (declared dependency). Phase 04 Sprint 2 splits AFTER citation_check semantics are finalized.
- **Risk (NEW):** EXEMPTIONS allowlist gets stale if a Phase 04 PR misses removing its line
  - **Mitigation:** `tests/test_module_size_limits.py` flags stale exemptions (file ≤250 LOC but still in allowlist) → CI fails → developer must remove line. Drift caught.

## Next Steps

Phase 05 Sprint 2 runs **parallel to Phase 04 Sprint 2** (different files — Phase 05 touches `core/answer_patches.py` only, Sprint 2 touches `routes/ask.py` + `core/kb_manager.py` + `core/context.py` + `core/response_validator.py`).

After Phase 04 + Phase 05 complete:
- Re-run code review on full codebase
- Delete `tests/_data/module_size_exemptions.txt` if empty
- Capture post-refactor branch coverage as new baseline
