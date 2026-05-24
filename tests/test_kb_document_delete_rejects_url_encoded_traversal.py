"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents rejects URL-encoded traversal paths with 400."""
from __future__ import annotations

import pytest


def test_kb_document_delete_rejects_url_encoded_traversal(auth_client_with_routers):
    # Thử xóa file sử dụng URL-encoded traversal '%2e%2e'
    r = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "%2e%2e/app_config.json"})
    
    assert r.status_code == 400
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "HTTP_400"
    
    # Thử double URL-encoded traversal
    r2 = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "%252e%252e/app_config.json"})
    assert r2.status_code == 400
