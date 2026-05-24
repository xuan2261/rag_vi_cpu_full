from __future__ import annotations

import pytest
from pathlib import Path
from fastapi import HTTPException
from core.app_config import AppConfigManager
from core.config_values import get_config


def test_set_setting_validates_known_model_paths(tmp_path):
    # Khởi tạo RAGConfig với root_path tạm thời để tạo các thư mục model chuẩn
    config = get_config(root_path=tmp_path)
    
    # Tạo file config tạm
    config_file = tmp_path / "app_config.json"
    manager = AppConfigManager(config_file=str(config_file))
    
    # 1. Thử thiết lập đường dẫn hợp lệ bên trong LLM_MODELS_DIR
    valid_llm = config.LLM_MODELS_DIR / "valid_model.gguf"
    # Ghi file rỗng để exists() trả về True nếu validator kiểm tra sự tồn tại (routes.models kiểm tra file ở model/change, nhưng set_setting chỉ validate cấu trúc đường dẫn)
    assert manager.set_setting("llm_model_path", str(valid_llm)) is True
    assert manager.get_setting("llm_model_path") == str(valid_llm.resolve())
    
    # 2. Thử thiết lập đường dẫn không hợp lệ (ngoài thư mục cơ sở)
    invalid_llm = tmp_path / "outside_dir" / "hack.gguf"
    assert manager.set_setting("llm_model_path", str(invalid_llm)) is False
    
    # 3. Thử thiết lập đường dẫn chứa ký tự độc hại (Null byte hoặc ..)
    traversal_llm = str(config.LLM_MODELS_DIR / ".." / "hack.gguf")
    assert manager.set_setting("llm_model_path", traversal_llm) is False
    
    null_byte_llm = str(config.LLM_MODELS_DIR / "hack\x00gguf")
    assert manager.set_setting("llm_model_path", null_byte_llm) is False


def test_set_setting_rejects_unknown_path_keys(tmp_path):
    config_file = tmp_path / "app_config.json"
    manager = AppConfigManager(config_file=str(config_file))
    
    # Default-Deny: Bất kỳ key nào kết thúc hoặc chứa "_path" nhưng không thuộc whitelist
    assert manager.set_setting("malicious_path", "some_value") is False
    assert manager.set_setting("some_other_path", "some_value") is False
    assert manager.set_setting("path_to_something", "some_value") is False
    
    # Kiểm tra xem các key không được lưu
    assert manager.get_setting("malicious_path") is None
