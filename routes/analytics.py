"""
Analytics API endpoints

Provides analytics data for the frontend dashboard.
"""

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from core.auth import require_admin
from .state import get_app_state

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

# /overview stays public (redacted shape — verified in Cycle 4 audit).
# Every other endpoint is admin-gated below.
ADMIN_DEP = [Depends(require_admin)]

import threading
import hashlib
from core.analytics_store import AnalyticsBuffer

_analytics_buffer = None
_buffer_lock = threading.Lock()

def get_analytics_buffer() -> AnalyticsBuffer:
    global _analytics_buffer
    with _buffer_lock:
        if _analytics_buffer is None:
            from core.config_values import get_config
            db_path = get_config().DATA_DIR / "shared_state.db"
            _analytics_buffer = AnalyticsBuffer(db_path)
        return _analytics_buffer

# In-memory analytics storage (for simplicity)
# In production, use a database
_analytics_store: List[Dict[str, Any]] = []
_max_store_size = 10000
# Serializes append/trim/reset against the 6 handlers that read the store on
# the FastAPI threadpool — prevents "list changed size during iteration".
_store_lock = threading.Lock()


def record_query(
    question: str,
    kb: str,
    response_time: float,
    num_sources: int = 0,
    answer_length: int = 0,
    session_id: str = None,
):
    """Record a query for analytics"""
    global _analytics_store

    entry = {
        "timestamp": datetime.now().isoformat(),
        "question": question,
        "kb": kb,
        "response_time": response_time,
        "num_sources": num_sources,
        "answer_length": answer_length,
        "session_id": session_id,
    }

    with _store_lock:
        _analytics_store.append(entry)
        # Keep store size limited
        if len(_analytics_store) > _max_store_size:
            del _analytics_store[:-_max_store_size]

    # Step 0.1 wiring: dual-write to AnalyticsBuffer
    try:
        q_hash = hashlib.sha256(question.encode("utf-8")).hexdigest()[:16]
        buf = get_analytics_buffer()
        buf.record(
            event_type="rag_query",
            question_hash=q_hash,
            kb=kb,
            response_time=response_time,
            payload={
                "num_sources": num_sources,
                "answer_length": answer_length,
                "session_id": session_id,
            }
        )
    except Exception:
        # Dual-write must be non-blocking and safe
        pass


def get_analytics_store() -> List[Dict[str, Any]]:
    """Get a snapshot of the analytics store, safe to iterate while the live
    store is being mutated on another thread."""
    with _store_lock:
        return list(_analytics_store)


@router.get("/overview")
def get_overview():
    """Get overview statistics"""
    store = get_analytics_store()

    if not store:
        return {
            "ok": True,
            "stats": {
                "total_queries": 0,
                "avg_response_time": 0,
                "queries_today": 0,
                "avg_sources": 0,
            },
        }

    today = datetime.now().date().isoformat()
    today_queries = [q for q in store if q["timestamp"].startswith(today)]

    response_times = [q["response_time"] for q in store if q.get("response_time")]
    sources = [q["num_sources"] for q in store if q.get("num_sources")]

    return {
        "ok": True,
        "stats": {
            "total_queries": len(store),
            "avg_response_time": sum(response_times) / len(response_times)
            if response_times
            else 0,
            "queries_today": len(today_queries),
            "avg_sources": sum(sources) / len(sources) if sources else 0,
        },
    }


@router.get("/timeseries", dependencies=ADMIN_DEP)
def get_timeseries(
    period: str = Query("day", description="day, hour, or week"),
    limit: int = Query(14, ge=1, le=100),
):
    """Get query counts over time"""
    store = get_analytics_store()

    if not store:
        return {"ok": True, "data": []}

    counts = defaultdict(int)

    for entry in store:
        try:
            ts = datetime.fromisoformat(entry["timestamp"])
            if period == "hour":
                key = ts.strftime("%Y-%m-%d %H:00")
            elif period == "week":
                key = ts.strftime("%Y-W%W")
            else:  # day
                key = ts.strftime("%Y-%m-%d")
            counts[key] += 1
        except (ValueError, KeyError):
            continue

    # Sort and limit
    sorted_data = sorted(counts.items(), key=lambda x: x[0], reverse=True)[:limit]
    sorted_data.reverse()

    return {"ok": True, "data": [{"period": k, "count": v} for k, v in sorted_data]}


@router.get("/response-time", dependencies=ADMIN_DEP)
def get_response_time_distribution():
    """Get response time distribution"""
    store = get_analytics_store()

    if not store:
        return {"ok": True, "distribution": []}

    ranges = [
        ("0-1s", 0, 1),
        ("1-2s", 1, 2),
        ("2-5s", 2, 5),
        ("5-10s", 5, 10),
        (">10s", 10, float("inf")),
    ]

    distribution = []
    for label, min_val, max_val in ranges:
        count = sum(
            1
            for q in store
            if q.get("response_time") and min_val <= q["response_time"] < max_val
        )
        distribution.append({"range": label, "count": count})

    return {"ok": True, "distribution": distribution}


@router.get("/kb-stats", dependencies=ADMIN_DEP)
def get_kb_stats():
    """Get statistics per knowledge base"""
    store = get_analytics_store()

    if not store:
        return {"ok": True, "stats": {}}

    kb_stats = defaultdict(
        lambda: {
            "total_queries": 0,
            "total_response_time": 0,
            "total_sources": 0,
        }
    )

    for entry in store:
        kb = entry.get("kb", "default")
        kb_stats[kb]["total_queries"] += 1
        kb_stats[kb]["total_response_time"] += entry.get("response_time", 0)
        kb_stats[kb]["total_sources"] += entry.get("num_sources", 0)

    # Calculate averages
    result = {}
    for kb, stats in kb_stats.items():
        result[kb] = {
            "total_queries": stats["total_queries"],
            "avg_response_time": stats["total_response_time"] / stats["total_queries"]
            if stats["total_queries"]
            else 0,
            "avg_sources": stats["total_sources"] / stats["total_queries"]
            if stats["total_queries"]
            else 0,
        }

    return {"ok": True, "stats": result}


@router.get("/popular-words", dependencies=ADMIN_DEP)
def get_popular_words(limit: int = Query(15, ge=1, le=50)):
    """Get most popular words in queries"""
    store = get_analytics_store()

    if not store:
        return {"ok": True, "words": []}

    # Vietnamese stopwords
    stopwords = {
        "là",
        "của",
        "và",
        "các",
        "có",
        "được",
        "cho",
        "trong",
        "với",
        "này",
        "những",
        "không",
        "để",
        "một",
        "như",
        "từ",
        "về",
        "theo",
        "bị",
        "đã",
        "thì",
        "ra",
        "vào",
        "hay",
        "hoặc",
        "gì",
        "nào",
        "sao",
        "thế",
        "đó",
        "khi",
        "nếu",
        "còn",
        "lại",
        "đi",
        "làm",
        "người",
        "năm",
        "qua",
        "sau",
        "trước",
        "rằng",
        "nên",
        "phải",
        "cần",
        "muốn",
        "biết",
        "thấy",
        "bao",
    }

    word_counts = Counter()

    for entry in store:
        question = entry.get("question", "")
        # Simple tokenization
        words = re.findall(r"\b\w+\b", question.lower())
        for word in words:
            if len(word) > 2 and word not in stopwords and not word.isdigit():
                word_counts[word] += 1

    top_words = word_counts.most_common(limit)

    return {"ok": True, "words": [{"word": w, "count": c} for w, c in top_words]}


@router.get("/recent", dependencies=ADMIN_DEP)
def get_recent_queries(limit: int = Query(15, ge=1, le=1000)):
    """Get recent queries"""
    store = get_analytics_store()

    if not store:
        return {"ok": True, "queries": []}

    # Get most recent
    recent = sorted(store, key=lambda x: x.get("timestamp", ""), reverse=True)[:limit]

    return {"ok": True, "queries": recent}


@router.delete("/clear", dependencies=ADMIN_DEP)
def clear_analytics():
    """Clear all analytics data"""
    with _store_lock:
        _analytics_store.clear()
    return {"ok": True, "message": "Analytics cleared"}


@router.get("/export", dependencies=ADMIN_DEP)
def export_analytics(format: str = Query("json", description="json or csv")):
    """Export analytics data"""
    store = get_analytics_store()

    if format == "csv":
        if not store:
            return {"ok": True, "csv": ""}

        headers = [
            "timestamp",
            "question",
            "kb",
            "response_time",
            "num_sources",
            "answer_length",
        ]
        lines = [",".join(headers)]

        for entry in store:
            row = [str(entry.get(h, "")).replace('"', '""') for h in headers]
            lines.append(",".join(f'"{v}"' for v in row))

        return {"ok": True, "csv": "\n".join(lines)}

    return {"ok": True, "data": store}
