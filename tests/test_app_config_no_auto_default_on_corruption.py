from __future__ import annotations

import pytest
from core.app_config import AppConfigManager, ConfigCorruptedError


def test_corrupted_file_does_not_silently_reset(tmp_path):
    config_file = tmp_path / "app_config.json"
    
    # Write corrupt JSON content
    garbage = "{ invalid_json: ... }"
    with open(config_file, "w", encoding="utf-8") as f:
        f.write(garbage)
        
    # Expect AppConfigManager initialization to raise ConfigCorruptedError
    with pytest.raises(ConfigCorruptedError):
        AppConfigManager(config_file=str(config_file))
        
    # Verify the file contents remain exactly as they were (not silently overwritten with defaults)
    with open(config_file, "r", encoding="utf-8") as f:
        current_content = f.read()
        
    assert current_content == garbage
