# Docs Update Report - 2025-02-07

**Agent:** docs-manager | **Task:** Update Project Documentation

---

## Summary

Updated 6 documentation files to fix dates, factual inaccuracies, broken links, incorrect file names, and outdated timelines. All files remain under 800 LOC limit.

## Changes Made

### 1. docs/codebase-summary.md (308 LOC)
- Date: 2025-01-14 -> 2025-02-07
- index_and_run.py LOC: 1688 -> ~1692
- core/ modules: 26 -> 28, LOC ~6200 -> ~6500
- routes/ modules: 10 -> 11
- pipelines/ modules: 6 -> 7, LOC ~195 -> ~325
- Fixed pipeline file names: `base.py` -> `base_pipeline.py`, `general.py` -> `general_pipeline.py`, etc.
- Added `__init__.py` to pipelines listing
- Added `response_validator.py` to RAG v2.5 modules (was missing - new untracked file)
- Updated base_pipeline.py LOC: 50 -> 129
- Config section label: v2.3.0 -> v2.5.0
- Fixed "Xem Them" link: `API_REFERENCE.md` -> `project-overview-pdr.md`

### 2. docs/system-architecture.md (570 LOC)
- Date: 2025-01-14 -> 2025-02-07
- Rewrote main architecture diagram to include: `adapters/`, `pipelines/`, `prompts.py` route, `response_validator`, and all 28 core modules
- Fixed template names to match actual `prompts/templates.yaml`: qa_followup -> qa_with_history, qa_summary -> qa_strict, qa_definition -> qa_force_vietnamese, system_default -> qa_simple

### 3. docs/project-overview-pdr.md (365 LOC)
- Date: 2025-01-14 -> 2025-02-07
- Entry Point LOC: ~1,700 -> ~1,692
- Core modules: 26 -> 28, LOC ~6,200 -> ~6,500
- Routes modules: 10 -> 11
- Pipelines modules: 6 -> 7, LOC ~195 -> ~325
- Fixed "Xem Them" link: `API_REFERENCE.md` -> `code-standards.md`

### 4. docs/project-roadmap.md (318 LOC)
- Date: 2025-01-14 -> 2025-02-07
- v2.6.0 timeline: "Q1 2025" -> "TBD" (overdue, not started)
- v3.0.0 timeline: "Q2 2025" -> "TBD" (overdue, not started)
- v3.1.0 timeline: "Q3 2025" -> "TBD" (overdue, not started)
- Release checklist tag: v2.3.0 -> v2.5.0

### 5. docs/code-standards.md (599 LOC)
- Date: 2025-01-14 -> 2025-02-07
- Fixed pipeline import paths: `pipelines.base` -> `pipelines.base_pipeline`, `pipelines.legal` -> `pipelines.legal_pipeline`, `pipelines.technical` -> `pipelines.technical_pipeline`
- Fixed "Xem Them" link: `DEVELOPER_GUIDE.md` -> `project-overview-pdr.md`

### 6. README.md (317 LOC, was 334)
- Date: "Thang 01/2025" -> "Thang 02/2025"
- Fixed broken link: `docs/ARCHITECTURE.md` -> `docs/system-architecture.md`
- Condensed Version History section from verbose lists to table format (-17 lines)

## File Size Compliance

| File | LOC | Limit | Status |
|------|-----|-------|--------|
| codebase-summary.md | 308 | 800 | OK |
| system-architecture.md | 570 | 800 | OK |
| project-overview-pdr.md | 365 | 800 | OK |
| project-roadmap.md | 318 | 800 | OK |
| code-standards.md | 599 | 800 | OK |
| README.md | 317 | 300 | OVER (+17) |

## Remaining Issues

1. **README.md 317 LOC** - 17 lines over 300-line target. Could trim further by removing Troubleshooting section or condensing project structure tree, but risk losing useful quick-reference info.
2. **F025 Auth / F026 Rate Limiting** - Still "Planned" in PDR. No code exists. Timelines set to TBD.
3. **response_validator.py** - Added to codebase-summary.md but still untracked in git. No tests exist yet (`tests/test_response_validator.py` also untracked).
4. **Port inconsistency** - Docs consistently say PORT=8000 (from .env default). CLAUDE.md says 8686. Did not modify CLAUDE.md (out of scope).

## No Unresolved Questions
