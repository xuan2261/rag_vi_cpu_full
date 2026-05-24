"""Phase 02 TDD: test config endpoint rejects unknown keys or warns depending on STRICT_CONFIG_SCHEMA env."""
from __future__ import annotations

import logging
import pytest


def test_post_config_rejects_unknown_key_in_forbid_mode(tmp_path, admin_token, monkeypatch):
    monkeypatch.setenv("STRICT_CONFIG_SCHEMA", "forbid")
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    from core.config_values import get_config
    get_config().reload()
    
    import importlib
    import routes.system_config
    importlib.reload(routes.system_config)
    
    try:
        from core.app_factory import create_app, register_routers
        from fastapi.testclient import TestClient
        from core.app_config import AppConfigManager
        from routes.state import get_app_state
        
        app = create_app(test_mode=True)
        register_routers(app, data_dir=tmp_path / "data")
        
        # Setup AppConfigManager
        config_file = tmp_path / "data" / "app_config.json"
        config_file.parent.mkdir(parents=True, exist_ok=True)
        mgr = AppConfigManager(config_file=str(config_file))
        get_app_state().set_app_config(mgr)
        
        client = TestClient(app, raise_server_exceptions=False)
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        
        # Ở chế độ forbid, bất kỳ key lạ nào cũng bị chặn với 422
        r = client.post("/config", json={"unknown_key_abc": "some_value"})
        assert r.status_code == 422
    finally:
        monkeypatch.undo()
        get_config().reload()
        importlib.reload(routes.system_config)


def test_post_config_logs_unknown_key_in_warn_mode(tmp_path, admin_token, monkeypatch, caplog):
    monkeypatch.setenv("STRICT_CONFIG_SCHEMA", "warn")
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    from core.config_values import get_config
    get_config().reload()
    
    import importlib
    import routes.system_config
    importlib.reload(routes.system_config)
    
    try:
        from core.app_factory import create_app, register_routers
        from fastapi.testclient import TestClient
        from core.app_config import AppConfigManager
        from routes.state import get_app_state
        
        app = create_app(test_mode=True)
        register_routers(app, data_dir=tmp_path / "data")
        
        # Setup AppConfigManager
        config_file = tmp_path / "data" / "app_config.json"
        config_file.parent.mkdir(parents=True, exist_ok=True)
        mgr = AppConfigManager(config_file=str(config_file))
        get_app_state().set_app_config(mgr)
        
        client = TestClient(app, raise_server_exceptions=False)
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        
        from core.health import get_metrics
        # reset metrics counter if exists
        metrics = get_metrics()
        metrics._counters["config_unknown_keys_total"] = 0
        
        # Ở chế độ warn (default), key lạ bị bỏ qua (ignore), trả về 200, ghi WARNING log và tăng metrics counter
        with caplog.at_level(logging.WARNING):
            r = client.post("/config", json={"unknown_key_abc": "some_value"})
        
        assert r.status_code == 200
        assert metrics._counters.get("config_unknown_keys_total", 0) >= 1
        assert any("unknown_key_abc" in rec.message for rec in caplog.records)
    finally:
        monkeypatch.undo()
        get_config().reload()
        importlib.reload(routes.system_config)
