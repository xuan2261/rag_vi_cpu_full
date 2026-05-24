"""Phase 4 - TDD Step 11: state build logs errors (not silent)."""
from __future__ import annotations

import pytest
import logging
from unittest.mock import MagicMock, patch
from routes.state import AppState, init_app_state

def test_kb_router_build_failure_logged_with_traceback(caplog):
    AppState.reset()
    
    # Mock embedding loader and kb_manager
    mock_emb_loader = MagicMock()
    mock_emb_loader.return_value = MagicMock()
    mock_kb_manager = MagicMock()
    
    # Patch KBRouter.__init__ to raise an exception
    with patch("core.kb_router.KBRouter.__init__", side_effect=ValueError("Mocked KBRouter build error")):
        with caplog.at_level(logging.ERROR):
            state = init_app_state(
                emb_loader=mock_emb_loader,
                kb_manager=mock_kb_manager,
                current_emb_path="some/mocked/path",
            )
            
    # Startup must not crash, and state.kb_router should remain None
    assert state.kb_router is None
    
    # Verify that an error was logged with "KBRouter build failed"
    error_logs = [record for record in caplog.records if record.levelname == "ERROR"]
    assert len(error_logs) >= 1
    assert "KBRouter build failed" in error_logs[0].message
    assert error_logs[0].exc_info is not None  # verifies exc_info=True was passed
