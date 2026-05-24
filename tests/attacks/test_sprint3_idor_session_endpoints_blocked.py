from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

def test_idor_session_endpoints_blocked(client_with_routers, monkeypatch):
    # Setup token đúng cho test env
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    
    # 1. GET /ask/session/<id> không có token -> 401
    resp = client_with_routers.get("/ask/session/sess-123456")
    assert resp.status_code == 401
    
    # 2. DELETE /ask/session/<id> không có token -> 401
    resp = client_with_routers.delete("/ask/session/sess-123456")
    assert resp.status_code == 401
    
    # 3. POST /ask/clear-history không có token -> 401
    resp = client_with_routers.post("/ask/clear-history", json={"session_id": "sess-123456"})
    assert resp.status_code == 401
    
    # 4. POST /ask/clear-history có admin + malformed session id -> 422
    headers = {"Authorization": f"Bearer {token}"}
    resp = client_with_routers.post("/ask/clear-history", json={"session_id": "invalid-id!!!"}, headers=headers)
    assert resp.status_code == 422
