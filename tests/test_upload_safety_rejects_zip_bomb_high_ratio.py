from __future__ import annotations

import io
import zipfile
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_rejects_high_compression_ratio_docx(tmp_path):
    # Tạo zip-bomb docx giả lập trong bộ nhớ
    buf = io.BytesIO()
    # Dùng ZIP_DEFLATED để nén dữ liệu cực kỳ lặp lại
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 500 KB dữ liệu lặp lại chỉ nén lại còn vài trăm byte
        large_data = b"A" * 500000
        zf.writestr("word/document.xml", large_data)
        
    buf.seek(0)
    upload = UploadFile(filename="zip_bomb_ratio.docx", file=buf)
    
    with pytest.raises(HTTPException) as exc_info:
        save_upload_safely(upload, tmp_path)
        
    assert exc_info.value.status_code == 400
    assert "Invalid file structure" in exc_info.value.detail
