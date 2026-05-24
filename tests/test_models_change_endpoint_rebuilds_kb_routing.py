"""Phase 4 - TDD Step 9: Verify /models/change endpoint rebuilds KB routing components."""
from __future__ import annotations

import pytest
import os
import json
from fastapi.testclient import TestClient
from pathlib import Path
from routes.state import init_app_state, AppState
from core.kb_descriptor import DescriptorBuilder
from tests.test_kb_router import FakeEmbedding, FakeManager
from core.chitchat_gate import ChitchatGate

class MockEmbeddingModel:
    def __init__(self, dim: int = 768):
        self.dim = dim
    def encode(self, text: str) -> list:
        return [0.1] * self.dim

def test_swap_embedding_model_rebuilds_kb_router_with_new_hash(tmp_path, admin_token, monkeypatch):
    # Dựng thư mục models giả
    emb_base = tmp_path / "models_emb"
    emb_base.mkdir()
    
    # Model cũ
    model_old = emb_base / "model_old"
    model_old.mkdir()
    (model_old / "config.json").write_text('{"model_type": "bert"}', encoding="utf-8")
    hash_old = DescriptorBuilder.compute_embedding_model_hash(str(model_old))
    
    # Model mới
    model_new = emb_base / "model_new"
    model_new.mkdir()
    (model_new / "config.json").write_text('{"model_type": "roberta"}', encoding="utf-8")
    hash_new = DescriptorBuilder.compute_embedding_model_hash(str(model_new))
    
    # Setup AppState
    AppState.reset()
    state = init_app_state()
    state.set_current_emb_path(str(model_old))
    
    # Mock embedding loaders
    fake_emb_old = MockEmbeddingModel(dim=384)
    fake_emb_new = MockEmbeddingModel(dim=768)
    
    current_emb = fake_emb_old
    def mock_emb_loader(path=None):
        nonlocal current_emb
        if path and "model_new" in path:
            current_emb = fake_emb_new
        elif path and "model_old" in path:
            current_emb = fake_emb_old
        return current_emb
        
    state.set_emb_loader(mock_emb_loader)
    state.set_kb_manager(FakeManager({}))
    
    # Wire KBRouter và ChitChatGate ban đầu
    from core.kb_router import KBRouter, set_kb_router
    router = KBRouter(fake_emb_old, state.kb_manager, current_embedding_model_hash=hash_old)
    state.set_kb_router(router)
    set_kb_router(router)
    
    gate_config = {
        "threshold": 0.2,
        "samples": ["hello", "hi"],
        "keywords": ["chao"],
    }
    gate = ChitchatGate(gate_config, embedding_model=fake_emb_old)
    state.set_chitchat_gate(gate)
    
    # Assert ban đầu
    assert state.kb_router.current_embedding_model_hash == hash_old
    assert state.chitchat_gate.centroid.shape[-1] == 384
    
    # Cấu hình routes.models directories
    import routes.models as routes_models
    routes_models.EMBEDDING_MODELS_DIR = emb_base
    
    # Setup TestClient FastAPI
    from core.app_factory import create_app
    monkeypatch.setenv("HVHQ_ADMIN_TOKEN", admin_token)
    app = create_app(test_mode=True)
    
    # Đăng ký router models thủ công để test
    app.include_router(routes_models.router)
    
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {admin_token}"}
    
    # Gửi request đổi model sang model_new
    payload = {
        "model_type": "embedding",
        "model_path": str(model_new),
    }
    
    response = client.post("/models/change", json=payload, headers=headers)
    assert response.status_code == 200
    
    # Assert sau khi đổi: router hash đã thay đổi và gate centroid được rebuild theo dim=768
    assert state.kb_router.current_embedding_model_hash == hash_new
    assert state.chitchat_gate.centroid.shape[-1] == 768
