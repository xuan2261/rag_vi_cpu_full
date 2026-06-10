"""Routing analytics endpoints whose source events are not yet emitted in
production must advertise that they are not instrumented, so an admin does not
read a "0.0 override rate" / empty mismatch list as a real, measured signal."""
from __future__ import annotations


def test_override_rate_reports_not_instrumented(auth_client_with_routers):
    r = auth_client_with_routers.get("/api/analytics/routing/override-rate")
    assert r.status_code == 200
    assert r.json()["instrumented"] is False


def test_crag_retry_rate_reports_not_instrumented(auth_client_with_routers):
    r = auth_client_with_routers.get("/api/analytics/routing/crag-retry-rate")
    assert r.status_code == 200
    assert r.json()["instrumented"] is False


def test_mismatched_queries_reports_not_instrumented(auth_client_with_routers):
    r = auth_client_with_routers.get("/api/analytics/routing/mismatched-queries")
    assert r.status_code == 200
    assert r.json()["instrumented"] is False


def test_routing_distribution_stays_instrumented(auth_client_with_routers):
    # /distribution is driven by routing_decided events, which ARE emitted,
    # so it must not be marked not-instrumented.
    r = auth_client_with_routers.get("/api/analytics/routing/distribution")
    assert r.status_code == 200
    assert r.json().get("instrumented", True) is True
