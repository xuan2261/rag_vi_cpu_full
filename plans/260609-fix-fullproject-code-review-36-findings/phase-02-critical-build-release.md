# Phase 02 — Critical Build / Release

## Context Links
- `requirements.in` (UTF-16, source of deps), `requirements-optional.txt`, `_archive/requirements_Old.txt`
- `Dockerfile:15,21` (COPY + pip install requirements.txt — file absent)
- `core/output_safety.py:16-21` (bleach import guarded; falls back to weaker regex when missing)

## Overview
- Priority: P1 (Critical)
- Status: pending
- No tracked `requirements.txt`; Dockerfile build fails, and `bleach` undeclared so the XSS sanitizer
  silently uses the weaker regex fallback in every deployment.

## Key Insights
- `requirements.in` is UTF-16 (verified by glob; not directly pip-installable as-is in a clean image).
- `output_safety` prefers `bleach.clean` (allowlist) when importable; without the dep it degrades to a denylist regex
  (the surface hardened further in Phase 04).
- Runtime deps observed in code: `faiss-cpu`, `fastapi`, `uvicorn`, `llama-cpp-python`, `pypdf`, `python-docx`,
  `rank-bm25`, `pydantic`, `numpy`, `sentence-transformers`/reranker stack — confirm against imports during GREEN.

## Requirements
- Functional: committed UTF-8 `requirements.txt` pinned, includes `bleach` + all runtime deps.
- Functional: `output_safety` uses the bleach path when bleach is importable.
- Non-functional: file parseable by `pip` and by a UTF-8 text read.

## Related Code Files
- Create: `requirements.txt` (UTF-8, pinned)
- Read for context: `requirements.in`, `Dockerfile`, top-level imports across `core/`, `routes/`
- Create: `tests/test_requirements_manifest_and_bleach_path.py`

## Implementation Steps
1. RED — add `tests/test_requirements_manifest_and_bleach_path.py`:
   - `test_requirements_txt_exists_and_is_utf8`: open `requirements.txt` with `encoding="utf-8"`; assert no decode error.
   - `test_requirements_lists_core_runtime_deps`: assert presence (case-insensitive) of `bleach`, `faiss-cpu`,
     `fastapi`, `llama-cpp-python`, `pypdf`, `python-docx`, `rank-bm25`.
   - `test_output_safety_uses_bleach_when_available`: skip if bleach not importable; else monkeypatch a sentinel on
     `core.output_safety._bleach.clean` and assert `sanitize_answer` routes through it.
   - Run → fails (file absent).
2. GREEN — derive deps from `requirements.in` (decode UTF-16 → UTF-8) reconciled with actual imports; add `bleach`;
   write pinned `requirements.txt` (UTF-8, no BOM). Install bleach into the test venv so the bleach-path test runs.
3. Blast radius — `pytest tests/ -v`; confirm `output_safety` existing tests still pass with bleach installed.

## Todo List
- [ ] Add failing manifest + bleach-path test
- [ ] Decode requirements.in, reconcile with imports
- [ ] Write UTF-8 pinned requirements.txt incl. bleach
- [ ] Install bleach in venv; bleach-path test green
- [ ] Full suite green

## Success Criteria
- `requirements.txt` present, UTF-8, pinned, lists all runtime deps + bleach.
- bleach-path test passes when bleach installed.

## Risk Assessment
- Med: pinning wrong versions could break install — pin to versions already resolved in the working env (freeze, then prune to direct deps).
- Low: adding bleach is additive; fallback path remains for envs without it.

## Security Considerations
- bleach allowlist is the primary XSS defense; this phase makes it the default deployed path. Phase 04 hardens the fallback for envs that still lack bleach.

## Next Steps
- Phase 04 depends on this for the allowlist sanitizer path.
