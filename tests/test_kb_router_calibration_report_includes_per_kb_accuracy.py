import pytest
from core.kb_router_calibration import compute_thresholds_with_holdout

def test_kb_router_calibration_report_includes_per_kb_accuracy():
    results = []
    # kb_a: 50 samples, all correct
    for i in range(50):
        results.append({
            "query": f"query_a_{i}",
            "expected_kb": "kb_a",
            "predicted_kb": "kb_a",
            "top1_sim": 0.8,
            "margin": 0.2,
            "correct": True,
        })
    # kb_b: 50 samples, 40 correct, 10 incorrect
    for i in range(50):
        correct = i < 40
        results.append({
            "query": f"query_b_{i}",
            "expected_kb": "kb_b",
            "predicted_kb": "kb_b" if correct else "kb_a",
            "top1_sim": 0.7 if correct else 0.5,
            "margin": 0.15 if correct else 0.05,
            "correct": correct,
        })
        
    res = compute_thresholds_with_holdout(results, train_ratio=0.8, seed=42)
    
    assert "per_kb_accuracy" in res
    assert "kb_a" in res["per_kb_accuracy"]
    assert "kb_b" in res["per_kb_accuracy"]
    
    # Check quantiles
    assert "correct_margin_quantiles" in res
    assert "p25" in res["correct_margin_quantiles"]
    assert "p50" in res["correct_margin_quantiles"]
    assert "p75" in res["correct_margin_quantiles"]
    
    assert "incorrect_top1_quantiles" in res
    
    assert "baseline_accuracy" in res
    assert "holdout_lower_bound" in res
