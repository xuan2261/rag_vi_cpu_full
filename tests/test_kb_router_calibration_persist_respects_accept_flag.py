import pytest
from unittest.mock import Mock
from core.kb_router_calibration import persist_thresholds

def test_persist_thresholds_persist_respects_accept_flag():
    cfg = Mock()
    cfg.update_kb_router_thresholds = Mock(return_value=True)
    
    thresholds = {"delta_high": 0.18, "delta_low": 0.06, "abs_floor": 0.30}
    
    # When accept is False, it should not persist
    ok = persist_thresholds(cfg, thresholds, accept=False)
    assert ok is False
    cfg.update_kb_router_thresholds.assert_not_called()
    
    # When accept is True, it should persist
    ok = persist_thresholds(cfg, thresholds, accept=True)
    assert ok is True
    cfg.update_kb_router_thresholds.assert_called_once_with(**thresholds)
