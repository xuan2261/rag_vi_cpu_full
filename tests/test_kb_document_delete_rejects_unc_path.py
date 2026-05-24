"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents rejects UNC paths with 400."""
from __future__ import annotations

import pytest


def test_kb_document_delete_rejects_unc_path(auth_client_with_routers):
    # Thử xóa file sử dụng UNC path
    r = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": "\\\\server\\share\\file.txt"})
    
    assert r.status_code == 400
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "HTTP_400"
