import pytest
from core.kb_router_calibration import compute_thresholds_with_holdout

def test_skip_calibration_when_total_below_80():
    # Only 60 results in total
    results = [
        {
            "query": f"query_{i}",
            "expected_kb": "kb_a",
            "predicted_kb": "kb_a",
            "top1_sim": 0.8,
            "margin": 0.2,
            "correct": True,
        }
        for i in range(60)
    ]
    
    res = compute_thresholds_with_holdout(results, train_ratio=0.8, seed=42)
    
    assert res["accept"] is False
    assert "insufficient" in res["reject_reason"].lower()
    
    # Thresholds should fall back to defaults
    from core.kb_router import DEFAULT_DELTA_HIGH, DEFAULT_DELTA_LOW, DEFAULT_ABS_FLOOR
    assert res["thresholds"]["delta_high"] == DEFAULT_DELTA_HIGH
    assert res["thresholds"]["delta_low"] == DEFAULT_DELTA_LOW
    assert res["thresholds"]["abs_floor"] == DEFAULT_ABS_FLOOR
