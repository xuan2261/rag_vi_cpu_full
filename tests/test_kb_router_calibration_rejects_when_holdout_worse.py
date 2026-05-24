import pytest
from core.kb_router_calibration import compute_thresholds_with_holdout

def test_rejects_calibration_when_holdout_accuracy_drops():
    # Construct synthetic results:
    # 80 training samples: 75 correct, 5 incorrect -> high training accuracy
    # 20 holdout samples: 5 correct, 15 incorrect -> very bad holdout accuracy
    # Baseline accuracy is the accuracy using default thresholds.
    # In this mock, we can set up results with attributes for margin and top1_sim.
    # We will simulate top1_sim/margin and correctness.
    
    # We want a deterministic set where the train split is high-accuracy but holdout is low-accuracy.
    # Let's create 80 train results (deterministic by expected_kb/query prefix)
    train_results = []
    for i in range(80):
        # Correctly routed: margin high
        train_results.append({
            "query": f"a_train_query_{i:03d}",
            "expected_kb": "kb_a",
            "predicted_kb": "kb_a",
            "top1_sim": 0.8,
            "margin": 0.2,
            "correct": True,
        })
        
    holdout_results = []
    for i in range(20):
        # Incorrectly routed
        holdout_results.append({
            "query": f"z_holdout_query_{i:03d}",
            "expected_kb": "kb_a",
            "predicted_kb": "kb_b",
            "top1_sim": 0.7,
            "margin": 0.05,
            "correct": False,
        })
        
    results = train_results + holdout_results
    
    # Run calibration
    res = compute_thresholds_with_holdout(results, train_ratio=0.8, seed=42)
    
    assert res["accept"] is False
    assert "reject_reason" in res
    assert res["reject_reason"] is not None
    assert res["holdout_accuracy"] < res["train_accuracy"]
