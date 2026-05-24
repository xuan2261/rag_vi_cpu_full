from __future__ import annotations

import os
import pytest
from fastapi import HTTPException
from core.auth import require_admin

def test_oversized_token_rejected(monkeypatch):
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    
    # 1024-char token
    long_token = "b" * 1024
    with pytest.raises(HTTPException) as exc_info:
        require_admin(f"Bearer {long_token}")
    assert exc_info.value.status_code == 403
    assert "Invalid token" in exc_info.value.detail
