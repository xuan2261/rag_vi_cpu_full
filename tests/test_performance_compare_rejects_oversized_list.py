"""Phase 02 TDD: test /performance/compare rejects model lists over 10 elements."""
from __future__ import annotations

import pytest


def test_performance_compare_rejects_list_over_10(auth_client_with_routers):
    # Danh sách model_ids > 10 phần tử phải bị chặn 422 (chống DoS)
    oversized_list = [f"model_{i}" for i in range(11)]
    r = auth_client_with_routers.post(
        "/performance/compare",
        json={"model_ids": oversized_list, "metric_type": "response_time"}
    )
    assert r.status_code == 422


def test_performance_compare_rejects_list_under_2(auth_client_with_routers):
    # Danh sách model_ids < 2 phần tử phải bị chặn 422 (không đủ đối chiếu)
    r = auth_client_with_routers.post(
        "/performance/compare",
        json={"model_ids": ["model_1"], "metric_type": "response_time"}
    )
    assert r.status_code == 422
