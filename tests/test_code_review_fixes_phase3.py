import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core.search import normalize_scores

def test_normalize_scores_normal():
    scores = {1: 10.0, 2: 20.0, 3: 30.0}
    normalized = normalize_scores(scores)
    assert normalized[1] == 0.0
    assert normalized[2] == 0.5
    assert normalized[3] == 1.0

def test_normalize_scores_same_value():
    scores = {1: 10.0, 2: 10.0}
    normalized = normalize_scores(scores)
    # Protection against zero division should result in 1.0 for all
    assert normalized[1] == 1.0
    assert normalized[2] == 1.0

def test_normalize_scores_empty():
    assert normalize_scores({}) == {}

if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main(["-v", __file__]))
