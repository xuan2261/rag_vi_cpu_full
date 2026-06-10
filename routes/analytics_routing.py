"""Routing analytics endpoints — Phase 10 of kb-auto-routing plan.

Split from ``routes/analytics.py`` to keep that module under the 250-LOC
budget. Endpoints read structured events from ``core.routing_events`` and
expose admin-only summaries for the UI dashboard.
"""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, Query

from core.auth import require_admin
from core.routing_events import get_routing_events

router = APIRouter(prefix="/api/analytics/routing", tags=["Analytics"])
ADMIN_DEP = [Depends(require_admin)]


def _events():
    return get_routing_events()


@router.get("/distribution", dependencies=ADMIN_DEP)
def get_routing_distribution():
    """KB + mode distribution across all routing_decided events."""
    events = [e for e in _events() if e.get("type") == "routing_decided"]
    by_kb: Counter = Counter(e.get("kb") for e in events if e.get("kb"))
    by_mode: Counter = Counter(e.get("mode") for e in events if e.get("mode"))
    return {
        "ok": True,
        "total": len(events),
        "distribution": [
            {"kb": kb, "count": count} for kb, count in by_kb.most_common()
        ],
        "by_mode": dict(by_mode),
    }


@router.get("/override-rate", dependencies=ADMIN_DEP)
def get_routing_override_rate():
    """Ratio of routing_overridden events to routing_decided events."""
    events = _events()
    routings = sum(1 for e in events if e.get("type") == "routing_decided")
    overrides = sum(1 for e in events if e.get("type") == "routing_overridden")
    rate = (overrides / routings) if routings else 0.0
    return {
        "ok": True,
        "instrumented": False,
        "routings": routings,
        "overrides": overrides,
        "override_rate": rate,
    }


@router.get("/crag-retry-rate", dependencies=ADMIN_DEP)
def get_routing_crag_retry_rate():
    """Ratio of crag_retry events to routing_decided events."""
    events = _events()
    routings = sum(1 for e in events if e.get("type") == "routing_decided")
    retries = sum(1 for e in events if e.get("type") == "crag_retry")
    rate = (retries / routings) if routings else 0.0
    return {
        "ok": True,
        "instrumented": False,
        "routings": routings,
        "retries": retries,
        "retry_rate": rate,
    }


@router.get("/confidence-timeline", dependencies=ADMIN_DEP)
def get_routing_confidence_timeline():
    """Per-event confidence scores in chronological order."""
    events = [e for e in _events() if e.get("type") == "routing_decided"]
    points = [
        {
            "timestamp": e.get("timestamp"),
            "confidence": float(e.get("confidence", 0.0)),
            "margin": float(e.get("margin", 0.0)),
            "kb": e.get("kb"),
            "mode": e.get("mode"),
            "query_redacted": e.get("query_redacted"),
            "mode_downgrade": bool(e.get("mode_downgrade", False)),
        }
        for e in events
    ]
    return {"ok": True, "count": len(points), "points": points}


@router.get("/mismatched-queries", dependencies=ADMIN_DEP)
def get_routing_mismatched_queries(limit: int = Query(10, ge=1, le=100)):
    """Top routings the user later overrode (paired by session_id_hash / query_redacted.sha256_16)."""
    events = _events()
    decisions = {}
    for e in events:
        if e.get("type") != "routing_decided":
            continue
        session_hash = e.get("session_id_hash")
        query_redacted = e.get("query_redacted")
        query_sha = query_redacted.get("sha256_16") if query_redacted else None
        key = (session_hash, query_sha)
        decisions[key] = e

    mismatched = []
    for e in events:
        if e.get("type") != "routing_overridden":
            continue
        session_hash = e.get("session_id_hash")
        query_redacted = e.get("query_redacted")
        query_sha = query_redacted.get("sha256_16") if query_redacted else None
        key = (session_hash, query_sha)
        prior = decisions.get(key)
        if prior is None:
            continue
        if prior.get("kb") == e.get("user_kb"):
            continue
        mismatched.append({
            "query_redacted": query_redacted,
            "auto_kb": prior.get("kb"),
            "user_kb": e.get("user_kb"),
            "confidence": prior.get("confidence", 0.0),
            "timestamp": e.get("timestamp"),
        })

    mismatched.sort(key=lambda r: r["timestamp"] or "", reverse=True)
    return {
        "ok": True,
        "instrumented": False,
        "count": len(mismatched),
        "mismatched": mismatched[:limit],
    }


__all__ = ["router"]
