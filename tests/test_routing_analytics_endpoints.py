"""Phase 10 — routing events + analytics endpoints (TDD red phase).

Backend half of Phase 10. Frontend (badge UI, disambiguation modal, charts)
ships in a follow-up that requires manual browser verification.
"""

from __future__ import annotations


# ---------- structured event store ----------


def test_record_routing_decided_event_persists_required_fields():
    from core.routing_events import (
        clear_routing_events,
        get_routing_events,
        record_routing_decided,
    )

    clear_routing_events()
    record_routing_decided(
        kb="kb_a", mode="silent", confidence=0.65, margin=0.20,
        top3=[("kb_a", 0.65), ("kb_b", 0.45)], session_id="s1",
    )
    events = get_routing_events()
    assert len(events) == 1
    e = events[0]
    assert e["type"] == "routing_decided"
    assert e["kb"] == "kb_a"
    assert e["mode"] == "silent"
    assert e["confidence"] == 0.65
    assert e["margin"] == 0.20
    assert e["top3"] == [("kb_a", 0.65), ("kb_b", 0.45)]
    assert "timestamp" in e


def test_record_routing_overridden_event_persists_user_choice():
    from core.routing_events import (
        clear_routing_events,
        get_routing_events,
        record_routing_overridden,
    )

    clear_routing_events()
    record_routing_overridden(
        original_kb="kb_a", user_kb="kb_b", session_id="s1"
    )
    events = get_routing_events()
    assert len(events) == 1
    assert events[0]["type"] == "routing_overridden"
    assert events[0]["original_kb"] == "kb_a"
    assert events[0]["user_kb"] == "kb_b"


def test_record_crag_retry_event():
    from core.routing_events import (
        clear_routing_events,
        get_routing_events,
        record_crag_retry,
    )

    clear_routing_events()
    record_crag_retry(
        original_kb="kb_a", retry_kb="kb_b",
        original_score=0.10, retry_score=0.45, session_id="s1",
    )
    events = get_routing_events()
    assert events[0]["type"] == "crag_retry"
    assert events[0]["original_kb"] == "kb_a"
    assert events[0]["retry_kb"] == "kb_b"
    assert events[0]["original_score"] == 0.10
    assert events[0]["retry_score"] == 0.45


def test_record_disambiguation_resolved_event():
    from core.routing_events import (
        clear_routing_events,
        get_routing_events,
        record_disambiguation_resolved,
    )

    clear_routing_events()
    record_disambiguation_resolved(
        presented_options=["kb_a", "kb_b"], user_choice="kb_b", session_id="s1"
    )
    events = get_routing_events()
    assert events[0]["type"] == "disambiguation_resolved"
    assert events[0]["user_choice"] == "kb_b"
    assert events[0]["presented_options"] == ["kb_a", "kb_b"]


def test_event_store_is_capped_to_max_size():
    from core.routing_events import (
        ROUTING_EVENTS_MAX,
        clear_routing_events,
        get_routing_events,
        record_routing_decided,
    )

    clear_routing_events()
    over = ROUTING_EVENTS_MAX + 50
    for i in range(over):
        record_routing_decided(
            kb=f"kb_{i % 3}", mode="silent", confidence=0.5, margin=0.1,
            top3=[(f"kb_{i % 3}", 0.5)], session_id="s1",
        )
    events = get_routing_events()
    assert len(events) == ROUTING_EVENTS_MAX


# ---------- analytics endpoints ----------


def test_routing_distribution_endpoint_returns_kb_counts(auth_client_with_routers):
    from core.routing_events import clear_routing_events, record_routing_decided

    clear_routing_events()
    for kb in ("kb_a", "kb_a", "kb_b"):
        record_routing_decided(
            kb=kb, mode="silent", confidence=0.5, margin=0.1,
            top3=[(kb, 0.5)], session_id="s1",
        )

    resp = auth_client_with_routers.get("/api/analytics/routing/distribution")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    counts = {row["kb"]: row["count"] for row in body["distribution"]}
    assert counts["kb_a"] == 2
    assert counts["kb_b"] == 1


def test_routing_distribution_includes_mode_breakdown(auth_client_with_routers):
    from core.routing_events import clear_routing_events, record_routing_decided

    clear_routing_events()
    for mode in ("silent", "silent", "badge", "rerank_tiebreak"):
        record_routing_decided(
            kb="kb_a", mode=mode, confidence=0.5, margin=0.1,
            top3=[("kb_a", 0.5)], session_id="s1",
        )

    resp = auth_client_with_routers.get("/api/analytics/routing/distribution")
    assert resp.status_code == 200
    by_mode = resp.json()["by_mode"]
    assert by_mode["silent"] == 2
    assert by_mode["badge"] == 1
    assert by_mode["rerank_tiebreak"] == 1


def test_routing_distribution_requires_admin(client_with_routers):
    resp = client_with_routers.get("/api/analytics/routing/distribution")
    assert resp.status_code in (401, 403)


def test_override_rate_endpoint_computes_ratio(auth_client_with_routers):
    from core.routing_events import (
        clear_routing_events,
        record_routing_decided,
        record_routing_overridden,
    )

    clear_routing_events()
    for _ in range(8):
        record_routing_decided(
            kb="kb_a", mode="silent", confidence=0.5, margin=0.1,
            top3=[("kb_a", 0.5)], session_id="s1",
        )
    for _ in range(2):
        record_routing_overridden(
            original_kb="kb_a", user_kb="kb_b", session_id="s1"
        )

    resp = auth_client_with_routers.get("/api/analytics/routing/override-rate")
    assert resp.status_code == 200
    body = resp.json()
    assert body["routings"] == 8
    assert body["overrides"] == 2
    assert abs(body["override_rate"] - 0.25) < 1e-9


def test_override_rate_endpoint_handles_zero_routings(auth_client_with_routers):
    from core.routing_events import clear_routing_events

    clear_routing_events()
    resp = auth_client_with_routers.get("/api/analytics/routing/override-rate")
    assert resp.status_code == 200
    body = resp.json()
    assert body["routings"] == 0
    assert body["override_rate"] == 0.0


def test_crag_retry_rate_endpoint(auth_client_with_routers):
    from core.routing_events import (
        clear_routing_events,
        record_crag_retry,
        record_routing_decided,
    )

    clear_routing_events()
    for _ in range(10):
        record_routing_decided(
            kb="kb_a", mode="silent", confidence=0.5, margin=0.1,
            top3=[("kb_a", 0.5)], session_id="s1",
        )
    for _ in range(3):
        record_crag_retry(
            original_kb="kb_a", retry_kb="kb_b",
            original_score=0.10, retry_score=0.45, session_id="s1",
        )

    resp = auth_client_with_routers.get("/api/analytics/routing/crag-retry-rate")
    assert resp.status_code == 200
    body = resp.json()
    assert body["routings"] == 10
    assert body["retries"] == 3
    assert abs(body["retry_rate"] - 0.3) < 1e-9


def test_confidence_timeline_returns_buckets(auth_client_with_routers):
    from core.routing_events import clear_routing_events, record_routing_decided

    clear_routing_events()
    for conf in (0.30, 0.45, 0.50, 0.65, 0.85):
        record_routing_decided(
            kb="kb_a", mode="silent", confidence=conf, margin=0.1,
            top3=[("kb_a", conf)], session_id="s1",
        )

    resp = auth_client_with_routers.get("/api/analytics/routing/confidence-timeline")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 5
    points = body["points"]
    assert len(points) == 5
    assert all("timestamp" in p and "confidence" in p for p in points)


def test_mismatched_queries_endpoint(auth_client_with_routers):
    from core.routing_events import (
        clear_routing_events,
        record_routing_decided,
        record_routing_overridden,
    )

    clear_routing_events()
    record_routing_decided(
        kb="kb_a", mode="silent", confidence=0.5, margin=0.1,
        top3=[("kb_a", 0.5)], session_id="s1", query="what is X",
    )
    record_routing_overridden(
        original_kb="kb_a", user_kb="kb_b", session_id="s1",
        query="what is X",
    )

    resp = auth_client_with_routers.get("/api/analytics/routing/mismatched-queries")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] >= 1
    rows = body["mismatched"]
    assert any(
        "query" not in r
        and r.get("query_redacted", {}).get("len") == len("what is X")
        and len(r.get("query_redacted", {}).get("sha256_16", "")) == 16
        and r.get("auto_kb") == "kb_a"
        and r.get("user_kb") == "kb_b"
        for r in rows
    )
