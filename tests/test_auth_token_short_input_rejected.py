from __future__ import annotations

import os
import pytest
from fastapi import HTTPException
from core.auth import require_admin

def test_short_and_empty_token_rejected(monkeypatch):
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    
    # 1. Token quá ngắn
    with pytest.raises(HTTPException) as exc_info:
        require_admin("Bearer short_token")
    assert exc_info.value.status_code == 403
    assert "Invalid token" in exc_info.value.detail
    
    # 2. Token trống
    with pytest.raises(HTTPException) as exc_info:
        require_admin("Bearer ")
    assert exc_info.value.status_code == 401
    assert "Empty bearer token" in exc_info.value.detail
