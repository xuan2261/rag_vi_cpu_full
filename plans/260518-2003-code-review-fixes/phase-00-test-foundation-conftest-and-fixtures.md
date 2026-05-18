---
phase: 0
title: "Test Foundation (conftest + TestClient + mocks)"
status: pending
priority: P1
effort: "4-5 days"
dependencies: []
revised: 2026-05-18
revisions:
  - "+1-2 days: hash-based mock_embedding (CC2/H1-refac), full singleton inventory (CC7/H8-refac), test_mode contract spec (CC6/H7-refac), exemptions allowlist (H4-refac), branch coverage baseline (C1/C2-refac), auto-gen compat test (M2/C5-refac)"
---

# Phase 00: Test Foundation

## Overview

Tạo TDD foundation cho 5 phases sau. Researcher report tìm thấy: 33 test files, 512 tests, NHƯNG **không có conftest.py, không có FastAPI TestClient ở đâu cả** → HTTP layer là blind spot. Phase này phải xong trước khi Phase 01 viết bất kỳ test nào.

**Red-team revisions (2026-05-18):** Phase 00 hiện carry 6 cross-phase contracts mà các phase sau dựa vào:
1. **mock_embedding phải distinct vectors** — Phase 04 golden tests dựa vào differential FAISS retrieval
2. **Full singleton reset** — Phase 04 golden tests + Phase 03 cross-worker tests đều rely on isolated state
3. **test_mode contract** — Phase 01 auth tests không được pass for the wrong reason
4. **Module size exemptions allowlist** — Phase 04 không thể merge từng PR nếu Day-1 test fails
5. **Branch coverage baseline** — Phase 04 cần `before` snapshot để gate `after`
6. **Auto-gen compat test** — Phase 04 backward-compat surface incomplete (~30 imports vs 7 listed)

## Requirements

### Functional
- conftest.py cấp project với fixtures shared cho tất cả phases
- FastAPI TestClient fixture sẵn sàng cho Phase 01 auth/path-traversal tests
- Mock fixtures cho LLM/embedding/reranker (không load real models trong tests)
- **mock_embedding produces distinct, deterministic vectors per input text** (hash-based)
- Singleton reset autouse fixture covering ALL 10+ singletons in codebase
- pytest config standardized (markers, asyncio mode, filterwarnings)
- pytest-xdist safe (tránh module-level monkey-patches)
- Module size exemptions allowlist (file-based, shrinks per PR)
- Pre-refactor branch coverage baseline captured + tracked

### Non-functional
- Test runtime hiện tại ~3s; Phase 00 không được tăng quá 5s
- Fixtures lazy-loaded (không load model trừ khi test cần)
- Tài liệu hoá conventions trong tests/README.md
- `test_mode=True` MUST NOT skip security middleware (drift-proof contract)

## Architecture

```
tests/
├── conftest.py              # Project-level fixtures (TestClient, mocks, reset)
├── _helpers.py              # Reusable assertion helpers
├── _fixtures/
│   ├── vietnamese_queries.py    # Common Vietnamese test queries
│   ├── attack_payloads.py       # Path-traversal/injection inputs
│   └── sample_documents.py      # Sample legal docs cho indexing tests
├── _data/
│   ├── module_size_exemptions.txt  # File-based allowlist (Phase 04)
│   └── branch_coverage_baseline.json  # Pre-refactor snapshot (Phase 04)
├── README.md                # Test conventions: pytest class style, naming, when to use what fixture
├── test_conftest_fixtures.py  # Self-test for fixtures
├── test_singleton_inventory.py  # Verify reset_singletons covers all
├── test_app_factory_test_mode.py  # Verify test_mode contract
└── (existing test_*.py files)
```

Fixtures hierarchy (most-used first):

| Fixture | Scope | Use |
|---------|-------|-----|
| `client` | function | FastAPI TestClient (no auth) |
| `auth_client` | function | TestClient + Authorization Bearer header |
| `admin_token` | session | Generated once, reused, set via monkeypatch.setenv |
| `tmp_db_path` | function | Isolated SQLite DB path (Phase 03 tests) |
| `mock_llm` | function | Lightweight LLM stub returning canned responses |
| `mock_embedding` | function | **Hash-based stub returning distinct 768-dim vectors per text** |
| `mock_reranker` | function | Reranker stub returning **distinct deterministic scores** per (query, passage) |
| `reset_singletons` | function (autouse) | Reset ALL 10+ singletons between tests |
| `sample_kb` | function | tmp KB folder với 3 Vietnamese documents indexed using mock_embedding |
| `vietnamese_query` (parametrize) | function | Common test queries (legal, factual, ambiguous) |
| `attack_payloads` (parametrize) | function | path-traversal, prompt injection, log injection inputs |

## test_mode Contract (NEW — closes CC6/H7-refac)

`create_app(test_mode=True)` MUST behave identically to `test_mode=False` for ALL security-critical layers. Specifically:

| Layer | test_mode=False | test_mode=True | Drift risk if violated |
|-------|----------------|----------------|------------------------|
| Auth middleware | Registered | **MUST register** | Phase 01 tests pass without auth |
| Request validation | Registered | **MUST register** | Pydantic max_length bypass |
| Error handlers | Registered | **MUST register** | Stack trace leak tests false-pass |
| Response middleware | Registered | **MUST register** | CORS tests false-pass |
| StaticFiles mount `/static/*` | Mounted | **OPTIONAL** (skippable) | None — read-only |
| StaticFiles mount `/debug-files/*` | Mounted | **OPTIONAL** (skippable) | None — being removed in Phase 01 |
| Lazy model loading | Eager | **OPTIONAL** (skippable) | None — tests use mock_llm |
| `data/`, `index/` filesystem init | Created | **MUST use tmp dirs** | None — isolation |

Self-test `tests/test_app_factory_test_mode.py` enforces:
```python
def test_middleware_stack_identical_between_modes():
    prod_app = create_app(test_mode=False)
    test_app = create_app(test_mode=True)
    prod_middleware = [type(m).__name__ for m in prod_app.user_middleware]
    test_middleware = [type(m).__name__ for m in test_app.user_middleware]
    assert prod_middleware == test_middleware

def test_route_count_identical_between_modes():
    # Mountable static-files routes are the only allowed difference
    ...

def test_exception_handlers_identical_between_modes():
    ...
```

## Singleton Inventory (NEW — closes CC7/H8-refac)

Enumerate ALL singletons; each gets explicit `.reset()` classmethod or module-level reset helper. `reset_singletons` autouse calls all of them.

| # | Singleton | File | Reset method |
|---|-----------|------|--------------|
| 1 | `RAGConfig._instance` | `core/config_values.py` | `RAGConfig.reset()` |
| 2 | `RAGContext._instance` | `core/rag_context.py` | `RAGContext.reset()` (NEW) |
| 3 | `AppConfigManager._instance` | `core/app_config.py` | `AppConfigManager.reset()` (NEW) |
| 4 | `_kb_manager_instance` | `core/kb_manager.py:get_kb_manager()` | `core.kb_manager._kb_manager_instance = None` |
| 5 | `_conversation_manager` | `core/conversation_memory.py:get_conversation_manager()` | `_conversation_manager = None` |
| 6 | `_intent_classifier` | `core/intent_classifier.py:get_intent_classifier()` | `_intent_classifier = None` |
| 7 | `_prompt_manager` | `core/prompt_manager.py:get_prompt_manager()` | `_prompt_manager = None` |
| 8 | `AppState._instance` | `routes/state.py:get_app_state()` | `AppState.reset()` (NEW) |
| 9 | `rag_debugger` (module-level eager) | `core/rag_debugger.py` | `rag_debugger.clear()` (clears active_sessions) |
| 10 | `_cache` | `core/cache.py:get_cache()` | `_cache = None` |
| 11 | `_model_performance_tracker` | `core/model_performance_tracker.py` | `_model_performance_tracker = None` |
| 12 | `_rag_logger_instances` (Phase 03 keyed) | `core/rag_logger.py` | `_rag_logger_instances.clear()` |

Self-test `tests/test_singleton_inventory.py`:
```python
def test_all_singletons_reset_after_fixture(reset_singletons):
    """After reset_singletons fixture runs teardown, every singleton's _instance is None or default."""
    # Walk module-level globals + classmethod _instance
    # If a new singleton is added without reset hook, this test fails CI.
```

If a developer adds a new singleton in Phase 02-05, they MUST add it to the inventory + reset chain. Self-test catches drift.

## mock_embedding Contract (NEW — closes CC2/H1-refac/M1)

**Old (broken):** `[0.1] * 768` for all inputs → FAISS L2 returns insertion order.

**New:** Hash-based deterministic distinct vectors:
```python
import hashlib
import numpy as np

def hash_embed(text: str, dim: int = 768) -> list[float]:
    """Deterministic distinct unit vector per text. SHA256 → bytes → float32."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    # Tile digest to dim*4 bytes (digest is 32 bytes, need ~3072 bytes for 768 floats)
    tile_count = (dim * 4 + len(digest) - 1) // len(digest)
    raw = (digest * tile_count)[:dim * 4]
    arr = np.frombuffer(raw, dtype=np.uint32).astype(np.float32)
    arr = arr / np.float32(2**32)  # Normalize to [0, 1]
    arr = arr - arr.mean()  # Center
    norm = np.linalg.norm(arr)
    return (arr / norm).tolist() if norm > 0 else arr.tolist()
```

Properties:
- Same text → same vector (deterministic, golden snapshot stable)
- Different text → different vector (FAISS retrieval differentiates)
- Unit-norm (cosine similarity well-defined)
- 768-dim (matches BGE-m3, project default)

Self-test in `test_conftest_fixtures.py`:
```python
def test_mock_embedding_distinct_per_text(mock_embedding):
    v1 = mock_embedding.encode("query A")
    v2 = mock_embedding.encode("query B")
    assert not np.allclose(v1, v2)

def test_mock_embedding_deterministic(mock_embedding):
    v1 = mock_embedding.encode("same text")
    v2 = mock_embedding.encode("same text")
    assert np.allclose(v1, v2)
```

`mock_reranker` follows same pattern: distinct score per (query, passage) pair via `hash((query, passage)) % 1000 / 1000`.

## Module Size Exemptions Allowlist (NEW — closes H4-refac)

`tests/_data/module_size_exemptions.txt` (one path per line, with `# justification` after `#`):
```
# These files exceed 250 LOC. Each Phase 04 PR removes one line as it splits the file.
# Remove last line when Phase 04 complete.
core/text_processing.py        # 1057 — Phase 04 Sprint 1
core/rag_debugger.py            # 707  — Phase 04 Sprint 1
routes/ask.py                   # 888  — Phase 04 Sprint 2
core/kb_manager.py              # 597  — Phase 04 Sprint 2
core/context.py                 # 576  — Phase 04 Sprint 2
core/response_validator.py      # 430  — Phase 04 Sprint 2 (added per CC1)
```

Phase 04's `tests/test_module_size_limits.py` reads this file and:
1. Files in allowlist may exceed 250 LOC (no failure)
2. Files NOT in allowlist must be ≤250 LOC (fail if exceeded)
3. Files in allowlist that NOW comply (≤250 LOC) → fail with "stale exemption: remove from allowlist" (drift detection)
4. Final state: allowlist empty (all phases complete)

Each Phase 04 PR diff includes both `core/X.py` split AND removal of corresponding line from exemptions. Atomic commit.

## Branch Coverage Baseline (NEW — closes C1/C2-refac)

Before Phase 04 begins, capture pre-refactor branch coverage:

```bash
pytest tests/ --cov=core --cov=routes --cov-branch --cov-report=json:tests/_data/branch_coverage_baseline.json
```

Add `tests/test_coverage_no_regression.py` (Phase 04 gate):
```python
def test_branch_coverage_not_below_baseline():
    import json
    baseline = json.loads(Path("tests/_data/branch_coverage_baseline.json").read_text())
    current = run_coverage()
    for fn_id, baseline_branch_pct in baseline["files"].items():
        current_branch_pct = current["files"].get(fn_id, 0)
        assert current_branch_pct >= baseline_branch_pct - 0.01, \
            f"Branch coverage regression in {fn_id}: {baseline_branch_pct:.2%} → {current_branch_pct:.2%}"
```

Optional (R&D budget allowing): mutation testing baseline via `mutmut run --paths-to-mutate=core/text_processing.py` and store kill-rate. Phase 04 acceptance gate ≥ baseline kill-rate.

## Auto-generated Compat Test (NEW — closes M2/C5-refac)

Phase 04's hand-written `tests/test_backward_compat_imports.py` lists ~7 imports. But scan of existing tests reveals 30+ imports from `core.text_processing` alone (including private symbols like `_get_topic_key`, `_normalize_placeholder_citations`).

Generate compat test from actual usage:
```python
# tests/conftest.py — fixture run once before Phase 04 starts
@pytest.fixture(scope="session", autouse=False)
def regenerate_compat_test():
    """Run manually before Phase 04: scrape `from core.X import Y` from tests/, generate test."""
    ...
```

Or simpler: add a self-test that *imports the union of all symbols ever imported in tests/* by parsing `tests/test_*.py` AST:
```python
# tests/test_backward_compat_auto.py
import ast
from pathlib import Path

def collect_imports_from_tests():
    """Scan tests/test_*.py for `from core.X import Y` — return {module: {symbols}}."""
    imports = {}
    for f in Path("tests").glob("test_*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("core."):
                imports.setdefault(node.module, set()).update(a.name for a in node.names)
    return imports

def test_all_test_imports_resolve():
    """Every symbol imported by any test file must still be importable post-refactor."""
    for module, symbols in collect_imports_from_tests().items():
        mod = __import__(module, fromlist=list(symbols))
        for sym in symbols:
            assert hasattr(mod, sym), f"{module}.{sym} no longer importable (broken by refactor?)"
```

This test fails the moment Phase 04 splits a module without re-exporting a symbol that any test imported. No manual list maintenance.

## Related Code Files

### Create

- `tests/conftest.py` — project-level fixtures
- `tests/_helpers.py` — assertion helpers (assert_endpoint_requires_auth, etc.)
- `tests/_fixtures/__init__.py`
- `tests/_fixtures/vietnamese_queries.py` — common Vietnamese test queries
- `tests/_fixtures/attack_payloads.py` — security test inputs
- `tests/_fixtures/sample_documents.py` — sample legal docs
- `tests/_data/module_size_exemptions.txt` — Phase 04 allowlist
- `tests/_data/branch_coverage_baseline.json` — pre-refactor snapshot
- `tests/README.md` — test conventions
- `tests/test_conftest_fixtures.py` — self-test cho fixtures
- `tests/test_singleton_inventory.py` — verify reset coverage
- `tests/test_app_factory_test_mode.py` — verify test_mode contract
- `tests/test_backward_compat_auto.py` — AST-scan auto-compat

### Modify

- `pyproject.toml` hoặc tạo `pytest.ini` — add markers, asyncio_mode, filterwarnings
- `core/app_factory.py` — refactor signature to `create_app(test_mode=False, static_dir=None, debug_dir=None)` with explicit contract enforced
- `core/config_values.py` — add `RAGConfig.reset()` classmethod (if missing)
- `core/rag_context.py` — add `RAGContext.reset()` classmethod
- `core/app_config.py` — add `AppConfigManager.reset()` classmethod
- `routes/state.py` — add `AppState.reset()` classmethod
- `tests/test_rag_accuracy_phase3.py` — `@pytest.mark.slow` + skip-if-no-artifacts
- `tests/test_code_review_fixes_phase1.py` (và tương tự) — convert module-level monkey-patches sang pytest fixtures (pytest-xdist safe)

### Delete

- (none — additive phase)

## Implementation Steps (TDD-first)

### TDD Step 1: Self-tests for fixtures
File: `tests/test_conftest_fixtures.py`

```python
import numpy as np
import pytest

class TestConftestFixtures:
    def test_client_returns_testclient(self, client):
        assert hasattr(client, "get") and hasattr(client, "post")

    def test_auth_client_has_authorization_header(self, auth_client):
        assert auth_client.headers.get("Authorization", "").startswith("Bearer ")

    def test_admin_token_is_stable_across_session(self, admin_token):
        assert isinstance(admin_token, str) and len(admin_token) >= 32

    def test_tmp_db_path_is_isolated(self, tmp_db_path):
        assert tmp_db_path.parent.exists()

    def test_mock_llm_returns_canned_response(self, mock_llm):
        result = mock_llm("test prompt")
        assert isinstance(result, str) and len(result) > 0

    # NEW — closes CC2/H1-refac
    def test_mock_embedding_distinct_per_text(self, mock_embedding):
        v1 = np.array(mock_embedding.encode("query A"))
        v2 = np.array(mock_embedding.encode("query B"))
        assert not np.allclose(v1, v2), "mock_embedding must produce distinct vectors per text"

    def test_mock_embedding_deterministic(self, mock_embedding):
        v1 = mock_embedding.encode("same text")
        v2 = mock_embedding.encode("same text")
        assert np.allclose(v1, v2), "mock_embedding must be deterministic"

    def test_mock_embedding_unit_norm(self, mock_embedding):
        v = np.array(mock_embedding.encode("test"))
        assert abs(np.linalg.norm(v) - 1.0) < 1e-5

    def test_mock_embedding_correct_dim(self, mock_embedding):
        assert len(mock_embedding.encode("test")) == 768

    def test_mock_reranker_distinct_per_pair(self, mock_reranker):
        s1 = mock_reranker.score("q1", "passage A")
        s2 = mock_reranker.score("q1", "passage B")
        assert s1 != s2

    def test_sample_kb_has_three_documents(self, sample_kb):
        assert sample_kb.exists()
        assert len(list(sample_kb.glob("*.txt"))) >= 3
```

### TDD Step 2: Singleton inventory self-test
File: `tests/test_singleton_inventory.py` (closes CC7/H8-refac)

```python
import importlib
import pytest

SINGLETON_REGISTRY = [
    ("core.config_values", "RAGConfig", "_instance"),
    ("core.rag_context", "RAGContext", "_instance"),
    ("core.app_config", "AppConfigManager", "_instance"),
    ("routes.state", "AppState", "_instance"),
    ("core.kb_manager", None, "_kb_manager_instance"),
    ("core.conversation_memory", None, "_conversation_manager"),
    ("core.intent_classifier", None, "_intent_classifier"),
    ("core.prompt_manager", None, "_prompt_manager"),
    ("core.cache", None, "_cache"),
    ("core.model_performance_tracker", None, "_tracker"),
    # rag_debugger is eager-instantiated module-level — reset via .clear() not None
]

class TestSingletonInventory:
    @pytest.mark.parametrize("module_name, class_name, attr_name", SINGLETON_REGISTRY)
    def test_singleton_reset_exists(self, module_name, class_name, attr_name, reset_singletons):
        mod = importlib.import_module(module_name)
        target = getattr(mod, class_name) if class_name else mod
        # After fixture, attr should be None or default
        actual = getattr(target, attr_name, "MISSING")
        assert actual is None, f"{module_name}.{class_name or ''}.{attr_name} = {actual}, expected None after reset"

    def test_no_undocumented_singletons(self):
        """Drift check: scan core/*.py for `_instance` class vars or `_<name> = None` module-level globals.
        Every match must appear in SINGLETON_REGISTRY."""
        # AST scan finds candidates → cross-check against registry
        ...
```

### TDD Step 3: test_mode contract self-test
File: `tests/test_app_factory_test_mode.py` (closes CC6/H7-refac)

```python
class TestAppFactoryTestMode:
    def test_middleware_stack_identical(self):
        from core.app_factory import create_app
        prod_mw = [type(m).__name__ for m in create_app(test_mode=False).user_middleware]
        test_mw = [type(m).__name__ for m in create_app(test_mode=True).user_middleware]
        assert prod_mw == test_mw, f"test_mode skips middleware: prod={prod_mw}, test={test_mw}"

    def test_exception_handlers_identical(self):
        from core.app_factory import create_app
        prod_handlers = set(create_app(test_mode=False).exception_handlers.keys())
        test_handlers = set(create_app(test_mode=True).exception_handlers.keys())
        assert prod_handlers == test_handlers

    def test_only_static_mounts_differ(self):
        """Allowed difference: /static/* and /debug-files/* mounts may be skipped in test_mode."""
        from core.app_factory import create_app
        prod_routes = {r.path for r in create_app(test_mode=False).routes}
        test_routes = {r.path for r in create_app(test_mode=True).routes}
        diff = prod_routes - test_routes
        allowed_static = {"/static", "/debug-files"}
        unexpected = diff - allowed_static
        assert not unexpected, f"test_mode skips non-static routes: {unexpected}"
```

### TDD Step 4: Auto-compat test
File: `tests/test_backward_compat_auto.py` (closes M2/C5-refac)

(Implementation as shown in Architecture above)

### Step 5: Implement conftest.py

```python
# tests/conftest.py
import os
import secrets
import hashlib
import importlib
import pytest
import numpy as np
from pathlib import Path
from fastapi.testclient import TestClient

@pytest.fixture(scope="session")
def admin_token():
    return secrets.token_urlsafe(48)  # ≥32 chars after base64 encoding

@pytest.fixture(autouse=True)
def reset_singletons():
    yield
    # Teardown: reset ALL singletons per inventory
    SINGLETON_REGISTRY = [
        ("core.config_values", "RAGConfig", "_instance"),
        ("core.rag_context", "RAGContext", "_instance"),
        ("core.app_config", "AppConfigManager", "_instance"),
        ("routes.state", "AppState", "_instance"),
        ("core.kb_manager", None, "_kb_manager_instance"),
        ("core.conversation_memory", None, "_conversation_manager"),
        ("core.intent_classifier", None, "_intent_classifier"),
        ("core.prompt_manager", None, "_prompt_manager"),
        ("core.cache", None, "_cache"),
        ("core.model_performance_tracker", None, "_tracker"),
    ]
    for module_name, class_name, attr_name in SINGLETON_REGISTRY:
        try:
            mod = importlib.import_module(module_name)
            target = getattr(mod, class_name) if class_name else mod
            if hasattr(target, "reset") and callable(getattr(target, "reset")):
                target.reset()
            else:
                setattr(target, attr_name, None)
        except (ImportError, AttributeError):
            pass  # Module not yet loaded — nothing to reset
    # Special case: rag_debugger eager singleton — clear in-memory sessions
    try:
        from core.rag_debugger import rag_debugger
        rag_debugger.clear()
    except (ImportError, AttributeError):
        pass

@pytest.fixture
def client(admin_token, monkeypatch, tmp_path):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    from core.app_factory import create_app
    app = create_app(test_mode=True)
    return TestClient(app)

@pytest.fixture
def auth_client(client, admin_token):
    client.headers.update({"Authorization": f"Bearer {admin_token}"})
    return client

@pytest.fixture
def tmp_db_path(tmp_path):
    return tmp_path / "test_shared_state.db"

@pytest.fixture
def mock_llm(monkeypatch):
    def fake_llm(prompt, **kw):
        return "Đây là câu trả lời mẫu cho test [1]."
    return fake_llm

class _HashEmbedder:
    """Hash-based deterministic distinct embedder for tests."""
    def __init__(self, dim: int = 768):
        self.dim = dim
    def encode(self, text):
        if isinstance(text, list):
            return [self._encode_one(t) for t in text]
        return self._encode_one(text)
    def _encode_one(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        tile_count = (self.dim * 4 + len(digest) - 1) // len(digest)
        raw = (digest * tile_count)[:self.dim * 4]
        arr = np.frombuffer(raw, dtype=np.uint32).astype(np.float32) / np.float32(2**32)
        arr = arr - arr.mean()
        norm = np.linalg.norm(arr)
        return (arr / norm).tolist() if norm > 0 else arr.tolist()

@pytest.fixture
def mock_embedding():
    return _HashEmbedder(dim=768)

class _HashReranker:
    def score(self, query: str, passage: str) -> float:
        h = hashlib.sha256(f"{query}||{passage}".encode("utf-8")).digest()
        return int.from_bytes(h[:4], "big") / (2**32)
    def rerank(self, query, passages):
        return [(p, self.score(query, p)) for p in passages]

@pytest.fixture
def mock_reranker():
    return _HashReranker()

@pytest.fixture
def sample_kb(tmp_path, mock_embedding):
    """3 Vietnamese documents indexed with mock_embedding (distinct vectors)."""
    kb_dir = tmp_path / "kb_default"
    kb_dir.mkdir()
    docs = {
        "doc_1.txt": "Điều 9.3a quy định điều kiện tham dự thi học phần.",
        "doc_2.txt": "Trưởng khoa quản lý chuyên môn của khoa.",
        "doc_3.txt": "Giảng viên mới phải tập sự 12 tháng.",
    }
    for name, content in docs.items():
        (kb_dir / name).write_text(content, encoding="utf-8")
    # Phase 03 fixtures may build FAISS index here using mock_embedding
    return kb_dir
```

### Step 6: Implement _helpers.py + _fixtures/

```python
# tests/_helpers.py
def assert_endpoint_requires_auth(client, method, path, **kwargs):
    """Assert endpoint returns 401 (NOT 422 — body validation must NOT short-circuit auth)."""
    response = client.request(method, path, **kwargs)
    assert response.status_code == 401, \
        f"{method} {path} returned {response.status_code}, expected 401 " \
        f"(403 means auth ran but rejected; 422 means body validated before auth — both wrong)"

def make_admin_headers(token):
    return {"Authorization": f"Bearer {token}"}

def wait_for_condition(fn, timeout=5.0, interval=0.1):
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        if fn(): return True
        time.sleep(interval)
    return False
```

(`_fixtures/vietnamese_queries.py`, `_fixtures/attack_payloads.py` as before — additional Windows payloads added in Phase 01)

### Step 7: pytest config

```ini
# pytest.ini
[pytest]
markers =
    slow: tests > 1s (skip in fast CI)
    integration: tests requiring real models (skip by default)
    multiprocess: tests spawning multiple processes (Phase 03)
    security: security-focused tests
    windows_only: Windows FS-specific tests
asyncio_mode = auto
filterwarnings =
    ignore::DeprecationWarning:pkg_resources
testpaths = tests
```

### Step 8: Document conventions

`tests/README.md` covers:
- Pytest class style: `class TestX: def test_y(self, fixture):`
- Naming: `test_<module_name>.py`, `Test<ClassName>`, `test_<behavior_description>`
- When to use what fixture (table from Architecture)
- Adding new fixtures: add to conftest.py, add self-test in `test_conftest_fixtures.py`
- Adding new singleton: ALSO add to SINGLETON_REGISTRY in conftest + test_singleton_inventory
- Concurrency tests: use `multiprocessing.Process`, never `threading.Thread` for cross-worker tests
- Module size exemptions: each Phase 04 PR removes one line from `_data/module_size_exemptions.txt`
- test_mode contract: NEVER skip middleware/handlers — only skip optional StaticFiles mounts

### Step 9: Capture branch coverage baseline

Run before Phase 04 begins (operator manual step):
```bash
pytest tests/ --cov=core --cov=routes --cov-branch --cov-report=json:tests/_data/branch_coverage_baseline.json -m "not slow and not integration"
git add tests/_data/branch_coverage_baseline.json
git commit -m "test: capture pre-refactor branch coverage baseline"
```

## Success Criteria

- [ ] `pytest tests/test_conftest_fixtures.py -v` passes (all fixture self-tests)
- [ ] `pytest tests/test_singleton_inventory.py -v` passes (all singletons reset)
- [ ] `pytest tests/test_app_factory_test_mode.py -v` passes (test_mode contract)
- [ ] `pytest tests/test_backward_compat_auto.py -v` passes (AST scan compat)
- [ ] `pytest tests/ -v -m "not slow and not integration"` passes < 10s
- [ ] `pytest tests/ -n4` (xdist parallel) passes — no module-level monkey-patch breakage
- [ ] `tests/conftest.py` exists with all fixtures listed in Architecture
- [ ] `tests/_helpers.py`, `tests/_fixtures/__init__.py`, `tests/_data/` exist
- [ ] `tests/_data/module_size_exemptions.txt` lists 6 oversized files (text_processing, rag_debugger, ask, kb_manager, context, response_validator)
- [ ] `tests/_data/branch_coverage_baseline.json` captured
- [ ] `tests/README.md` documents conventions including singleton inventory + test_mode contract
- [ ] Existing 512 tests still pass after migration
- [ ] `mock_embedding` produces distinct unit-norm vectors per text (verified by self-test)
- [ ] `create_app(test_mode=True)` registers identical middleware stack to `test_mode=False`

## Risk Assessment

- **Risk:** Mock LLM/embedding fixtures don't behave like real ones → tests pass but production fails
  - **Mitigation:** Cover both unit (mock) and integration (real model) modes via `@pytest.mark.integration`. CI runs unit; manual smoke test runs integration. **Phase 04 Sprint 2 ask-endpoint golden test MUST run integration tier with real BGE reranker** (closes H1-refac).
- **Risk:** `reset_singletons` autouse breaks tests that depend on configured state across multiple test methods
  - **Mitigation:** Document opt-out via `@pytest.fixture(autouse=False)` override; review existing tests for state leak assumptions before merge
- **Risk:** TestClient with `create_app(test_mode=True)` requires factory function refactor in `core/app_factory.py`
  - **Mitigation:** test_mode contract spec (Architecture section) is strict: ONLY skip optional StaticFiles mounts and lazy model loading. `test_app_factory_test_mode.py` enforces drift.
- **Risk (NEW):** SINGLETON_REGISTRY drifts as new singletons added in Phase 02-05
  - **Mitigation:** `test_singleton_inventory.py::test_no_undocumented_singletons` AST-scans `core/*.py` for `_instance` class vars and `_<name> = None` module globals; fails CI if registry missing entry.
- **Risk (NEW):** `mock_embedding` hash output deterministic but cosine similarity meaningless (random projection)
  - **Mitigation:** Acceptable for golden tests (we want stable distinct vectors, not semantic similarity). Real semantic tests use `@pytest.mark.integration` with BGE-m3.
- **Risk (NEW):** Branch coverage baseline becomes stale before Phase 04 starts (Phase 01-03 add new code)
  - **Mitigation:** Re-capture baseline immediately before Phase 04 Sprint 1 starts. Coverage baseline scoped per-phase, not global.

## Next Steps

After Phase 00 merges:
- Phase 05 Sprint 1 builds acceptance tests (per CC5 swap — comes BEFORE Phase 04 Sprint 1)
- Phase 01 (Security) writes endpoint tests using `client` and `auth_client` fixtures
- Phase 02 reuses `mock_llm` + adds prompt-injection extended tests
- Phase 03 builds on `tmp_db_path` + multiprocess fixtures
- Phase 04 reads `tests/_data/module_size_exemptions.txt` + `branch_coverage_baseline.json`
