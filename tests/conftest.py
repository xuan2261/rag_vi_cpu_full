"""Project-level pytest fixtures (Phase 00 — Test Foundation).

Closes:
  CC2/H1-refac — hash-based mock_embedding (distinct unit-norm 768-dim vectors)
  CC6/H7-refac — test_mode contract: middleware stack identical
  CC7/H8-refac — full singleton reset across core/ and routes/
  C5-refac     — test fixtures shared instead of copy-pasted

Conventions documented in tests/README.md.
"""
import hashlib
import importlib
import secrets
from pathlib import Path
from typing import Any, List, Optional, Tuple

import numpy as np
try:  # Load the real module first so per-file ``setdefault("faiss", mock)`` stubs stay no-ops.
    import faiss  # noqa: F401
except ImportError:
    pass
import pytest


# Singleton reset registry — single source of truth.
# Tuple shape: (module_name, class_name_or_None, attr_name)
#   class_name set    => attribute lives on the class (e.g., RAGConfig._instance)
#   class_name None   => attribute is a module-level global
#
# tests/test_singleton_inventory.py imports this list to verify drift.
SINGLETON_RESET_REGISTRY: List[Tuple[str, Optional[str], str]] = [
    # Class-level singletons
    ("core.config_values", "RAGConfig", "_instance"),
    ("core.rag_context", "RAGContext", "_instance"),
    ("routes.state", "AppState", "_instance"),
    # core/ module-level globals
    ("core.config_values", None, "_config"),
    ("core.kb_manager", None, "kb_manager"),
    ("core.conversation_memory", None, "_conversation_manager"),
    ("core.intent_classifier", None, "_classifier"),
    ("core.intent_classifier", None, "_classifier_config_path"),
    ("core.prompt_manager", None, "_prompt_manager"),
    ("core.cache", None, "_cache_instance"),
    ("core.cache", None, "_embedding_cache"),
    ("core.cache", None, "_rerank_cache"),
    ("core.validation.response_validator_core", None, "_validator"),
    ("core.kb_router", None, "_router_instance"),
    ("core.chitchat_gate", None, "_chitchat_gate"),
    ("core.session_kb_state", None, "_session_kb_store"),
    ("core.model_initializer", None, "_llm_cache"),
    ("core.model_initializer", None, "_emb_cache"),
    ("core.model_initializer", None, "_reranker_cache"),
    # core.app_config & routes.state legacy module globals
    ("core.app_config", None, "app_config_manager"),
    ("routes.state", None, "_app_state"),
    # routes/ module-level globals
    ("routes.api_v1", None, "_app_state_getter"),
    ("routes.api_v1", None, "_kb_manager"),
    ("routes.api_v1", None, "_data_dir"),
    ("routes.api_v1", None, "_index_dir"),
    ("routes.models", None, "_current_llm_path"),
    ("routes.models", None, "_current_emb_path"),
    ("routes.system", None, "_llm_cache"),
    ("routes.system", None, "_emb_cache"),
    ("core.sse_concurrency", None, "_capacity"),
    ("core.sse_concurrency", None, "_per_client_cap"),
    ("core.sse_concurrency", None, "_max_tokens"),
    ("routes.analytics", None, "_analytics_buffer"),
]


def _reset_singleton(module_name: str, class_name: Optional[str], attr_name: str) -> None:
    """Reset one singleton entry. Tolerant to missing attrs."""
    try:
        mod = importlib.import_module(module_name)
    except ImportError:
        return
    target = getattr(mod, class_name) if class_name else mod
    if target is None:
        return
    # Prefer .reset() classmethod if available (RAGConfig, RAGContext, AppState, etc.)
    reset_fn = getattr(target, "reset", None) if class_name else None
    if callable(reset_fn):
        try:
            reset_fn()
            return
        except Exception:
            pass
    # Fall back to direct attribute reset (only if attr already exists — avoid
    # creating phantom attributes that hide drift)
    if hasattr(target, attr_name):
        try:
            setattr(target, attr_name, None)
        except (AttributeError, TypeError):
            pass


def _reset_all_singletons() -> None:
    for module_name, class_name, attr_name in SINGLETON_RESET_REGISTRY:
        _reset_singleton(module_name, class_name, attr_name)
    # Reset sse_concurrency cleanly using its own thread-safe _reset helper
    try:
        from core.sse_concurrency import _reset as sse_reset
        sse_reset()
    except (ImportError, AttributeError):
        pass
    # Eager module-level instances: clear in-memory state, do NOT replace the
    # global. rag_debugger holds active_sessions; rag_logger keyed loggers stay.
    try:
        from core.rag_debugger import rag_debugger
        if hasattr(rag_debugger, "active_sessions"):
            rag_debugger.active_sessions.clear()
    except (ImportError, AttributeError):
        pass


@pytest.fixture(autouse=True)
def reset_singletons():
    """Autouse: reset every singleton between tests so state never leaks."""
    _reset_all_singletons()
    yield
    _reset_all_singletons()


@pytest.fixture(scope="session")
def admin_token() -> str:
    return secrets.token_urlsafe(48)


@pytest.fixture
def tmp_db_path(tmp_path) -> Path:
    return tmp_path / "test_shared_state.db"


@pytest.fixture
def mock_llm():
    def _fake_llm(prompt: str, **_kw: Any) -> str:
        return "Đây là câu trả lời mẫu cho test [1]."
    return _fake_llm


class _HashEmbedder:
    """Deterministic hash-based stub — distinct unit-norm 768-dim vector per text."""

    def __init__(self, dim: int = 768):
        self.dim = dim

    def encode(self, text):
        if isinstance(text, list):
            return [self._encode_one(t) for t in text]
        return self._encode_one(text)

    def _encode_one(self, text: str) -> list:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        tile_count = (self.dim * 4 + len(digest) - 1) // len(digest)
        raw = (digest * tile_count)[: self.dim * 4]
        arr = np.frombuffer(raw, dtype=np.uint32).astype(np.float32)
        arr = arr / np.float32(2 ** 32)
        arr = arr - arr.mean()
        norm = float(np.linalg.norm(arr))
        if norm > 0:
            arr = arr / norm
        return arr.tolist()


class _HashReranker:
    """Distinct deterministic score per (query, passage) pair."""

    def score(self, query: str, passage: str) -> float:
        digest = hashlib.sha256(f"{query}||{passage}".encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big") / (2 ** 32)

    def rerank(self, query, passages):
        return [(p, self.score(query, p)) for p in passages]


@pytest.fixture
def mock_embedding():
    return _HashEmbedder(dim=768)


@pytest.fixture
def mock_reranker():
    return _HashReranker()


@pytest.fixture
def sample_kb(tmp_path):
    """Three Vietnamese documents in an isolated tmp directory."""
    from tests._fixtures.sample_documents import SAMPLE_DOCS

    kb_dir = tmp_path / "kb_default"
    kb_dir.mkdir()
    for name, content in SAMPLE_DOCS.items():
        (kb_dir / name).write_text(content, encoding="utf-8")
    return kb_dir


@pytest.fixture
def client(admin_token, monkeypatch, tmp_path):
    """FastAPI TestClient (no auth header). test_mode=True per CC6 contract."""
    from fastapi.testclient import TestClient

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

    from core.shared_store import init_schema
    init_schema(tmp_path / "data" / "shared_state.db")

    from core.app_factory import create_app

    app = create_app(test_mode=True)
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def client_with_routers(admin_token, monkeypatch, tmp_path):
    """TestClient with full router stack mounted (no auth header)."""
    from fastapi.testclient import TestClient

    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

    from core.shared_store import init_schema
    init_schema(tmp_path / "data" / "shared_state.db")

    from core.app_factory import create_app, register_routers
    from core.app_config import AppConfigManager
    from core.model_performance_tracker import ModelPerformanceTracker
    from routes.state import get_app_state

    # Initialize app config and model tracker for the active test case
    config_file = tmp_path / "data" / "app_config.json"
    config_file.parent.mkdir(parents=True, exist_ok=True)
    mgr = AppConfigManager(config_file=str(config_file))
    
    tracker_file = tmp_path / "data" / "model_performance.json"
    tracker = ModelPerformanceTracker(str(tracker_file))
    
    state = get_app_state()
    state.set_app_config(mgr)
    state.set_model_tracker(tracker)

    from routes import init_kb_dependencies
    init_kb_dependencies(
        tmp_path / "data",
        lambda: ["default"],
        lambda kb: [{"path": str(tmp_path / "data" / "legit_document.txt"), "text": "legit"}],
        lambda kb: 0
    )

    app = create_app(test_mode=True)
    register_routers(app, data_dir=tmp_path / "data")
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def auth_client(client, admin_token):
    client.headers.update({"Authorization": f"Bearer {admin_token}"})
    return client


@pytest.fixture
def auth_client_with_routers(client_with_routers, admin_token):
    client_with_routers.headers.update({"Authorization": f"Bearer {admin_token}"})
    return client_with_routers
