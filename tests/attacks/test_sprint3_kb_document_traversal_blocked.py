from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

def test_kb_document_traversal_blocked(client_with_routers, monkeypatch):
    # Setup token đúng cho test env
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    headers = {"Authorization": f"Bearer {token}"}
    
    # DELETE /kbs/default/documents?file_path=../app_config.json -> 400
    resp = client_with_routers.delete("/kbs/default/documents?file_path=../app_config.json", headers=headers)
    assert resp.status_code == 400
