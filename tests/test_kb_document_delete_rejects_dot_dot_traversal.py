"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents rejects dot-dot traversal file paths with a single 400."""
from __future__ import annotations

import pytest


def test_kb_document_delete_rejects_dot_dot_traversal(auth_client_with_routers):
    # Thử xóa file sử dụng traversal path '..'
    r = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "../app_config.json"})
    
    assert r.status_code == 400
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "HTTP_400"
    assert "Invalid file path" in resp_data["error"]["message"]
