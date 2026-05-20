"""Routing event recorder — Phase 10 of kb-auto-routing plan.

In-memory ring buffer for structured KB-routing events. Lives next to (not
inside) ``core.rag_logger`` so analytics endpoints can read typed records
without parsing log lines. Single-process — multi-worker aggregation is a
future concern (matches the session-lock store assumption).
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

ROUTING_EVENTS_MAX = 5000

_lock = threading.Lock()
_events: Deque[Dict[str, Any]] = deque(maxlen=ROUTING_EVENTS_MAX)


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


def _push(event: Dict[str, Any]) -> None:
    with _lock:
        _events.append(event)


def record_routing_decided(
    *,
    kb: str,
    mode: str,
    confidence: float,
    margin: float,
    top3: Sequence[Tuple[str, float]],
    session_id: Optional[str] = None,
    query: Optional[str] = None,
) -> None:
    _push({
        "type": "routing_decided",
        "timestamp": _now_iso(),
        "kb": kb,
        "mode": mode,
        "confidence": float(confidence),
        "margin": float(margin),
        "top3": [(name, float(score)) for name, score in (top3 or [])],
        "session_id": session_id,
        "query": query,
    })


def record_routing_overridden(
    *,
    original_kb: str,
    user_kb: str,
    session_id: Optional[str] = None,
    query: Optional[str] = None,
) -> None:
    _push({
        "type": "routing_overridden",
        "timestamp": _now_iso(),
        "original_kb": original_kb,
        "user_kb": user_kb,
        "session_id": session_id,
        "query": query,
    })


def record_crag_retry(
    *,
    original_kb: str,
    retry_kb: str,
    original_score: float,
    retry_score: float,
    session_id: Optional[str] = None,
) -> None:
    _push({
        "type": "crag_retry",
        "timestamp": _now_iso(),
        "original_kb": original_kb,
        "retry_kb": retry_kb,
        "original_score": float(original_score),
        "retry_score": float(retry_score),
        "session_id": session_id,
    })


def record_disambiguation_resolved(
    *,
    presented_options: Sequence[str],
    user_choice: str,
    session_id: Optional[str] = None,
) -> None:
    _push({
        "type": "disambiguation_resolved",
        "timestamp": _now_iso(),
        "presented_options": list(presented_options),
        "user_choice": user_choice,
        "session_id": session_id,
    })


def get_routing_events() -> List[Dict[str, Any]]:
    with _lock:
        return list(_events)


def clear_routing_events() -> None:
    with _lock:
        _events.clear()


__all__ = [
    "ROUTING_EVENTS_MAX",
    "clear_routing_events",
    "get_routing_events",
    "record_crag_retry",
    "record_disambiguation_resolved",
    "record_routing_decided",
    "record_routing_overridden",
]
