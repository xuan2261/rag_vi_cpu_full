"""Routing event recorder — Phase 10 of kb-auto-routing plan.

In-memory ring buffer for structured KB-routing events. Lives next to (not
inside) ``core.rag_logger`` so analytics endpoints can read typed records
without parsing log lines. Single-process — multi-worker aggregation is a
future concern (matches the session-lock store assumption).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

ROUTING_EVENTS_MAX = 5000

_lock = threading.Lock()
_events: Deque[Dict[str, Any]] = deque(maxlen=ROUTING_EVENTS_MAX)

_PROCESS_SECRET = secrets.token_bytes(32)         # ephemeral; lost on restart
_STORE_RAW_QUERIES = os.environ.get("ROUTING_EVENTS_STORE_RAW_QUERIES") == "1"
_REDACT_KB = os.environ.get("ROUTING_EVENTS_REDACT_KB") == "1"
_MAX_AGE_SECONDS = 7 * 86400


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


def _push(event: Dict[str, Any]) -> None:
    with _lock:
        _events.append(event)


def _hmac_short(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    return hmac.new(
        _PROCESS_SECRET, text.encode("utf-8"), hashlib.sha256
    ).hexdigest()[:16]


def _redact_query(text: Optional[str]) -> Optional[Dict[str, Any]]:
    if text is None:
        return None
    return {"len": len(text), "sha256_16": _hmac_short(text)}


def _redact_kb(kb: str) -> str:
    if not _REDACT_KB or not kb:
        return kb
    return _hmac_short(kb) or kb


def _evict_stale(now: float) -> None:
    cutoff = now - _MAX_AGE_SECONDS
    # default to 0 (ancient) — NOT now — so missing-epoch / legacy events evict
    while _events and _events[0].get("epoch", 0) < cutoff:
        _events.popleft()


# session_id_hash is HMAC-keyed with a per-process secret; correlatable across events within one process lifetime; do not log unhashed session_id elsewhere. The _PROCESS_SECRET rotates on every restart so admin-token leak yields uncorrelatable digests across restarts.

def record_routing_decided(
    *,
    kb: str,
    mode: str,
    confidence: float,
    margin: float,
    top3: Sequence[Tuple[str, float]],
    session_id: Optional[str] = None,
    query: Optional[str] = None,
    mode_downgrade: bool = False,
) -> None:
    epoch = time.time()
    event = {
        "type": "routing_decided",
        "epoch": epoch,
        "timestamp": _now_iso(),
        "kb": _redact_kb(kb),
        "mode": mode,
        "confidence": float(confidence),
        "margin": float(margin),
        "top3": [(_redact_kb(name), float(score)) for name, score in (top3 or [])],
        "session_id_hash": _hmac_short(session_id) if session_id else None,
        "query_redacted": _redact_query(query),
        "mode_downgrade": bool(mode_downgrade),
    }
    if _STORE_RAW_QUERIES:
        event["query_raw"] = query
        event["session_id_raw"] = session_id
    with _lock:
        _evict_stale(epoch)
        _events.append(event)


def record_routing_overridden(
    *,
    original_kb: str,
    user_kb: str,
    session_id: Optional[str] = None,
    query: Optional[str] = None,
) -> None:
    epoch = time.time()
    event = {
        "type": "routing_overridden",
        "epoch": epoch,
        "timestamp": _now_iso(),
        "original_kb": _redact_kb(original_kb),
        "user_kb": _redact_kb(user_kb),
        "session_id_hash": _hmac_short(session_id) if session_id else None,
        "query_redacted": _redact_query(query),
    }
    if _STORE_RAW_QUERIES:
        event["query_raw"] = query
        event["session_id_raw"] = session_id
    with _lock:
        _evict_stale(epoch)
        _events.append(event)


def record_crag_retry(
    *,
    original_kb: str,
    retry_kb: str,
    original_score: float,
    retry_score: float,
    session_id: Optional[str] = None,
) -> None:
    epoch = time.time()
    event = {
        "type": "crag_retry",
        "epoch": epoch,
        "timestamp": _now_iso(),
        "original_kb": _redact_kb(original_kb),
        "retry_kb": _redact_kb(retry_kb),
        "original_score": float(original_score),
        "retry_score": float(retry_score),
        "session_id_hash": _hmac_short(session_id) if session_id else None,
    }
    if _STORE_RAW_QUERIES:
        event["session_id_raw"] = session_id
    with _lock:
        _evict_stale(epoch)
        _events.append(event)


def record_disambiguation_resolved(
    *,
    presented_options: Sequence[str],
    user_choice: str,
    session_id: Optional[str] = None,
) -> None:
    epoch = time.time()
    event = {
        "type": "disambiguation_resolved",
        "epoch": epoch,
        "timestamp": _now_iso(),
        "presented_options": [_redact_kb(opt) for opt in (presented_options or [])],
        "user_choice": _redact_kb(user_choice),
        "session_id_hash": _hmac_short(session_id) if session_id else None,
    }
    if _STORE_RAW_QUERIES:
        event["session_id_raw"] = session_id
    with _lock:
        _evict_stale(epoch)
        _events.append(event)


def get_routing_events(*, include_raw: bool = False) -> List[Dict[str, Any]]:
    with _lock:
        if include_raw and _STORE_RAW_QUERIES:
            return list(_events)
        # strip raw fields defensively even if env was flipped mid-process
        return [{k: v for k, v in e.items() if not k.endswith("_raw")} for e in _events]


def clear_routing_events() -> None:
    with _lock:
        _events.clear()


# Stamp legacy events on module load
for e in _events:
    if "epoch" not in e:
        e["epoch"] = 0


__all__ = [
    "ROUTING_EVENTS_MAX",
    "clear_routing_events",
    "get_routing_events",
    "record_crag_retry",
    "record_disambiguation_resolved",
    "record_routing_decided",
    "record_routing_overridden",
]
