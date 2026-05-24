"""Phase 4 - TDD Step 7: ChitChatGate centroid rebuild and dim-mismatch guard."""
from __future__ import annotations

import pytest
import numpy as np
from core.chitchat_gate import ChitchatGate

class DummyEmbedding:
    def __init__(self, dim: int):
        self.dim = dim
    def encode(self, text: str) -> list:
        # Trả về vector đơn vị có chiều dài dim
        vec = np.zeros(self.dim, dtype=np.float32)
        vec[0] = 1.0
        return vec.tolist()

def test_centroid_is_rebuilt_when_embedding_model_dim_changes():
    config = {
        "threshold": 0.2,
        "samples": ["xin chào", "hello"],
        "keywords": ["chào"],
    }
    
    emb_a = DummyEmbedding(dim=384)
    gate = ChitchatGate(config, embedding_model=emb_a)
    
    assert gate.centroid is not None
    assert gate.centroid.shape[-1] == 384
    
    # Rebuild với model B có dim = 768
    emb_b = DummyEmbedding(dim=768)
    gate.rebuild_centroid(emb_b)
    
    assert gate.centroid is not None
    assert gate.centroid.shape[-1] == 768

def test_is_chitchat_does_not_raise_on_stale_centroid_dim_mismatch():
    config = {
        "threshold": 0.2,
        "samples": ["xin chào", "hello"],
        "keywords": ["chào"],
    }
    
    emb_a = DummyEmbedding(dim=384)
    gate = ChitchatGate(config, embedding_model=emb_a)
    
    # Bỏ qua rebuild, truyền query_embedding có dim=768 (stale centroid dim mismatch)
    query_emb = np.zeros(768, dtype=np.float32)
    query_emb[0] = 1.0
    
    # is_chitchat không được crash và trả về False (defensive)
    result = gate.is_chitchat("hỏi đáp bình thường", query_embedding=query_emb)
    assert result is False
