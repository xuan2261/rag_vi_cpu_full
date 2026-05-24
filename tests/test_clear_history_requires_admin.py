"""Phase 01 TDD: POST /ask/clear-history requires admin authentication and shape validation."""
from __future__ import annotations

import pytest


def test_clear_history_requires_auth_none(client_with_routers):
    r = client_with_routers.post("/ask/clear-history", json={"session_id": "sess-1716300000-abcdef12"})
    assert r.status_code == 401


def test_clear_history_requires_auth_bad(client_with_routers):
    headers = {"Authorization": "Bearer badtokenbadtokenbadtokenbadtoken"}
    r = client_with_routers.post("/ask/clear-history", json={"session_id": "sess-1716300000-abcdef12"}, headers=headers)
    assert r.status_code == 403


def test_clear_history_requires_auth_valid(auth_client_with_routers):
    # clear_conversation_history trả về {"success": False, "session_id": ..., "message": "Session not found"} nếu không tìm thấy
    # Nên HTTP status code vẫn là 200 vì endpoint xử lý bình thường
    r = auth_client_with_routers.post("/ask/clear-history", json={"session_id": "sess-1716300000-abcdef12"})
    assert r.status_code == 200
    assert r.json()["success"] is False


def test_clear_history_shape_validation_mismatch(auth_client_with_routers):
    # Sai định dạng sess-{epoch}-{uuid8hex} (vi phạm SESSION_ID_PATTERN)
    r = auth_client_with_routers.post("/ask/clear-history", json={"session_id": "sess-invalid@id"})
    assert r.status_code == 422
