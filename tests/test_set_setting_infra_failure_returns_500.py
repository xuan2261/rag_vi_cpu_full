"""Phase 02 TDD: test /config endpoint returns 500 when set_setting fails due to infrastructure issues."""
from __future__ import annotations

import pytest


def test_set_setting_infra_failure_returns_500(auth_client_with_routers, monkeypatch):
    # Giả lập set_setting trả về False (lỗi ghi đĩa/lock)
    from core.app_config import AppConfigManager
    
    # Ở đây chúng ta mock hàm set_setting của AppConfigManager class
    monkeypatch.setattr(AppConfigManager, "set_setting", lambda *args, **kwargs: False)
    
    r = auth_client_with_routers.post("/config", json={"context_length": 4096})
    assert r.status_code == 500
    resp_data = r.json()
    assert resp_data["success"] is False
    assert resp_data["error"]["code"] == "INTERNAL_ERROR"
    assert "internal error" in resp_data["error"]["message"].lower()
