"""
Debug API endpoints cho hệ thống RAG.

Cung cấp các endpoints để:
- Xem debug sessions và traces
- Quản lý breakpoints
- Phân tích performance và errors
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from core.auth import require_admin
from core.path_safety import safe_filename, safe_join
from core.responses import error_response, ErrorCode
from .state import get_app_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/debug", tags=["Debug"], dependencies=[Depends(require_admin)])


def get_debugger():
    """Get rag_debugger from app state"""
    return get_app_state().rag_debugger


@router.get("/files")
def api_list_debug_files():
    """List all debug JSON files in the debug directory"""
    try:
        debug_dir = Path(__file__).parent.parent / "debug"
        if not debug_dir.exists():
            return {"files": [], "error": "Debug directory not found"}

        # Find all JSON files that match debug session pattern
        json_files = []
        for file_path in debug_dir.glob("*.json"):
            if file_path.is_file():
                # Get file info
                stat = file_path.stat()
                json_files.append(
                    {
                        "filename": file_path.name,
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "url": f"/debug/files/{file_path.name}",
                    }
                )

        # Sort by modification time (newest first)
        json_files.sort(key=lambda x: x["modified"], reverse=True)

        return {
            "files": json_files,
            "count": len(json_files),
            "debug_dir": str(debug_dir),
        }
    except Exception as e:
        logger.exception("Unexpected error listing debug files")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/files/{filename}")
def api_get_debug_file(filename: str):
    """Serve a single debug JSON file under debug/.

    Replaces the legacy unauthenticated `/debug-files/{name}` static mount
    (Phase 01 Cycle 5, H3-sec). Validates filename through safe_filename +
    safe_join to block traversal, UNC, NTFS ADS, etc., and only serves
    files whose extension is `.json`.
    """
    try:
        name = safe_filename(filename)
    except ValueError:
        raise HTTPException(status_code=404, detail="Debug file not found")
    if not name.lower().endswith(".json"):
        raise HTTPException(status_code=404, detail="Debug file not found")

    debug_dir = (Path(__file__).parent.parent / "debug").resolve()
    if not debug_dir.exists():
        raise HTTPException(status_code=404, detail="Debug file not found")

    try:
        target = safe_join(debug_dir, name)
    except ValueError:
        raise HTTPException(status_code=404, detail="Debug file not found")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Debug file not found")

    return FileResponse(str(target), media_type="application/json", filename=name)


@router.get("/sessions")
def api_get_debug_sessions():
    """Get all debug sessions"""
    rag_debugger = get_debugger()

    active_sessions = {
        session_id: {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "traces_count": len(session.traces),
            "errors_count": len(session.errors),
        }
        for session_id, session in rag_debugger.active_sessions.items()
    }

    recent_history = [
        {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "end_time": session.end_time,
            "total_duration": session.total_duration,
            "traces_count": len(session.traces),
            "errors_count": len(session.errors),
            "summary": session.summary,
        }
        for session in rag_debugger.trace_history[-10:]  # Last 10 sessions
    ]

    return {
        "active_sessions": active_sessions,
        "recent_history": recent_history,
        "total_active": len(active_sessions),
        "total_history": len(rag_debugger.trace_history),
    }


@router.get("/sessions/{session_id}")
def api_get_debug_session(session_id: str):
    """Get detailed information for a specific debug session"""
    rag_debugger = get_debugger()

    traces = rag_debugger.get_session_traces(session_id)
    summary = rag_debugger.get_session_summary(session_id)

    if not traces and not summary:
        return error_response(ErrorCode.NOT_FOUND, f"Debug session {session_id} not found", status_code=404)

    # Organize traces by step for better visualization
    traces_by_step = {}
    for trace in traces:
        step = trace.step_name
        if step not in traces_by_step:
            traces_by_step[step] = []
        traces_by_step[step].append(trace.to_dict())

    # Calculate step timings
    step_timings = {}
    for step, step_traces in traces_by_step.items():
        total_time = sum(t.get("execution_time", 0) for t in step_traces)
        step_timings[step] = {
            "total_time": total_time,
            "trace_count": len(step_traces),
            "avg_time": total_time / len(step_traces) if step_traces else 0,
        }

    return {
        "session_id": session_id,
        "traces": [trace.to_dict() for trace in traces],
        "traces_by_step": traces_by_step,
        "step_timings": step_timings,
        "summary": summary,
        "traces_count": len(traces),
    }


@router.get("/sessions/{session_id}/export")
def api_export_debug_session(session_id: str):
    """Export debug session data for download"""
    rag_debugger = get_debugger()

    traces = rag_debugger.get_session_traces(session_id)
    summary = rag_debugger.get_session_summary(session_id)

    if not traces and not summary:
        return error_response(ErrorCode.NOT_FOUND, f"Debug session {session_id} not found", status_code=404)

    # Find session in history for complete data
    session_data = None
    for session in rag_debugger.trace_history:
        if session.session_id == session_id:
            session_data = {
                "session_id": session.session_id,
                "start_time": session.start_time,
                "end_time": session.end_time,
                "total_duration": session.total_duration,
                "traces": [trace.to_dict() for trace in session.traces],
                "errors": session.errors,
                "summary": session.summary,
            }
            break

    if not session_data:
        # Create export data from available traces
        session_data = {
            "session_id": session_id,
            "traces": [trace.to_dict() for trace in traces],
            "summary": summary,
            "traces_count": len(traces),
            "export_timestamp": datetime.now().isoformat(),
        }

    return session_data


@router.delete("/sessions")
def api_clear_debug_sessions():
    """Clear all debug sessions and delete debug files"""
    rag_debugger = get_debugger()

    try:
        result = rag_debugger.clear_all_sessions()
        if result["success"]:
            return {
                "success": True,
                "message": f"Successfully cleared all debug sessions and deleted {result['deleted_files']} files",
                "deleted_files": result["deleted_files"],
            }
        else:
            return {
                "success": False,
                "error": result.get("error", "Unknown error occurred"),
            }
    except Exception as e:
        logger.exception("Unexpected error clearing debug sessions")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/traces/search")
def api_search_debug_traces(
    step_name: Optional[str] = None,
    function_name: Optional[str] = None,
    has_error: Optional[bool] = None,
    min_execution_time: Optional[float] = None,
    max_execution_time: Optional[float] = None,
):
    """Search debug traces with filters"""
    rag_debugger = get_debugger()

    filters = {}
    if step_name:
        filters["step_name"] = step_name
    if function_name:
        filters["function_name"] = function_name
    if has_error is not None:
        filters["has_error"] = has_error
    if min_execution_time is not None:
        filters["min_execution_time"] = min_execution_time
    if max_execution_time is not None:
        filters["max_execution_time"] = max_execution_time

    traces = rag_debugger.search_traces(**filters)

    return {
        "traces": [trace.to_dict() for trace in traces],
        "total_found": len(traces),
        "filters_applied": filters,
    }


@router.get("/breakpoints")
def api_get_breakpoints():
    """Get all debug breakpoints"""
    rag_debugger = get_debugger()

    return {
        "breakpoints": {
            name: {
                "name": bp.name,
                "enabled": bp.enabled,
                "condition": bp.condition,
                "action": bp.action,
                "capture_vars": bp.capture_vars,
            }
            for name, bp in rag_debugger.breakpoints.items()
        }
    }


@router.post("/breakpoints/{name}")
def api_update_breakpoint(
    name: str, enabled: Optional[bool] = None, condition: Optional[str] = None
):
    """Update a debug breakpoint"""
    rag_debugger = get_debugger()

    if name not in rag_debugger.breakpoints:
        return error_response(ErrorCode.NOT_FOUND, f"Breakpoint {name} not found", status_code=404)

    bp = rag_debugger.breakpoints[name]

    if enabled is not None:
        bp.enabled = enabled
    if condition is not None:
        bp.condition = condition if condition.strip() else None

    return {
        "ok": True,
        "breakpoint": {
            "name": bp.name,
            "enabled": bp.enabled,
            "condition": bp.condition,
            "action": bp.action,
        },
    }


from pydantic import BaseModel, Field, ConfigDict

def _strict_mode() -> str:
    from core.config_values import get_config
    mode = get_config().STRICT_CONFIG_SCHEMA
    if mode == "warn":
        return "ignore"
    return "forbid"


def _warn_on_unknown_keys(model_instance: BaseModel, raw_body: dict):
    defined_keys = set(model_instance.__class__.model_fields.keys())
    unknown_keys = set(raw_body.keys()) - defined_keys
    if unknown_keys:
        logger.warning(f"Detected unknown debug config keys: {unknown_keys}")
        from core.health import get_metrics
        get_metrics().inc_counter("config_unknown_keys_total", len(unknown_keys))


class DebugConfigUpdateReq(BaseModel):
    enabled: Optional[bool] = None
    max_sessions: Optional[int] = Field(None, ge=1, le=1000)
    max_traces_per_session: Optional[int] = Field(None, ge=1, le=10000)
    capture_variables: Optional[bool] = None
    capture_stack_trace: Optional[bool] = None
    auto_save: Optional[bool] = None
    save_interval: Optional[int] = Field(None, ge=1, le=3600)
    detailed_logging: Optional[bool] = None

    model_config = ConfigDict(extra=_strict_mode())


@router.get("/config")
def api_get_debug_config():
    """Get debug configuration"""
    rag_debugger = get_debugger()
    return rag_debugger.config


@router.post("/config")
async def api_update_debug_config(req: DebugConfigUpdateReq, request: Request):
    """Update debug configuration"""
    rag_debugger = get_debugger()

    if _strict_mode() == "ignore":
        try:
            raw_body = await request.json()
            _warn_on_unknown_keys(req, raw_body)
        except Exception:
            pass

    try:
        updates = req.model_dump(exclude_none=True)
        rag_debugger.config.update(updates)
        rag_debugger.save_config()
        return {"ok": True, "config": rag_debugger.config}
    except (ValueError, KeyError) as e:
        logger.warning("Debug config update error: %s", e)
        return error_response(ErrorCode.VALIDATION_ERROR, str(e), status_code=400)
    except Exception as e:
        logger.exception("Unexpected error in /debug/config POST")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/performance")
def api_get_performance_metrics():
    """Get performance metrics from debug sessions"""
    rag_debugger = get_debugger()

    try:
        # Get recent sessions
        recent_sessions = rag_debugger.trace_history[-50:]  # Last 50 sessions

        if not recent_sessions:
            return {
                "total_sessions": 0,
                "avg_duration": 0,
                "step_timings": {},
                "bottlenecks": [],
                "performance_trends": {},
            }

        # Calculate performance metrics
        total_duration = sum(s.total_duration for s in recent_sessions)
        avg_duration = total_duration / len(recent_sessions)

        # Analyze step timings
        step_timings = {}
        step_counts = {}

        for session in recent_sessions:
            for trace in session.traces:
                step = trace.step_name
                if step not in step_timings:
                    step_timings[step] = []
                    step_counts[step] = 0

                step_timings[step].append(trace.execution_time)
                step_counts[step] += 1

        # Calculate average timings per step
        avg_step_timings = {}
        for step, times in step_timings.items():
            avg_step_timings[step] = {
                "avg_time": sum(times) / len(times),
                "max_time": max(times),
                "min_time": min(times),
                "count": len(times),
            }

        # Identify bottlenecks (steps taking > 1s on average)
        bottlenecks = [
            {"step": step, "avg_time": metrics["avg_time"]}
            for step, metrics in avg_step_timings.items()
            if metrics["avg_time"] > 1.0
        ]
        bottlenecks.sort(key=lambda x: x["avg_time"], reverse=True)

        return {
            "total_sessions": len(recent_sessions),
            "avg_duration": avg_duration,
            "step_timings": avg_step_timings,
            "bottlenecks": bottlenecks,
            "performance_trends": {
                "sessions_analyzed": len(recent_sessions),
                "total_traces": sum(len(s.traces) for s in recent_sessions),
                "avg_traces_per_session": sum(len(s.traces) for s in recent_sessions)
                / len(recent_sessions),
            },
        }
    except Exception as e:
        logger.exception("Unexpected error in /debug/performance")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/errors")
def api_get_error_analysis():
    """Get error analysis from debug sessions"""
    rag_debugger = get_debugger()

    try:
        # Get recent sessions
        recent_sessions = rag_debugger.trace_history[-100:]  # Last 100 sessions

        if not recent_sessions:
            return {
                "total_errors": 0,
                "error_rate": 0,
                "error_types": {},
                "recent_errors": [],
                "error_trends": {},
            }

        # Analyze errors
        total_errors = sum(len(s.errors) for s in recent_sessions)
        error_rate = (
            sum(1 for s in recent_sessions if len(s.errors) > 0) / len(recent_sessions)
        ) * 100

        # Categorize errors
        error_types = {}
        recent_errors = []

        for session in recent_sessions:
            if session.errors:
                for error in session.errors:
                    error_type = error.get("type", "Unknown")
                    if error_type not in error_types:
                        error_types[error_type] = 0
                    error_types[error_type] += 1

                    # Add to recent errors (last 10)
                    if len(recent_errors) < 10:
                        recent_errors.append(
                            {
                                "session_id": session.session_id,
                                "error_type": error_type,
                                "error_message": error.get("message", ""),
                                "timestamp": session.start_time,
                            }
                        )

        # Error trends (last 24 hours)
        now = datetime.now()
        last_24h = now - timedelta(hours=24)

        recent_error_sessions = [
            s
            for s in recent_sessions
            if datetime.fromisoformat(s.start_time) > last_24h and len(s.errors) > 0
        ]

        return {
            "total_errors": total_errors,
            "error_rate": error_rate,
            "error_types": error_types,
            "recent_errors": recent_errors,
            "error_trends": {
                "errors_last_24h": len(recent_error_sessions),
                "sessions_analyzed": len(recent_sessions),
                "most_common_error": max(error_types.items(), key=lambda x: x[1])[0]
                if error_types
                else None,
            },
        }
    except Exception as e:
        logger.exception("Unexpected error in /debug/errors")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/health")
def api_debug_health_check():
    """Get debug system health status"""
    rag_debugger = get_debugger()

    try:
        return {
            "debug_enabled": rag_debugger.config["enabled"],
            "active_sessions": len(rag_debugger.active_sessions),
            "total_history": len(rag_debugger.trace_history),
            "breakpoints_count": len(rag_debugger.breakpoints),
            "config": rag_debugger.config,
            "status": "healthy",
        }
    except Exception as e:
        logger.exception("Unexpected error in /debug/health")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)
