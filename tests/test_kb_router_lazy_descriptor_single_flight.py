import pytest
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch
from core.kb_router import KBRouter

def test_lazy_descriptor_single_flight():
    # Test that 10 concurrent requests only call encode once
    mock_emb = Mock()
    
    # We will block the encode for 100ms to allow concurrent threads to enter the single-flight
    def slow_encode(text):
        time.sleep(0.1)
        return [0.1, 0.2]
        
    mock_emb.encode.side_effect = slow_encode
    
    mock_mgr = Mock()
    mock_mgr.get_descriptor.return_value = {
        "go_live": True,
        "embedding_model_hash": "HASH_TEST",
        "descriptor_vector": None,  # Trigger lazy encode
    }
    mock_mgr.get_kb_info.return_value = {
        "metadata": {
            "name": "kb_a",
            "display_name": "KB A",
            "description": "Desc A",
            "created_at": "2026-05-18",
            "updated_at": "2026-05-18",
            "embedding_model_name": "emb",
            "embedding_model_path": "path",
            "embedding_model_hash": "HASH_TEST",
            "embedding_dimension": 2,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
        }
    }
    mock_mgr.list_kbs.return_value = ["kb_a"]
    
    router = KBRouter(
        mock_emb,
        mock_mgr,
        current_embedding_model_hash="HASH_TEST"
    )
    router._is_stale_hash = Mock(return_value=False)
    
    # Run 10 threads concurrently calling _ensure_descriptor_vector
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [
            executor.submit(router._ensure_descriptor_vector, "kb_a", 2)
            for _ in range(10)
        ]
        results = [f.result() for f in futures]
        
    # All threads should get the same non-None vector
    assert all(r is not None for r in results)
    # mock_emb.encode should be called exactly once
    assert mock_emb.encode.call_count == 1

def test_lazy_descriptor_inflight_evicted_on_encode_exception():
    # Test that if encode raises an exception, the in-flight key is popped so the next caller can retry
    mock_emb = Mock()
    mock_emb.encode.side_effect = [
        ValueError("simulated encode error"), # 1st call fails
        [0.3, 0.4],                          # 2nd call succeeds
    ]
    
    mock_mgr = Mock()
    mock_mgr.get_descriptor.return_value = {
        "go_live": True,
        "embedding_model_hash": "HASH_TEST",
        "descriptor_vector": None,
    }
    mock_mgr.get_kb_info.return_value = {
        "metadata": {
            "name": "kb_a",
            "display_name": "KB A",
            "description": "Desc A",
            "created_at": "2026-05-18",
            "updated_at": "2026-05-18",
            "embedding_model_name": "emb",
            "embedding_model_path": "path",
            "embedding_model_hash": "HASH_TEST",
            "embedding_dimension": 2,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
        }
    }
    mock_mgr.list_kbs.return_value = ["kb_a"]
    
    router = KBRouter(
        mock_emb,
        mock_mgr,
        current_embedding_model_hash="HASH_TEST"
    )
    router._is_stale_hash = Mock(return_value=False)
    
    # 1st call raises ValueError
    with pytest.raises(ValueError, match="simulated encode error"):
        router._ensure_descriptor_vector("kb_a", 2)
        
    # 2nd call should succeed, verifying that the in-flight key was cleared
    vec = router._ensure_descriptor_vector("kb_a", 2)
    assert vec is not None
    assert mock_emb.encode.call_count == 2

def test_lazy_descriptor_inflight_evicted_on_timeout():
    # Test that if encode hangs, the waiter times out, and the in-flight key is evicted
    mock_emb = Mock()
    
    evt = threading.Event()
    def hang_encode(text):
        evt.wait()  # Block until signaled
        return [0.1, 0.2]
        
    mock_emb.encode.side_effect = hang_encode
    
    mock_mgr = Mock()
    mock_mgr.get_descriptor.return_value = {
        "go_live": True,
        "embedding_model_hash": "HASH_TEST",
        "descriptor_vector": None,
    }
    mock_mgr.get_kb_info.return_value = {
        "metadata": {
            "name": "kb_a",
            "display_name": "KB A",
            "description": "Desc A",
            "created_at": "2026-05-18",
            "updated_at": "2026-05-18",
            "embedding_model_name": "emb",
            "embedding_model_path": "path",
            "embedding_model_hash": "HASH_TEST",
            "embedding_dimension": 2,
            "total_documents": 0,
            "total_chunks": 0,
            "total_size_bytes": 0,
        }
    }
    mock_mgr.list_kbs.return_value = ["kb_a"]
    
    router = KBRouter(
        mock_emb,
        mock_mgr,
        current_embedding_model_hash="HASH_TEST"
    )
    router._is_stale_hash = Mock(return_value=False)
    
    # We patch the timeout limit to 0.05 seconds
    with patch("core.kb_router._LAZY_TIMEOUT", 0.05):
        # We start the first call (producer) in a background thread
        t1 = threading.Thread(target=router._ensure_descriptor_vector, args=("kb_a", 2))
        t1.start()
        
        # Give t1 a moment to register in _inflight and enter encode
        time.sleep(0.02)
        
        # Second call (waiter) on main thread should enter waiter mode, wait for 0.05s and timeout
        vec = router._ensure_descriptor_vector("kb_a", 2)
        assert vec is None
        
        # Signal producer to finish and wait for it
        evt.set()
        t1.join()
        
        # Check that subsequent call can retry (i.e. inflight was cleared)
        mock_emb.encode.side_effect = None
        mock_emb.encode.return_value = [0.5, 0.6]
        
        vec2 = router._ensure_descriptor_vector("kb_a", 2)
        assert vec2 is not None
