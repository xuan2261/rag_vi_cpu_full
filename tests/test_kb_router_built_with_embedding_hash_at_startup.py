"""Phase 4 - TDD Step 1: Verify KBRouter built with embedding hash at startup."""
from __future__ import annotations

import pytest
from pathlib import Path
from routes.state import init_app_state, AppState
from core.kb_descriptor import DescriptorBuilder
from tests.test_kb_router import FakeEmbedding, FakeManager

def test_router_has_non_none_hash_after_init(tmp_path):
    # Dựng một tệp config.json giả lập để compute_embedding_model_hash trả về một md5 hash thật sự
    emb_dir = tmp_path / "fake_emb_model"
    emb_dir.mkdir()
    config_file = emb_dir / "config.json"
    config_file.write_text('{"model_type": "bert"}', encoding="utf-8")
    
    # Tính toán hash mong muốn
    expected_hash = DescriptorBuilder.compute_embedding_model_hash(str(emb_dir))
    assert expected_hash != "unknown"
    assert len(expected_hash) == 32  # MD5 length
    
    # Reset singleton AppState để tránh ảnh hưởng bởi test khác
    AppState.reset()
    
    # Dựng mock loader
    fake_emb = FakeEmbedding({"query": [1, 0]})
    def mock_emb_loader(path=None):
        return fake_emb

    # Khởi tạo AppState
    state = init_app_state(
        emb_loader=mock_emb_loader,
        kb_manager=FakeManager({}),
        current_emb_path=str(emb_dir),
    )
    
    # Assertions
    assert state.kb_router is not None
    assert state.kb_router.current_embedding_model_hash is not None
    assert state.kb_router.current_embedding_model_hash == expected_hash
