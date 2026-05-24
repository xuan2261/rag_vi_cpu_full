from __future__ import annotations

import sys
from unittest.mock import MagicMock

# Mock heavy modules before importing index_and_run to prevent import errors in test environment
sys.modules['faiss'] = MagicMock()

import pytest
from pathlib import Path
from core.app_config import AppConfigManager
from core.config_values import get_config


def test_startup_validation_self_heals_poisoned_paths(tmp_path):
    # Khởi tạo config tạm
    config = get_config(root_path=tmp_path)
    
    # Thiết lập các giá trị default
    default_llm = str(config.LLM_MODELS_DIR / "default_llm.gguf")
    default_emb = str(config.EMBEDDING_MODELS_DIR / "default_emb")
    default_reranker = str(config.RERANKER_MODELS_DIR / "default_reranker")
    
    config.GGUF_PATH = default_llm
    config.EMB_MODEL_NAME = default_emb
    config.RERANKER_PATH = default_reranker
    
    # Tạo file config.json chứa các đường dẫn độc hại (vượt biên)
    config_file = tmp_path / "app_config.json"
    manager = AppConfigManager(config_file=str(config_file))
    
    # Ghi đè trực tiếp để giả lập trạng thái đĩa đã bị nhiễm độc từ trước
    import json
    corrupted_data = {
        "version": "2.0",
        "model_settings": {
            "llm_model_path": str(tmp_path / "outside_llm.gguf"),
            "embedding_model_path": str(config.EMBEDDING_MODELS_DIR / ".." / "outside_emb"),
            "reranker_model_path": str(config.RERANKER_MODELS_DIR / "bad\x00path"),
            "normalize_embeddings": True
        }
    }
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(corrupted_data, f)
        
    # Khởi tạo lại AppConfigManager để tải đĩa đã bị nhiễm độc lên
    manager = AppConfigManager(config_file=str(config_file))
    
    assert manager.get_setting("llm_model_path") == str(tmp_path / "outside_llm.gguf")
    
    # Gọi hàm self-heal mà ta chuẩn bị import từ index_and_run
    from index_and_run import validate_and_heal_saved_paths
    
    validate_and_heal_saved_paths(manager, config)
    
    # Xác minh rằng tất cả các đường dẫn độc hại đã được phục hồi về giá trị mặc định an toàn
    assert manager.get_setting("llm_model_path") == default_llm
    assert manager.get_setting("embedding_model_path") == default_emb
    assert manager.get_setting("reranker_model_path") == default_reranker
