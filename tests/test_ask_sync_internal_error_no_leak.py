"""Phase 4 safety net (red-team F8/F10): the SYNC /ask path must sanitize an
internal error before it reaches the client.

Until now the only thing asserting "a raw exception from the answer path does
not leak host paths / stack traces" for the SYNC endpoint was the semantic
router's own leak test — but the router is dead code about to be deleted, and
the real invariant lives in the GLOBAL exception handler
(core/error_handlers.py), not in the router or _do_retrieval. This test pins
that invariant directly on /ask so deleting the router test removes no real
coverage.

It also pins the correlation id to UUID4 (the global handler's format), NOT
the old 12-char hex the deleted router emitted.
"""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

SENSITIVE_MARKERS = ("C:\\", "/home/", ".gguf", "RuntimeError", "secret")
_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@pytest.fixture
def sync_ask_client(admin_token, monkeypatch, tmp_path):
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))

    from core.shared_store import init_schema
    init_schema(tmp_path / "data" / "shared_state.db")

    from core.app_factory import create_app
    from routes.ask import router as ask_router

    app = create_app(test_mode=True)  # registers the sanitizing exception handlers
    app.include_router(ask_router)
    return TestClient(app, raise_server_exceptions=False)


def test_sync_ask_internal_error_is_sanitized(sync_ask_client, monkeypatch):
    import routes.ask as ask

    # Force a raw, path-bearing internal failure inside the sync /ask handler.
    monkeypatch.setattr(ask, "_acquire_rate_limit_sync", lambda *a, **k: None)

    def _boom(*a, **k):
        raise RuntimeError("crash at C:\\Users\\secret\\models\\x.gguf")

    monkeypatch.setattr(ask, "maybe_resolve_auto_kb", _boom)

    resp = sync_ask_client.post("/ask", json={"question": "Điều 9?", "kb": "default"})

    assert resp.status_code == 500
    body = resp.text
    for marker in SENSITIVE_MARKERS:
        assert marker not in body, f"/ask 500 body leaks {marker!r}: {body!r}"

    payload = resp.json()
    cid = payload.get("correlation_id")
    assert cid and _UUID4_RE.match(cid), (
        f"correlation_id must be a UUID4 (global handler), got {cid!r}"
    )
