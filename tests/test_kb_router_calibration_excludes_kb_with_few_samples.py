import pytest
from core.kb_router_calibration import compute_thresholds_with_holdout

def test_kb_router_calibration_excludes_kb_with_few_samples():
    # 400 samples for kb_a -> active
    results_a = [
        {
            "query": f"query_a_{i}",
            "expected_kb": "kb_a",
            "predicted_kb": "kb_a",
            "top1_sim": 0.8,
            "margin": 0.2,
            "correct": True,
        }
        for i in range(400)
    ]
    # 3 samples for kb_b -> should be dropped
    results_b = [
        {
            "query": f"query_b_{i}",
            "expected_kb": "kb_b",
            "predicted_kb": "kb_b",
            "top1_sim": 0.8,
            "margin": 0.2,
            "correct": True,
        }
        for i in range(3)
    ]
    
    results = results_a + results_b
    res = compute_thresholds_with_holdout(results, train_ratio=0.8, seed=42)
    
    # Check dropped count in response
    assert "dropped_samples_count" in res
    assert res["dropped_samples_count"] == 3
    
    # Since active samples are 400 (>= 80), it should still be accepted
    assert res["accept"] is True
    # The active samples size must be 400
    assert res["train_size"] + res["holdout_size"] == 400
