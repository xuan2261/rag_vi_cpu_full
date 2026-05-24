from __future__ import annotations

import io
import zipfile
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_rejects_oversized_zip_entry_docx(tmp_path, monkeypatch):
    # Mock zipfile.ZipFile.infolist để trả về entry có file_size giả lập > 50MB
    def mock_infolist(self):
        info = zipfile.ZipInfo("word/document.xml")
        info.file_size = 51 * 1024 * 1024  # 51 MB
        info.compress_size = 100
        return [info]
        
    monkeypatch.setattr(zipfile.ZipFile, "infolist", mock_infolist)

    # Tạo zip file bình thường
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", b"A" * 100)
        
    buf.seek(0)
    upload = UploadFile(filename="zip_bomb_oversized_entry.docx", file=buf)
    
    with pytest.raises(HTTPException) as exc_info:
        save_upload_safely(upload, tmp_path)
        
    assert exc_info.value.status_code == 400
    assert "Invalid file structure" in exc_info.value.detail
