from __future__ import annotations

import io
import zipfile
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_docx_zip_bomb_rejected(tmp_path):
    # Tạo zip-bomb docx giả lập
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", b"A" * 500000)
    buf.seek(0)
    upload = UploadFile(filename="zip_bomb.docx", file=buf)
    
    with pytest.raises(HTTPException) as exc_info:
        save_upload_safely(upload, tmp_path)
    assert exc_info.value.status_code == 400
    assert "Invalid file structure" in exc_info.value.detail
    
    # Đảm bảo rác đĩa được dọn dẹp sạch sẽ
    assert len(list(tmp_path.glob("*"))) == 0
