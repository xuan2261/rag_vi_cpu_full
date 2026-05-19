"""Phase 03 Cycle 13 — model_metrics SQLite-backed performance tracking.

Replace the per-worker model_performance.json with a SQLite ``model_metrics``
table so all workers contribute to a single aggregate. Aggregation happens in
SQL — workers don't share the in-process tracker dict.

Public surface:
    record_metric(db_path, *, model_id, metric_type, value, context=None,
                  timestamp=None)
    get_aggregate(db_path, model_id, metric_type, *, hours=24) -> dict
        returns {count, avg, p50, p95, last_seen}
    get_recent_samples(db_path, model_id, metric_type, *, limit=100) -> list
"""

from __future__ import annotations

import time

import pytest


@pytest.fixture
def fresh_db(tmp_path):
    from core.shared_store import init_schema

    db = tmp_path / "shared_state.db"
    init_schema(db)
    return db


class TestRecordAndAggregate:
    def test_record_writes_row(self, fresh_db):
        from core.model_metrics_store import (
            get_recent_samples,
            record_metric,
        )

        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="response_time", value=1.2,
        )
        rows = get_recent_samples(
            str(fresh_db), "llm-A", "response_time", limit=10
        )
        assert len(rows) == 1
        assert rows[0]["value"] == 1.2

    def test_aggregate_counts_and_avg(self, fresh_db):
        from core.model_metrics_store import (
            get_aggregate,
            record_metric,
        )

        for v in [1.0, 2.0, 3.0, 4.0, 5.0]:
            record_metric(
                str(fresh_db),
                model_id="llm-A", metric_type="response_time", value=v,
            )
        agg = get_aggregate(str(fresh_db), "llm-A", "response_time", hours=24)
        assert agg["count"] == 5
        assert abs(agg["avg"] - 3.0) < 1e-6
        assert agg["last_seen"] > 0

    def test_aggregate_excludes_other_models(self, fresh_db):
        from core.model_metrics_store import (
            get_aggregate,
            record_metric,
        )

        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="response_time", value=1.0,
        )
        record_metric(
            str(fresh_db),
            model_id="llm-B", metric_type="response_time", value=10.0,
        )
        agg_a = get_aggregate(str(fresh_db), "llm-A", "response_time")
        assert agg_a["count"] == 1
        assert agg_a["avg"] == 1.0

    def test_aggregate_excludes_other_metric_types(self, fresh_db):
        from core.model_metrics_store import (
            get_aggregate,
            record_metric,
        )

        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="response_time", value=1.0,
        )
        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="tokens_per_sec", value=42.0,
        )
        agg = get_aggregate(str(fresh_db), "llm-A", "response_time")
        assert agg["count"] == 1
        assert agg["avg"] == 1.0


class TestTimeWindow:
    def test_hours_window_excludes_old(self, fresh_db):
        from core.model_metrics_store import (
            get_aggregate,
            record_metric,
        )

        old = time.time() - 48 * 3600
        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="response_time", value=99.0,
            timestamp=old,
        )
        record_metric(
            str(fresh_db),
            model_id="llm-A", metric_type="response_time", value=1.0,
        )
        agg = get_aggregate(str(fresh_db), "llm-A", "response_time", hours=24)
        assert agg["count"] == 1
        assert agg["avg"] == 1.0


class TestEmptyAggregate:
    def test_no_samples_returns_zero_counts(self, fresh_db):
        from core.model_metrics_store import get_aggregate

        agg = get_aggregate(str(fresh_db), "missing-model", "response_time")
        assert agg["count"] == 0
        assert agg["avg"] == 0.0
        assert agg["last_seen"] is None


class TestPercentiles:
    def test_p95_within_bounds(self, fresh_db):
        from core.model_metrics_store import (
            get_aggregate,
            record_metric,
        )

        for v in range(1, 101):
            record_metric(
                str(fresh_db),
                model_id="llm-A", metric_type="response_time", value=float(v),
            )
        agg = get_aggregate(str(fresh_db), "llm-A", "response_time", hours=24)
        assert 90.0 <= agg["p95"] <= 100.0
        assert agg["p50"] == 50.0 or abs(agg["p50"] - 50.5) < 1.0
