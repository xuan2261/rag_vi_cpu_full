from __future__ import annotations

import os
import pytest
from fastapi import HTTPException
from core.auth import require_admin

def test_correct_token_accepted(monkeypatch):
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    
    # Gọi require_admin với token hợp lệ, mong đợi không ném lỗi
    require_admin(f"Bearer {token}")
