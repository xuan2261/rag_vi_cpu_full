"""A single client (keyed by identity, e.g. IP) must not be able to consume every
global SSE slot — a per-key sub-cap leaves room for other clients while keeping
the global cap intact."""
from __future__ import annotations

import core.sse_concurrency as sse


def setup_function():
    sse._reset()


def teardown_function():
    sse._reset()


def test_single_client_cannot_exhaust_all_slots(monkeypatch):
    # Global capacity 4, per-client sub-cap should be smaller (e.g. 2).
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "4")
    monkeypatch.setenv("SSE_PER_CLIENT_LIMIT", "2")
    sse._reset()

    # One client takes its full sub-cap.
    assert sse.acquire_sse_slot("client-a") is True
    assert sse.acquire_sse_slot("client-a") is True
    # Third acquire by the SAME client is denied by the per-client sub-cap...
    assert sse.acquire_sse_slot("client-a") is False
    # ...but a DIFFERENT client can still acquire a slot.
    assert sse.acquire_sse_slot("client-b") is True


def test_global_cap_still_enforced(monkeypatch):
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "2")
    monkeypatch.setenv("SSE_PER_CLIENT_LIMIT", "5")
    sse._reset()

    assert sse.acquire_sse_slot("a") is True
    assert sse.acquire_sse_slot("b") is True
    # Global cap of 2 reached, even though per-client sub-cap is higher.
    assert sse.acquire_sse_slot("c") is False


def test_release_frees_per_client_slot(monkeypatch):
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "4")
    monkeypatch.setenv("SSE_PER_CLIENT_LIMIT", "1")
    sse._reset()

    assert sse.acquire_sse_slot("a") is True
    assert sse.acquire_sse_slot("a") is False
    sse.release_sse_slot("a")
    assert sse.acquire_sse_slot("a") is True


def test_backward_compatible_keyless_acquire(monkeypatch):
    # Existing callers that pass no key must still work (shared default bucket).
    monkeypatch.setenv("SSE_CONCURRENCY_LIMIT", "2")
    sse._reset()
    assert sse.acquire_sse_slot() is True
    sse.release_sse_slot()
    assert sse.acquire_sse_slot() is True
