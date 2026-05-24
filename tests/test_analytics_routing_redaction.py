from __future__ import annotations

import pytest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from core.routing_events import record_routing_decided, record_routing_overridden, clear_routing_events
from routes.state import get_app_state

@pytest.fixture(autouse=True)
def clean_routing():
    clear_routing_events()
    from core import routing_events
    routing_events._STORE_RAW_QUERIES = False
    routing_events._REDACT_KB = False
    yield
    clear_routing_events()

def test_analytics_routing_confidence_timeline_endpoint_redacted_response(auth_client_with_routers):
    # Record some routing decisions
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query="my secret question"
    )
    
    resp = auth_client_with_routers.get("/api/analytics/routing/confidence-timeline")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["count"] == 1
    assert "query" not in data["points"][0]
    assert data["points"][0]["query_redacted"]["len"] == len("my secret question")
    assert len(data["points"][0]["query_redacted"]["sha256_16"]) == 16

def test_analytics_routing_mismatched_queries_endpoint_redacted_response(auth_client_with_routers):
    # Record matching decided and overridden events
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query="my secret query",
        session_id="sess_1"
    )
    record_routing_overridden(
        original_kb="kb_a",
        user_kb="kb_b",
        query="my secret query",
        session_id="sess_1"
    )
    
    resp = auth_client_with_routers.get("/api/analytics/routing/mismatched-queries")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["count"] == 1
    assert "query" not in data["mismatched"][0]
    assert data["mismatched"][0]["query_redacted"]["len"] == len("my secret query")
    assert len(data["mismatched"][0]["query_redacted"]["sha256_16"]) == 16
    assert data["mismatched"][0]["auto_kb"] == "kb_a"
    assert data["mismatched"][0]["user_kb"] == "kb_b"
