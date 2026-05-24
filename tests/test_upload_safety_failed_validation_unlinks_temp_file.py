from __future__ import annotations

import io
import zipfile
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_failed_validation_unlinks_temp_file(tmp_path):
    # Đảm bảo thư mục upload trống lúc đầu
    assert len(list(tmp_path.glob("*"))) == 0
    
    # Tạo 10 zip-bomb liên tiếp
    for i in range(10):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("word/document.xml", b"A" * 500000)
        buf.seek(0)
        upload = UploadFile(filename=f"bomb_{i}.docx", file=buf)
        
        with pytest.raises(HTTPException):
            save_upload_safely(upload, tmp_path)
            
    # Đảm bảo sau 10 lần upload thất bại, thư mục upload vẫn trống hoàn toàn
    remaining_files = list(tmp_path.glob("*"))
    assert len(remaining_files) == 0, f"Found leaked files: {remaining_files}"
