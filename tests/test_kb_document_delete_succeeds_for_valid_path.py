"""Phase 03 TDD: Verify that DELETE /kbs/{kb}/documents successfully deletes a valid document inside the KB directory and returns 200."""
from __future__ import annotations

from pathlib import Path
import pytest


def test_kb_document_delete_succeeds_for_valid_path(auth_client_with_routers, tmp_path):
    # Tạo file thực sự trong thư mục data của KB default (tức là tmp_path / "data")
    kb_data_dir = tmp_path / "data"
    kb_data_dir.mkdir(parents=True, exist_ok=True)
    legit_file = kb_data_dir / "legit_document.txt"
    legit_file.write_text("Legit content for RAG testing.", encoding="utf-8")
    
    assert legit_file.exists()
    
    # Gửi request xóa file này
    r = auth_client_with_routers.delete("/kbs/default/documents", params={"file_path": str(legit_file)})
    
    assert r.status_code == 200
    resp_data = r.json()
    assert resp_data["ok"] is True
    assert "deleted successfully" in resp_data["message"]
    
    # Đảm bảo file thực sự đã biến mất khỏi đĩa
    assert not legit_file.exists()
