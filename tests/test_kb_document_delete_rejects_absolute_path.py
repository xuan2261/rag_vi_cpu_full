"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents rejects absolute paths outside KB directory with 400."""
from __future__ import annotations

import pytest


def test_kb_document_delete_rejects_absolute_path(auth_client_with_routers):
    # Thử xóa file sử dụng absolute path ngoài KB directory
    r = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "/etc/passwd"})
    
    assert r.status_code == 400
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "HTTP_400"
    
    # Thử absolute path trên Windows
    r2 = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "C:\\Windows\\System32\\cmd.exe"})
    assert r2.status_code == 400
