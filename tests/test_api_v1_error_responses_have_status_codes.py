"""api_v1 error branches must return their intended non-200 HTTP status
(503/404/500), not HTTP 200 with a success:false body."""
from __future__ import annotations

import pytest


class _FakeKBManager:
    def list_kbs(self):
        return []

    def get_kb_info(self, name):
        return None  # not found

    def kb_exists(self, name):
        return False


class _FakeState:
    kb_manager = _FakeKBManager()


def test_list_kbs_service_unavailable_returns_503(auth_client_with_routers, monkeypatch):
    import routes.api_v1 as api_v1

    monkeypatch.setattr(api_v1, "get_state", lambda: None)
    r = auth_client_with_routers.get("/api/v1/knowledge-bases")
    assert r.status_code == 503
    assert r.json()["success"] is False


def test_get_kb_not_found_returns_404(auth_client_with_routers, monkeypatch):
    import routes.api_v1 as api_v1

    monkeypatch.setattr(api_v1, "get_state", lambda: _FakeState())
    r = auth_client_with_routers.get("/api/v1/knowledge-bases/does-not-exist")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "KB_NOT_FOUND"


def test_list_documents_kb_not_found_returns_404(auth_client_with_routers, monkeypatch):
    import routes.api_v1 as api_v1

    monkeypatch.setattr(api_v1, "get_state", lambda: _FakeState())
    r = auth_client_with_routers.get("/api/v1/knowledge-bases/missing/documents")
    assert r.status_code == 404


def test_analytics_stats_failure_returns_500(auth_client_with_routers, monkeypatch):
    import routes.analytics as analytics

    def _boom():
        raise RuntimeError("buffer down")

    monkeypatch.setattr(analytics, "get_analytics_buffer", _boom)
    r = auth_client_with_routers.get("/api/v1/analytics/stats")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
