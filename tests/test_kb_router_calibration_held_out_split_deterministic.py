import pytest
from core.kb_router_calibration import split_train_holdout

def test_split_train_holdout_deterministic():
    results = [
        {"expected_kb": f"kb_{i % 3}", "query": f"query_{i}", "margin": 0.1 + (i % 5) * 0.05}
        for i in range(100)
    ]
    
    # Run split twice with same seed
    train1, holdout1 = split_train_holdout(results, train_ratio=0.8, seed=42)
    train2, holdout2 = split_train_holdout(results, train_ratio=0.8, seed=42)
    
    assert train1 == train2
    assert holdout1 == holdout2
    
    # Assert sizes: 80% split
    assert len(train1) == 80
    assert len(holdout1) == 20
    
    # Confirm they don't overlap
    train_queries = {r["query"] for r in train1}
    holdout_queries = {r["query"] for r in holdout1}
    assert len(train_queries.intersection(holdout_queries)) == 0
