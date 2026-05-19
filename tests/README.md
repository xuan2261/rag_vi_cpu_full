# Tests — Conventions and Fixture Guide

Phase 00 (Test Foundation) established the shared infrastructure consumed
by Phases 01–05. Read this once; refer back when adding tests or
singletons.

## Layout

```
tests/
├── conftest.py                        Project-level fixtures + singleton registry
├── _helpers.py                        Reusable assertion helpers
├── _fixtures/
│   ├── vietnamese_queries.py          Common Vietnamese test queries by intent
│   ├── attack_payloads.py             Adversarial inputs (path traversal, XSS, etc.)
│   └── sample_documents.py            Vietnamese sample legal docs
├── _data/
│   ├── module_size_exemptions.txt     Phase 04 allowlist (shrinks per PR)
│   └── branch_coverage_baseline.json  Pre-refactor coverage snapshot
├── test_conftest_fixtures.py          Self-test for fixtures
├── test_singleton_inventory.py        CC7/H8: ALL singletons reset between tests
├── test_app_factory_test_mode.py      CC6/H7: middleware stack parity
├── test_backward_compat_auto.py       M2/C5: AST-scan import compat
└── (existing test_*.py files)
```

## Conventions

- Class style preferred: `class TestX: def test_y(self, fixture): ...`.
  Keep one class per file when it improves grouping; not mandatory.
- Naming: `test_<module_name>.py`, `Test<ClassName>`, `test_<behavior_description>`.
- Imports: import the system-under-test from `core.*` / `routes.*`. The
  AST scan in `test_backward_compat_auto.py` will fail Phase 04 if a
  refactor breaks any of these imports without a re-export shim.
- Module-level monkey-patches break pytest-xdist. Use the `monkeypatch`
  fixture or `with mock.patch(...)`. Run `pytest -n4` before merging.

## Fixtures (most-used first)

| Fixture | Scope | Purpose |
|---------|-------|---------|
| `client` | function | FastAPI TestClient (no auth header) |
| `auth_client` | function | TestClient with `Authorization: Bearer <admin_token>` |
| `admin_token` | session | One token per session, reused across tests |
| `tmp_db_path` | function | Isolated SQLite DB path (Phase 03) |
| `mock_llm` | function | Lightweight LLM stub returning a canned Vietnamese response |
| `mock_embedding` | function | Hash-based, distinct unit-norm 768-dim vector per text |
| `mock_reranker` | function | Distinct deterministic score per `(query, passage)` pair |
| `reset_singletons` | function (autouse) | Resets all registered singletons between tests |
| `sample_kb` | function | tmp dir with 3 Vietnamese documents |

`mock_embedding` is hash-based on purpose: a constant vector causes FAISS
to return insertion-order indices, which made golden retrieval tests
false-pass. Vectors are deterministic, so golden snapshots stay stable.

## Adding a new singleton (CRITICAL)

If you introduce a new singleton in `core/*.py` or `routes/*.py`:

1. Add `(module_name, class_name_or_None, attr_name)` to
   `SINGLETON_RESET_REGISTRY` in `tests/conftest.py`.
2. `tests/test_singleton_inventory.py::test_no_undocumented_singletons`
   AST-scans those directories for new patterns — failing CI if you
   forget. Drift is caught at PR-time.

## Adding a new fixture

1. Define it in `tests/conftest.py`.
2. Add a self-test in `tests/test_conftest_fixtures.py` so the fixture
   contract is verified in isolation.

## test_mode contract (CC6/H7)

`create_app(test_mode=True)` MUST behave identically to
`test_mode=False` for ALL security-critical layers. Allowed differences:

- Optional `StaticFiles` mounts (`/static`, `/debug-files`) MAY be
  skipped if the directories are missing.
- Lazy model loading MAY be deferred (we use `mock_llm` instead).

Forbidden differences (each enforced by
`tests/test_app_factory_test_mode.py`):

- Skipping middleware
- Skipping exception handlers
- Skipping any router

## Markers

| Marker | Meaning |
|--------|---------|
| `slow` | Tests > 1s (skipped in fast CI: `-m "not slow"`) |
| `integration` | Requires real models / external services |
| `multiprocess` | Spawns multiple processes (Phase 03) |
| `security` | Security-focused tests |
| `windows_only` | Windows filesystem-specific tests |

Skip with: `pytest tests/ -m "not slow and not integration"`.

## Concurrency tests

For cross-worker tests, use `multiprocessing.Process`, not
`threading.Thread`. SQLite WAL behavior differs between threads
(shared connection) and processes (separate connections). Phase 03
ships dedicated multi-process fixtures; reuse those.

## Module-size exemptions

`tests/_data/module_size_exemptions.txt` lists files that exceed 250 LOC.
Each Phase 04 PR must remove one line as it splits the corresponding
module. The Phase 04 gate (`tests/test_module_size_limits.py`) reads
this file and:

1. Allowlisted files MAY exceed 250 LOC.
2. Files NOT in the allowlist MUST be ≤ 250 LOC.
3. Files in the allowlist that NOW comply MUST be removed from the list
   (drift detection — stale exemptions break CI).
4. Final state at end of Phase 04: empty list.

## Branch coverage baseline

Capture before Phase 04 begins:

```
pytest tests/ --cov=core --cov=routes --cov-branch \
    --cov-report=json:tests/_data/branch_coverage_baseline.json \
    -m "not slow and not integration"
git add tests/_data/branch_coverage_baseline.json
git commit -m "test: capture pre-refactor branch coverage baseline"
```

Phase 04's `tests/test_coverage_no_regression.py` reads this file and
fails the run if any module's branch coverage drops below baseline.
