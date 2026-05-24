"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents rejects special characters in kb_name path parameter with 400."""
from __future__ import annotations

import pytest


def test_kb_name_param_rejects_special_chars(auth_client_with_routers):
    # Thử gửi request với kb_name chứa ký tự lạ
    r = auth_client_with_routers.delete("/kbs/default@special/documents", params={"file_path": "some_file.txt"})
    
    assert r.status_code == 400
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "HTTP_400"
    
    # Thử với kb_name chứa dấu chấm hỏi hoặc xiên chéo
    r2 = auth_client_with_routers.delete("/kbs/default..admin/documents", params={"file_path": "some_file.txt"})
    assert r2.status_code == 400
