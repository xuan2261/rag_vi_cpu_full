"""
Attack rerun test: Verify that path injection attempts via the /config endpoint
for all three model kinds (llm, embedding, reranker) are blocked.
Also verify the default-deny policy for any unknown keys containing "path" or ending in "_path".
Finally, verify that if a poisoned entry exists on disk, the startup sequence
successfully self-heals by overwriting the values with the secure environment defaults.
"""

from __future__ import annotations

import os
import json
import pytest
from unittest.mock import MagicMock
import sys

# Mock heavy modules to avoid import errors on Windows
sys.modules.setdefault('faiss', MagicMock())  # never replace the real module for later tests

from fastapi.testclient import TestClient
from core.config_values import get_config
from core.app_factory import create_app, register_routers
from routes.state import get_app_state
from index_and_run import validate_and_heal_saved_paths


@pytest.fixture
def config_client(tmp_path, admin_token, monkeypatch):
    # Setup temporary directory structure for models whitelist
    models_dir = tmp_path / "models"
    llm_dir = models_dir / "llm"
    emb_dir = models_dir / "embedding"
    reranker_dir = models_dir / "reranker"
    
    llm_dir.mkdir(parents=True, exist_ok=True)
    emb_dir.mkdir(parents=True, exist_ok=True)
    reranker_dir.mkdir(parents=True, exist_ok=True)
    
    # Create mock model files to pass path existence validation if needed
    (llm_dir / "default_llm.gguf").write_text("dummy")
    (emb_dir / "default_emb").mkdir(parents=True, exist_ok=True)
    (reranker_dir / "default_reranker").write_text("dummy")
    
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    
    # Configure global settings singleton
    config = get_config(root_path=tmp_path)
    config.reset()
    config.LLM_MODELS_DIR = llm_dir
    config.EMBEDDING_MODELS_DIR = emb_dir
    config.RERANKER_MODELS_DIR = reranker_dir
    
    config.GGUF_PATH = str(llm_dir / "default_llm.gguf")
    config.EMB_MODEL_NAME = str(emb_dir / "default_emb")
    config.RERANKER_PATH = str(reranker_dir / "default_reranker")
    
    # Setup app config manager with custom file path
    config_file = tmp_path / "data" / "app_config.json"
    config_file.parent.mkdir(parents=True, exist_ok=True)
    
    app = create_app(test_mode=True)
    register_routers(app, data_dir=tmp_path / "data")
    
    # Override global AppConfigManager in app state
    from core.app_config import AppConfigManager
    mgr = AppConfigManager(config_file=str(config_file))
    state = get_app_state()
    state.set_app_config(mgr)
    
    # Set default values in AppConfig
    mgr.set_setting("llm_model_path", config.GGUF_PATH)
    mgr.set_setting("embedding_model_path", config.EMB_MODEL_NAME)
    mgr.set_setting("reranker_model_path", config.RERANKER_PATH)
    
    yield TestClient(app), mgr, config, config_file, admin_token


def test_path_injection_blocked_via_endpoint(config_client):
    client, mgr, config, config_file, admin_token = config_client
    headers = {"Authorization": f"Bearer {admin_token}"}
    
    # Verify starting states are correct
    assert mgr.get_setting("llm_model_path") == config.GGUF_PATH
    assert mgr.get_setting("embedding_model_path") == config.EMB_MODEL_NAME
    assert mgr.get_setting("reranker_model_path") == config.RERANKER_PATH
    
    # 1. Test Path Injection Blocked for each model kind
    injection_payloads = [
        ("llm_model_path", "C:/Windows/System32/cmd.exe"),
        ("embedding_model_path", "../../../etc/passwd"),
        ("reranker_model_path", "bad\x00path.gguf"),
        ("llm_model_path", "/absolute/outside/path.gguf")
    ]
    
    for key, bad_val in injection_payloads:
        resp = client.post("/config", json={key: bad_val}, headers=headers)
        assert resp.status_code == 200
        # Success count must be 0 because it was rejected by _validate_config_path
        assert "Updated 0/1 settings" in resp.json()["message"]
        
        # Verify the key remains unchanged
        assert mgr.get_setting(key) != bad_val
        
    # 2. Test Default-Deny: Block unknown config keys containing "path" or ending in "_path"
    default_deny_payloads = [
        ("new_path", "/tmp/x"),
        ("untrusted_model_path", "/some/path"),
        ("path_key", "value")
    ]
    
    for key, bad_val in default_deny_payloads:
        resp = client.post("/config", json={key: bad_val}, headers=headers)
        assert resp.status_code == 200
        assert "Updated 0/" in resp.json()["message"]
        
        # Verify the key is not in custom settings or configuration
        assert mgr.get_setting(key) is None


def test_path_injection_self_heals_on_startup(config_client):
    client, mgr, config, config_file, _ = config_client
    
    # Directly poison the config file on disk to simulate a compromised filesytem scenario
    corrupted_data = {
        "version": "2.0",
        "model_settings": {
            "llm_model_path": "C:/Windows/dangerous_llm.gguf",
            "embedding_model_path": "../dangerous_emb",
            "reranker_model_path": "bad\x00path.gguf",
            "normalize_embeddings": True
        }
    }
    
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(corrupted_data, f)
        
    # Re-initialize manager to load the poisoned config
    from core.app_config import AppConfigManager
    new_mgr = AppConfigManager(config_file=str(config_file))
    
    # Verify the poisoned values are temporarily loaded into memory
    assert new_mgr.get_setting("llm_model_path") == "C:/Windows/dangerous_llm.gguf"
    assert new_mgr.get_setting("embedding_model_path") == "../dangerous_emb"
    assert new_mgr.get_setting("reranker_model_path") == "bad\x00path.gguf"
    
    # Run the startup validation self-heal routine
    validate_and_heal_saved_paths(new_mgr, config)
    
    # Verify that all 3 model paths have been reset to secure environment defaults
    assert new_mgr.get_setting("llm_model_path") == config.GGUF_PATH
    assert new_mgr.get_setting("embedding_model_path") == config.EMB_MODEL_NAME
    assert new_mgr.get_setting("reranker_model_path") == config.RERANKER_PATH
