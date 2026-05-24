from __future__ import annotations

import io
import importlib
import pytest
from fastapi.testclient import TestClient

def test_unknown_config_keys_rejected(tmp_path, monkeypatch):
    token = "a" * 32
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", token)
    
    # 1. Thử nghiệm chế độ forbid
    monkeypatch.setenv("STRICT_CONFIG_SCHEMA", "forbid")
    from core.config_values import get_config
    get_config().reload()
    
    import routes.system_config
    importlib.reload(routes.system_config)
    
    try:
        from core.app_factory import create_app, register_routers
        from core.app_config import AppConfigManager
        from routes.state import get_app_state
        
        app = create_app(test_mode=True)
        register_routers(app, data_dir=tmp_path / "data")
        
        # Cấu hình AppConfigManager
        config_file = tmp_path / "data" / "app_config.json"
        config_file.parent.mkdir(parents=True, exist_ok=True)
        mgr = AppConfigManager(config_file=str(config_file))
        get_app_state().set_app_config(mgr)
        
        client = TestClient(app, raise_server_exceptions=False)
        client.headers.update({"Authorization": f"Bearer {token}"})
        
        # Gửi unknown key -> 422
        resp = client.post("/config", json={"random_key": "x"})
        assert resp.status_code == 422
        
    finally:
        # Khôi phục trạng thái ban đầu để tránh ảnh hưởng test khác
        monkeypatch.undo()
        get_config().reload()
        importlib.reload(routes.system_config)
