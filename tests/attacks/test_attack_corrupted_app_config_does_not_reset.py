"""
Attack rerun test: Verify that a corrupted configuration file does not automatically
reset to default configuration. It must raise ConfigCorruptedError and preserve
the corrupted file on disk so that administrators can debug or restore it.
"""

from __future__ import annotations

import json
import pytest
from core.app_config import AppConfigManager, ConfigCorruptedError


def test_corrupted_app_config_does_not_reset(tmp_path):
    config_file = tmp_path / "app_config.json"
    
    # 1. Pre-populate with valid config
    valid_data = {
        "version": "2.0",
        "model_settings": {
            "llm_model_path": "models/llm/valid_llm.gguf",
            "embedding_model_path": "models/embedding/valid_emb.gguf",
            "reranker_model_path": "models/reranker/valid_rerank.gguf"
        },
        "custom_settings": {
            "kb_router_thresholds": {
                "delta_high": 0.4,
                "delta_low": 0.2,
                "abs_floor": 0.35
            }
        }
    }
    
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(valid_data, f, indent=2)
        
    # Verify we can load it normally
    manager = AppConfigManager(config_file=str(config_file))
    assert manager.get_model_settings().llm_model_path == "models/llm/valid_llm.gguf"
    
    # 2. Corrupt the file with garbage data
    garbage_data = "!!!CORRUPTED_GARBAGE_DATA!!!"
    with open(config_file, "w", encoding="utf-8") as f:
        f.write(garbage_data)
        
    # 3. Restart / Re-initialize AppConfigManager and assert ConfigCorruptedError
    with pytest.raises(ConfigCorruptedError) as exc_info:
        AppConfigManager(config_file=str(config_file))
        
    assert "Corrupted config" in str(exc_info.value)
    
    # 4. Assert that the file contents on disk have NOT been overwritten / defaulted
    with open(config_file, "r", encoding="utf-8") as f:
        current_disk_content = f.read()
        
    assert current_disk_content == garbage_data, "The corrupted configuration file was silently overwritten!"
