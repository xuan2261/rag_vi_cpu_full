import sys
from unittest.mock import MagicMock, patch
import pytest

# Fake module sentence_transformers trước khi load_emb thực hiện import
mock_sentence_transformers = MagicMock()
sys.modules["sentence_transformers"] = mock_sentence_transformers

from core.model_initializer import load_emb

@patch("core.model_initializer.normalize_embedding_model_path")
@patch("core.model_initializer.Path")
def test_failed_reload_keeps_previous_cache(mock_path_class, mock_normalize):
    # Cấu hình mock cho normalize_embedding_model_path
    mock_normalize.side_effect = lambda p: p
    
    # Cấu hình mock cho Path
    mock_path = MagicMock()
    mock_path.exists.return_value = True
    mock_path.is_dir.return_value = False
    mock_path.name = "mock_model"
    mock_path_class.return_value = mock_path
    
    # Tạo các instance mock cho SentenceTransformer
    mock_model_1 = MagicMock()
    
    # Thiết lập side_effect cho SentenceTransformer class trong mock module
    # Gọi lần 1 trả về mock_model_1, gọi lần 2 ném lỗi OOM
    mock_sentence_transformers.SentenceTransformer.side_effect = [mock_model_1, RuntimeError("OOM")]
    
    # Reset các biến cache toàn cục
    import core.model_initializer
    core.model_initializer._emb_cache = None
    core.model_initializer._current_emb_path = ""
    
    # 1. Tải lần đầu thành công
    emb1 = load_emb("path1")
    assert emb1 == mock_model_1
    assert core.model_initializer._emb_cache == mock_model_1
    assert core.model_initializer._current_emb_path == "path1"
    
    # 2. Tải lần hai với path2 bị thất bại (OOM)
    with pytest.raises(RuntimeError) as exc_info:
        load_emb("path2")
    assert "OOM" in str(exc_info.value)
    
    # 3. Xác minh cache cũ vẫn được khôi phục nguyên vẹn và không bị brick
    assert core.model_initializer._emb_cache == mock_model_1
    assert core.model_initializer._current_emb_path == "path1"
    
    # Gọi lại với path1 sẽ lập tức trả về cache mà không gọi SentenceTransformer nữa
    emb_retry = load_emb("path1")
    assert emb_retry == mock_model_1
