from __future__ import annotations

import io
import pypdf
import pytest
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_rejects_pdf_with_excessive_pages(tmp_path):
    # Tạo PDF giả lập chứa 2001 trang trống bằng pypdf
    writer = pypdf.PdfWriter()
    for _ in range(2001):
        writer.add_blank_page(width=72, height=72)
        
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)
    
    upload = UploadFile(filename="oversized_pages.pdf", file=buf)
    
    with pytest.raises(HTTPException) as exc_info:
        save_upload_safely(upload, tmp_path)
        
    assert exc_info.value.status_code == 400
    assert "Invalid file structure" in exc_info.value.detail
