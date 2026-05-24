"""Phase 02 TDD: test /performance/compare metric_type accepts both tokens_per_sec and tokens_per_second."""
from __future__ import annotations

import pytest


@pytest.mark.parametrize("metric", ["response_time", "tokens_per_sec", "tokens_per_second", "throughput"])
def test_performance_compare_accepts_valid_metrics(auth_client_with_routers, metric):
    # Các metric_type hợp lệ phải qua lớp validation (trả về 200 hoặc 404/empty kết quả thay vì 422)
    r = auth_client_with_routers.post(
        "/performance/compare",
        json={"model_ids": ["model_a", "model_b"], "metric_type": metric}
    )
    # Vì dữ liệu trống nên kết quả rỗng (200), nhưng quan trọng là không bị 422
    assert r.status_code == 200


def test_performance_compare_rejects_invalid_metric(auth_client_with_routers):
    # Metric lạ phải bị chặn 422
    r = auth_client_with_routers.post(
        "/performance/compare",
        json={"model_ids": ["model_a", "model_b"], "metric_type": "invalid_metric_type"}
    )
    assert r.status_code == 422
