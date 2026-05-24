from __future__ import annotations

import io
import zipfile
import pypdf
import pytest
from fastapi import UploadFile
from core.upload_safety import save_upload_safely

def test_accepts_normal_docx_and_pdf(tmp_path):
    # 1. Tạo DOCX bình thường
    docx_buf = io.BytesIO()
    with zipfile.ZipFile(docx_buf, "w") as zf:
        # Tỷ lệ nén cực kỳ thấp, kích thước nhỏ
        zf.writestr("word/document.xml", b"This is a normal document content. Not a zip bomb.")
    docx_buf.seek(0)
    docx_upload = UploadFile(filename="normal.docx", file=docx_buf)
    
    saved_docx = save_upload_safely(docx_upload, tmp_path)
    assert saved_docx.exists()
    assert saved_docx.name == "normal.docx"
    
    # 2. Tạo PDF bình thường
    pdf_buf = io.BytesIO()
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)  # 1 trang trống
    writer.write(pdf_buf)
    pdf_buf.seek(0)
    pdf_upload = UploadFile(filename="normal.pdf", file=pdf_buf)
    
    saved_pdf = save_upload_safely(pdf_upload, tmp_path)
    assert saved_pdf.exists()
    assert saved_pdf.name == "normal.pdf"
