from __future__ import annotations

import io
import zipfile
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_rejects_oversized_aggregate_zip_docx(tmp_path, monkeypatch):
    # Mock zipfile.ZipFile.infolist để trả về nhiều entries có tổng file_size giả lập > 200MB
    def mock_infolist(self):
        infos = []
        for i in range(5):
            info = zipfile.ZipInfo(f"word/document_{i}.xml")
            info.file_size = 41 * 1024 * 1024  # 41MB * 5 = 205MB
            info.compress_size = 100
            infos.append(info)
        return infos
        
    monkeypatch.setattr(zipfile.ZipFile, "infolist", mock_infolist)

    # Tạo zip file bình thường
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", b"A" * 100)
            
    buf.seek(0)
    upload = UploadFile(filename="zip_bomb_aggregate.docx", file=buf)
    
    with pytest.raises(HTTPException) as exc_info:
        save_upload_safely(upload, tmp_path)
        
    assert exc_info.value.status_code == 400
    assert "Invalid file structure" in exc_info.value.detail
