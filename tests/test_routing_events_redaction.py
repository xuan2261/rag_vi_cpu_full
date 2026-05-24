from __future__ import annotations

import os
import time
import hashlib
import hmac
import pytest
from unittest.mock import patch, Mock
from core.routing_events import (
    record_routing_decided,
    get_routing_events,
    clear_routing_events,
    record_routing_overridden,
    record_disambiguation_resolved,
)

# Reset environment variables before tests
@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("ROUTING_EVENTS_STORE_RAW_QUERIES", raising=False)
    monkeypatch.delenv("ROUTING_EVENTS_REDACT_KB", raising=False)
    clear_routing_events()
    # Force reload of store flags in module state if any,
    # but we can also use internal setters if we implement them
    from core import routing_events
    routing_events._STORE_RAW_QUERIES = False
    routing_events._REDACT_KB = False
    yield

def test_record_routing_decided_redacts_query_by_default():
    # Step 1: Ensure raw query is redacted and stored as hash, and no raw query is stored
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[("kb_a", 0.9)],
        query="my secret query about salaries"
    )
    events = get_routing_events()
    assert len(events) == 1
    assert "query" not in events[0]
    assert "query_raw" not in events[0]
    assert events[0]["query_redacted"]["len"] == len("my secret query about salaries")
    assert len(events[0]["query_redacted"]["sha256_16"]) == 16

def test_routing_events_uses_hmac_with_process_secret_not_bare_sha256():
    # Step 2.5: HMAC, not bare SHA-256
    query = "hello"
    bare = hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]
    
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query=query
    )
    events = get_routing_events()
    assert events[0]["query_redacted"]["sha256_16"] != bare
    
    # Reloading/rotating process secret should change the digest
    from core import routing_events
    old_secret = routing_events._PROCESS_SECRET
    routing_events._PROCESS_SECRET = b"another_ephemeral_process_secret"
    
    clear_routing_events()
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query=query
    )
    events2 = get_routing_events()
    assert events2[0]["query_redacted"]["sha256_16"] != events[0]["query_redacted"]["sha256_16"]
    
    # Restore original secret
    routing_events._PROCESS_SECRET = old_secret

def test_session_id_always_stored_as_hash():
    # Step 3: session_id always stored as session_id_hash, never raw
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        session_id="user-uuid-1234"
    )
    events = get_routing_events()
    assert len(events) == 1
    assert "session_id" not in events[0]
    assert "session_id_raw" not in events[0]
    assert len(events[0]["session_id_hash"]) == 16

def test_routing_events_kb_redacted_when_redact_kb_env_set(monkeypatch):
    # Step 4.5: KB redacted when env flag set
    from core import routing_events
    routing_events._REDACT_KB = True
    
    record_routing_decided(
        kb="executive_compensation_kb",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
    )
    events = get_routing_events()
    assert len(events) == 1
    assert events[0]["kb"] != "executive_compensation_kb"
    assert len(events[0]["kb"]) == 16

def test_raw_storage_requires_env_flag():
    # Step 5: ROUTING_EVENTS_STORE_RAW_QUERIES=1 stores raw fields
    from core import routing_events
    routing_events._STORE_RAW_QUERIES = True
    
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query="my secret query",
        session_id="session_uuid"
    )
    # When include_raw=True, we should get raw keys
    events_raw = get_routing_events(include_raw=True)
    assert len(events_raw) == 1
    assert events_raw[0]["query_raw"] == "my secret query"
    assert events_raw[0]["session_id_raw"] == "session_uuid"
    
    # But get_routing_events(include_raw=False) still strips them
    events_stripped = get_routing_events(include_raw=False)
    assert "query_raw" not in events_stripped[0]
    assert "session_id_raw" not in events_stripped[0]

def test_events_evicted_after_max_age(monkeypatch):
    # Step 7: Events older than 7 days are evicted on next push
    from core import routing_events
    
    with patch("core.routing_events.time.time") as mock_time:
        mock_time.return_value = 1000.0
        record_routing_decided(kb="a", mode="silent", confidence=0.8, margin=0.1, top3=[])
        
        # Move forward 8 days (7 * 86400 = 604800 seconds)
        mock_time.return_value = 1000.0 + 8 * 86400
        # Pushing a new event triggers eviction of stale ones
        record_routing_decided(kb="b", mode="silent", confidence=0.8, margin=0.1, top3=[])
        
    events = get_routing_events()
    assert len(events) == 1
    # Only the new event (b) remains
    # Since kb could be redacted if flag was set, we can check by index or length
    # but since cleanly reset in autouse clean_env fixture, _REDACT_KB is False, so kb is verbatim
    assert events[0]["kb"] == "b"

def test_routing_events_evicts_legacy_events_without_epoch():
    # Step 7.2: Evicts legacy events without epoch (epoch defaults to 0)
    from core import routing_events
    
    # Manually inject legacy event lacking epoch
    routing_events._push({
        "type": "routing_decided",
        "timestamp": "legacy_time",
        "kb": "legacy_kb",
        "mode": "silent",
        "confidence": 0.8,
        "margin": 0.1,
        "top3": [],
    })
    
    # Record a new event at current time
    record_routing_decided(kb="new_kb", mode="silent", confidence=0.9, margin=0.2, top3=[])
    
    events = get_routing_events()
    assert len(events) == 1
    assert events[0]["kb"] == "new_kb"

def test_get_routing_events_strips_raw_when_flag_off():
    # Step 9: Strips raw fields defensively when get_routing_events is called even if _STORE_RAW_QUERIES was True
    from core import routing_events
    routing_events._STORE_RAW_QUERIES = True
    
    record_routing_decided(
        kb="kb_a",
        mode="silent",
        confidence=0.9,
        margin=0.2,
        top3=[],
        query="my secret query",
    )
    
    # Now set store raw queries flag to False, and fetch events
    routing_events._STORE_RAW_QUERIES = False
    events = get_routing_events(include_raw=True) # even if requested, should strip since global flag is off
    assert len(events) == 1
    assert "query_raw" not in events[0]
