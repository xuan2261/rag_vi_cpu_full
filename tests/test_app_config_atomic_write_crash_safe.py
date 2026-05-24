from __future__ import annotations

import json
import pytest
from core.app_config import AppConfigManager
import core.app_config


def test_partial_write_does_not_corrupt_existing_file(tmp_path, monkeypatch):
    config_file = tmp_path / "app_config.json"
    
    # Pre-populate app_config.json with valid config A
    mgr = AppConfigManager(config_file=str(config_file))
    mgr.set_setting("debug_enabled", True)
    assert config_file.exists()
    
    with open(config_file, "r", encoding="utf-8") as f:
        original_content = f.read()
    assert "debug_enabled" in original_content

    # Mock _write_text_atomic to write only 50% and then crash
    def mock_write_atomic(path, content):
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(content[:len(content)//2])
            f.flush()
        raise IOError("Disk full or crash mid-write")

    monkeypatch.setattr(core.app_config, "_write_text_atomic", mock_write_atomic)

    # Try saving a new config parameter
    res = mgr.set_setting("performance_tracking", False)
    assert res is False

    # Read config file again — it must still be original_content, not empty or corrupt
    with open(config_file, "r", encoding="utf-8") as f:
        current_content = f.read()

    assert current_content == original_content
