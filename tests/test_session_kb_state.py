"""Phase 6 — session-lock + topic-shift detection tests."""

from __future__ import annotations

import time

import numpy as np
import pytest


def _store(ttl_minutes: int = 30):
    from core.session_kb_state import SessionKBStore

    return SessionKBStore(ttl_minutes=ttl_minutes)


def _silent_update(store, sid: str, kb: str, vec):
    from core.kb_router import RoutingMode

    store.update(sid, kb, RoutingMode.SILENT, np.asarray(vec, dtype=np.float32))


def test_get_unknown_session_returns_none():
    assert _store().get("missing") is None


def test_update_creates_state_for_new_session():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    state = store.get("s1")
    assert state is not None
    assert state.recent_routes == ["kb_a"]


def test_state_persists_across_updates_within_ttl():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [0.95, 0.31])
    assert store.get("s1").recent_routes == ["kb_a", "kb_a"]


def test_lock_triggered_after_2_consecutive_silent_routes_same_kb():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [0.95, 0.31])
    assert store.get("s1").locked_kb == "kb_a"


def test_lock_not_triggered_for_non_silent_routes():
    from core.kb_router import RoutingMode

    store = _store()
    store.update("s1", "kb_a", RoutingMode.BADGE, np.array([1.0, 0.0], dtype=np.float32))
    store.update("s1", "kb_a", RoutingMode.BADGE, np.array([1.0, 0.0], dtype=np.float32))
    assert store.get("s1").locked_kb is None


def test_lock_not_triggered_for_different_kbs():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_b", [0.0, 1.0])
    assert store.get("s1").locked_kb is None


def test_centroid_running_mean_of_last_3_embeddings():
    store = _store()
    for vec in ([1.0, 0.0], [1.0, 0.0], [1.0, 0.0], [0.0, 1.0]):
        _silent_update(store, "s1", "kb_a", vec)
    expected = np.array([2 / 3, 1 / 3], dtype=np.float32)
    np.testing.assert_allclose(store.get("s1").query_centroid, expected, atol=1e-5)


def test_topic_shift_detected_when_distance_above_threshold():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    inherited = store.should_inherit(
        "s1", "câu hỏi mới hoàn toàn", np.array([0.0, 1.0], dtype=np.float32)
    )
    assert inherited is None


def test_topic_shift_not_detected_for_similar_query():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    inherited = store.should_inherit(
        "s1", "câu hỏi rất gần", np.array([0.99, 0.01], dtype=np.float32)
    )
    assert inherited == "kb_a"


def test_pronoun_ref_short_query_inherits_locked_kb():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    inherited = store.should_inherit(
        "s1", "Điều này có gì khác?", np.array([0.6, 0.8], dtype=np.float32)
    )
    assert inherited == "kb_a"


def test_pronoun_ref_long_query_does_not_inherit_when_topic_shifts():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    long_query = "Điều này " + " ".join(["thêm"] * 30)
    inherited = store.should_inherit(
        "s1", long_query, np.array([0.0, 1.0], dtype=np.float32)
    )
    assert inherited is None


def test_no_pronoun_no_lock_returns_none():
    store = _store()
    inherited = store.should_inherit(
        "fresh_session", "quy chế đào tạo", np.array([1.0, 0.0], dtype=np.float32)
    )
    assert inherited is None


def test_inherit_returns_none_when_no_lock_even_with_pronoun():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    assert store.get("s1").locked_kb is None
    inherited = store.should_inherit(
        "s1", "Điều này là gì?", np.array([1.0, 0.0], dtype=np.float32)
    )
    assert inherited is None


def test_unlock_clears_state():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    assert store.get("s1").locked_kb == "kb_a"
    store.unlock("s1")
    assert store.get("s1") is None


def test_cleanup_expired_removes_old_sessions():
    store = _store(ttl_minutes=0)
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    time.sleep(0.05)
    removed = store.cleanup_expired()
    assert removed == 1
    assert store.get("s1") is None


def test_cleanup_keeps_fresh_sessions():
    store = _store(ttl_minutes=30)
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    assert store.cleanup_expired() == 0
    assert store.get("s1") is not None


def test_topic_shift_threshold_uses_centroid_not_last_embedding():
    store = _store()
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [1.0, 0.0])
    _silent_update(store, "s1", "kb_a", [0.0, 1.0])
    inherited = store.should_inherit(
        "s1", "câu hỏi", np.array([1.0, 0.0], dtype=np.float32)
    )
    assert inherited == "kb_a"
