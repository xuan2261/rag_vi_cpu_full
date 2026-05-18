---
name: researcher-260518-test-infrastructure-and-tdd-conventions
description: Test infrastructure audit and TDD conventions for HVHQ RAG project — pytest setup, fixture patterns, phase coverage, gotchas
metadata:
  type: project
---

# Test Infrastructure & TDD Conventions — HVHQ RAG

**Date:** 2026-05-18  
**Scope:** D:\NCKH_2025\rag_vi_cpu_full\tests\ (512 tests, ~3s cold run)

---

## 1. Framework Setup

- **pytest 9.0.2** — no `pytest.ini`, no `pyproject.toml` at root, **no `conftest.py`**
- **pytest-xdist 3.8.0** installed but NOT used (no `-n` flag in any run command)
- **pytest-cov 7.0.0** installed; coverage not auto-configured
- All 512 tests collected flat under `tests/` — no `unit/` or `integration/` subdirs
- 1 currently failing: `test_streaming_final_render.py::test_latest_debug_sessions_cover_regression_queries` (needs live debug session files)
- 2 skipped (unrelated)

---

## 2. Testing Patterns

### FastAPI routes
- **No TestClient usage found.** Route tests (e.g. `test_ask_validation.py`) test Pydantic models directly (`AskReq(...)`) — no HTTP layer exercised.
- No async test client (`httpx.AsyncClient`) anywhere.

### LLM/model mocking
- All models mocked via `unittest.mock.MagicMock` — no real model loading in any test.
- Pattern: inline `MockLLM` class with `create_chat_completion()` stub (`test_code_review_fixes_phase1.py:8`).
- Module-level monkey-patch used: `routes.ask_streaming_handler.get_app_state = lambda: MockState()` (`test_code_review_fixes_phase1.py:77`).

### Concurrency
- `threading.Thread` + `time.sleep` used in `test_cache.py::TestRAGCacheThreadSafety::test_concurrent_puts_and_gets`.
- No `asyncio` test patterns found.

### File I/O
- No `tmp_path` or `monkeypatch` fixtures (no conftest).
- `test_rag_accuracy_phase3.py` reads real files (`system_prompt_qwen3.txt`, `system_prompt_vi_v6.txt`) from CWD — **fragile, path-dependent**.

### Vietnamese text
- Vietnamese strings used directly inline: `"Quy định về nghỉ phép?"`, `"Điều 15 quy định..."` etc.
- No dedicated Vietnamese fixture file — strings scattered across test files.
- No encoding issues in tests (no stdout print of Vietnamese).

---

## 3. Phase Coverage Map

| Phase | Target | Existing tests | Gap |
|-------|--------|---------------|-----|
| 1 — Security/auth | path traversal, kb_manager, mutation endpoints | `test_ask_validation.py` (kb path traversal: lines 75–87) | **No tests for mutation endpoint auth gates, no kb_manager path validation tests** |
| 2 — Correctness | response_validator, chunking, text_processing | `test_response_validator.py`, `test_compliance.py`, `test_quality_fixes_r3.py` | Chunking/text_processing partially covered; no token-limit boundary tests |
| 3 — Concurrency | cache, conversation_memory, app_config | `test_cache.py::TestRAGCacheThreadSafety`, `test_conversation_memory.py` | `app_config.py` concurrency not tested |
| 4 — Refactor | text_processing, rag_debugger, ask.py | `test_optimization_phase3.py` (debugger verbosity), `test_code_review_fixes_phase3.py` | ask.py route handler not tested via HTTP |
| 5 — Answer patches | golden Vietnamese legal questions | `test_optimization_phase5.py` (think-block strip), `test_rag_accuracy_phase3.py` (prompt file content) | Golden Q&A assertions are file-read checks, not end-to-end RAG assertions |

---

## 4. Hidden Dependencies / Gotchas

- **No conftest.py** — zero shared fixtures. Every test file bootstraps its own mocks. Adding conftest now is safe and additive.
- `test_rag_accuracy_phase3.py` opens `system_prompt_qwen3.txt` / `system_prompt_vi_v6.txt` relative to CWD — will fail if run from wrong directory or files deleted.
- `test_streaming_final_render.py` depends on `debug/debug_session_*.json` and `*.mhtml` artifacts — **integration-style, not unit**. Currently 1 test failing for this reason.
- `RAGConfig.reset()` must be called in `setUp`/`tearDown` for any config test — pattern established in `test_optimization_phase1.py:17–20`. Missing this causes singleton bleed between tests.
- `get_response_validator()` / `reset_response_validator()` same pattern — `test_quality_fixes_r3.py:19,31`.
- pytest-xdist available but test isolation not verified for parallel runs (no conftest fixtures, module-level monkey-patches would conflict).
- Windows UTF-8: not an issue in tests (no `sys.stdout` writes of Vietnamese). Only matters in scripts.

---

## 5. Conventions

- **File naming:** `test_X.py` (all 33 files follow this)
- **Style:** mixed — `class TestX(unittest.TestCase)` with `setUp/tearDown` AND `class TestX` (pytest-style) with `setup_method`. Function-based `test_x()` also used.
- **Imports:** lazy, inside test methods — `from core.X import Y` inside each test body. Avoids import-time side effects from singleton init.
- **Fixtures:** none centralized (no conftest). Each class uses `setup_method` or `setUp`.
- **Golden answer testing:** `assert "keyword" in content` string checks — not structural assertions. See `test_rag_accuracy_phase3.py:8–18`.
- **Singleton reset pattern:** `RAGConfig.reset()` + `reset_response_validator()` in setUp/tearDown — **must replicate for any new singleton tests**.
- **Mock injection:** module-level attribute replacement (`module.func = lambda: mock`) preferred over `@patch` decorator in some files.

---

## Unresolved Questions

1. Are there plans to add FastAPI `TestClient` route tests? Currently zero HTTP-layer coverage — all route logic tested only via Pydantic model instantiation.
2. Should `test_rag_accuracy_phase3.py` be moved to integration/ or marked `@pytest.mark.integration` to avoid CWD-dependent failures in CI?
3. Is pytest-xdist intended for future parallel runs? If so, module-level monkey-patches in `test_code_review_fixes_phase1.py:77` will break under `-n auto`.
