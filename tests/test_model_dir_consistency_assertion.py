from __future__ import annotations

import sys
from unittest.mock import MagicMock

# Mock faiss
sys.modules['faiss'] = MagicMock()

import pytest
from pathlib import Path
from core.config_values import get_config
import routes.models

def test_RAGConfig_dirs_match_routes_models_globals():
    # Khởi tạo config
    config = get_config()
    
    # Giả lập init_model_dirs giống như lúc startup
    routes.models.init_model_dirs(
        root=config.ROOT,
        models_dir=config.MODELS_DIR,
        llm_dir=config.LLM_MODELS_DIR,
        emb_dir=config.EMBEDDING_MODELS_DIR,
        reranker_dir=config.RERANKER_MODELS_DIR
    )
    
    # Assert matching
    assert routes.models.ROOT == config.ROOT
    assert routes.models.MODELS_DIR == config.MODELS_DIR
    assert routes.models.LLM_MODELS_DIR == config.LLM_MODELS_DIR
    assert routes.models.EMBEDDING_MODELS_DIR == config.EMBEDDING_MODELS_DIR
    assert routes.models.RERANKER_MODELS_DIR == config.RERANKER_MODELS_DIR
