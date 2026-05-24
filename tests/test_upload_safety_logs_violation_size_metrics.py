from __future__ import annotations

import io
import zipfile
import pytest
from unittest.mock import MagicMock
from fastapi import UploadFile, HTTPException
from core.upload_safety import save_upload_safely

def test_logs_violation_metrics_on_zip_bomb(tmp_path, monkeypatch):
    from core.rag_logger import rag_logger
    
    mock_error = MagicMock()
    monkeypatch.setattr(rag_logger, "error", mock_error)
    
    # Tạo zip-bomb
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", b"A" * 500000)
    buf.seek(0)
    upload = UploadFile(filename="log_test_bomb.docx", file=buf)
    
    with pytest.raises(HTTPException):
        save_upload_safely(upload, tmp_path)
        
    # Xác minh log error được gọi
    mock_error.assert_called_once()
    args, kwargs = mock_error.call_args
    assert "UPLOAD_SAFETY" in args
    log_msg = args[1]
    assert "log_test_bomb.docx" in log_msg
    assert "ratio" in log_msg or "size" in log_msg or "structure" in log_msg
