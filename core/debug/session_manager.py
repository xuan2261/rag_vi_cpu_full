"""RAGDebugger session manager (Phase 04 split from core.rag_debugger).

Hosts the RAGDebugger class that owns active_sessions/trace_history,
breakpoint registry, and the trace_function decorator. Session-id
validation, env toggles, and the safe condition evaluator are pulled
from core.debug.safe_eval; dataclasses are pulled from
core.debug.dataclasses_models. The eager module-level singleton is
defined in core.rag_debugger (the facade) so import-time semantics
remain unchanged for callers.
"""

from __future__ import annotations

import inspect
import json
import threading
import time
import traceback
from dataclasses import asdict
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.debug.dataclasses_models import DebugBreakpoint, DebugSession, DebugTrace
from core.debug.safe_eval import (
    _debug_dir,
    _persist_enabled,
    _safe_eval_condition,
    _strip_value_for_redact,
    _validate_session_id,
)
from core.rag_logger import rag_logger


class RAGDebugger:
    """Advanced debugging system for RAG pipeline."""

    def __init__(self, config_file: str = "debug_config.json"):
        self.config_file = Path(config_file)
        self.breakpoints: Dict[str, DebugBreakpoint] = {}
        self.active_sessions: Dict[str, DebugSession] = {}
        self.trace_history: List[DebugSession] = []
        self.lock = threading.Lock()
        self._thread_local = threading.local()

        self.config = {
            "enabled": True,
            "max_sessions": 100,
            "max_traces_per_session": 1000,
            "capture_variables": True,
            "capture_stack_trace": True,
            "auto_save": True,
            "save_interval": 60,
            "detailed_logging": False,
        }

        self.load_config()
        self._setup_default_breakpoints()

        self._verbosity = None

    def _setup_default_breakpoints(self):
        default_breakpoints = [
            DebugBreakpoint("request_start", True, None, "capture",
                            ["question", "kb", "llm_model", "emb_model"]),
            DebugBreakpoint("response_complete", True, None, "capture",
                            ["answer", "citations_count", "total_time"]),
            DebugBreakpoint("canonical_answer", True, None, "capture",
                            ["answer", "total_time"]),
            DebugBreakpoint("query_preprocessing", True, None, "log",
                            ["query", "normalized_query"]),
            DebugBreakpoint("embedding_encode", True, None, "capture",
                            ["query", "embedding_time"]),
            DebugBreakpoint("faiss_search", True, None, "capture",
                            ["query", "top_k", "scores", "indices"]),
            DebugBreakpoint("bm25_search", True, None, "capture",
                            ["query", "bm25_scores"]),
            DebugBreakpoint("hybrid_fusion", True, None, "capture",
                            ["faiss_results", "bm25_results", "final_results"]),
            DebugBreakpoint("reranking", True, None, "capture",
                            ["passages", "reranked_passages", "rerank_scores"]),
            DebugBreakpoint("context_formatting", True, None, "capture",
                            ["raw_passages", "formatted_context"]),
            DebugBreakpoint("llm_generation", True, None, "capture",
                            ["prompt", "response", "tokens_used"]),
            DebugBreakpoint("error_handling", True, None, "log",
                            ["error_type", "error_message", "stack_trace"]),
        ]
        for bp in default_breakpoints:
            self.breakpoints[bp.name] = bp

    def start_session(self, session_id: str = None) -> str:
        if not self.config["enabled"]:
            return ""

        if session_id is None:
            import uuid as _uuid
            session_id = f"debug_{int(time.time() * 1000)}_{_uuid.uuid4().hex[:8]}"
        else:
            _validate_session_id(session_id)

        with self.lock:
            session = DebugSession(
                session_id=session_id,
                start_time=datetime.now().isoformat(),
                end_time=None,
                total_duration=0.0,
                traces=[],
                errors=[],
                summary={},
                last_breakpoint_time=time.perf_counter(),
            )
            self.active_sessions[session_id] = session
            self._thread_local.current_session_id = session_id

            if len(self.active_sessions) > self.config["max_sessions"]:
                oldest_session = min(self.active_sessions.keys())
                self.end_session(oldest_session)

        return session_id

    def end_session(self, session_id: str) -> Optional[DebugSession]:
        if session_id not in self.active_sessions:
            return None

        with self.lock:
            session = self.active_sessions[session_id]
            session.end_time = datetime.now().isoformat()

            start_time = datetime.fromisoformat(session.start_time)
            end_time = datetime.fromisoformat(session.end_time)
            session.total_duration = (end_time - start_time).total_seconds()
            session.summary = self._generate_session_summary(session)

            self.trace_history.append(session)
            del self.active_sessions[session_id]

            if getattr(self._thread_local, "current_session_id", None) == session_id:
                self._thread_local.current_session_id = None

            if len(self.trace_history) > self.config["max_sessions"]:
                self.trace_history = self.trace_history[-self.config["max_sessions"]:]

        if self.config["auto_save"] and _persist_enabled():
            self.save_session(session)

        return session

    def breakpoint(self, name: str, **kwargs) -> Any:
        if not self.config["enabled"] or name not in self.breakpoints:
            return kwargs.get("return_value")

        bp = self.breakpoints[name]
        if not bp.enabled:
            return kwargs.get("return_value")

        if bp.condition:
            if not _safe_eval_condition(bp.condition, kwargs):
                return kwargs.get("return_value")

        frame = inspect.currentframe().f_back
        function_name = frame.f_code.co_name
        line_number = frame.f_lineno

        captured_vars: Dict[str, Any] = {}
        if self.config["capture_variables"]:
            persist = _persist_enabled()
            redact = _strip_value_for_redact if not persist else None
            for var_name, value in kwargs.items():
                if var_name in ("session_id", "execution_time", "memory_usage", "error", "return_value"):
                    continue
                serialized = self._serialize_value(value)
                captured_vars[var_name] = redact(serialized) if redact else serialized

            if bp.capture_vars:
                for var_name in bp.capture_vars:
                    if var_name in kwargs:
                        serialized = self._serialize_value(kwargs[var_name])
                        captured_vars[var_name] = redact(serialized) if redact else serialized
                    elif var_name in frame.f_locals:
                        serialized = self._serialize_value(frame.f_locals[var_name])
                        captured_vars[var_name] = redact(serialized) if redact else serialized

        current_time = time.perf_counter()
        provided_execution_time = kwargs.get("execution_time", 0.0)
        session_id = kwargs.get("session_id", "default")

        if provided_execution_time == 0.0 and session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            if session.last_breakpoint_time > 0:
                provided_execution_time = current_time - session.last_breakpoint_time

        trace = DebugTrace(
            timestamp=datetime.now().isoformat(),
            session_id=session_id,
            step_name=name,
            function_name=function_name,
            line_number=line_number,
            variables=captured_vars,
            execution_time=provided_execution_time,
            memory_usage=kwargs.get("memory_usage", 0.0),
            error=kwargs.get("error"),
        )

        if session_id in self.active_sessions:
            self.active_sessions[session_id].last_breakpoint_time = current_time

        session_id = trace.session_id
        if session_id in self.active_sessions:
            with self.lock:
                session = self.active_sessions[session_id]
                session.traces.append(trace)
                if len(session.traces) > self.config["max_traces_per_session"]:
                    session.traces = session.traces[-self.config["max_traces_per_session"]:]

        if bp.action == "log":
            self._log_breakpoint(trace)
        elif bp.action == "capture":
            self._capture_breakpoint(trace)
        elif bp.action == "callback" and bp.callback:
            bp.callback(trace)

        return kwargs.get("return_value")

    def trace_function(self, session_id: str = None):
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                if not self.config["enabled"]:
                    return func(*args, **kwargs)

                actual_session_id = session_id
                if actual_session_id is None:
                    actual_session_id = kwargs.get("session_id")
                    if actual_session_id is None:
                        actual_session_id = getattr(
                            self._thread_local, "current_session_id", "default"
                        )

                start_time = time.perf_counter()
                function_name = func.__name__

                try:
                    result = func(*args, **kwargs)
                    execution_time = time.perf_counter() - start_time

                    bp_name = f"function_{function_name}"
                    if bp_name not in self.breakpoints:
                        self.breakpoints[bp_name] = DebugBreakpoint(
                            name=bp_name,
                            enabled=True,
                            action="capture",
                            capture_vars=["args", "kwargs", "result", "execution_time"],
                        )

                    self.breakpoint(
                        bp_name,
                        session_id=actual_session_id,
                        function_name=function_name,
                        args=self._serialize_value(args),
                        kwargs=self._serialize_value(kwargs),
                        result=self._serialize_value(result),
                        execution_time=execution_time,
                        return_value=result,
                    )
                    return result

                except Exception as e:
                    execution_time = time.perf_counter() - start_time
                    error_info = {
                        "type": type(e).__name__,
                        "message": str(e),
                        "traceback": traceback.format_exc(),
                    }

                    if "error_handling" not in self.breakpoints:
                        self.breakpoints["error_handling"] = DebugBreakpoint(
                            name="error_handling",
                            enabled=True,
                            action="log",
                            capture_vars=["error_type", "error_message", "stack_trace"],
                        )

                    self.breakpoint(
                        "error_handling",
                        session_id=actual_session_id,
                        function_name=function_name,
                        error_type=type(e).__name__,
                        error_message=str(e),
                        stack_trace=traceback.format_exc(),
                        execution_time=execution_time,
                    )

                    if actual_session_id in self.active_sessions:
                        with self.lock:
                            self.active_sessions[actual_session_id].errors.append(error_info)
                    raise

            return wrapper

        return decorator

    def get_session_traces(self, session_id: str) -> List[DebugTrace]:
        if session_id in self.active_sessions:
            return self.active_sessions[session_id].traces.copy()
        for session in self.trace_history:
            if session.session_id == session_id:
                return session.traces.copy()
        return []

    def get_session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        if session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            return self._generate_session_summary(session)
        for session in self.trace_history:
            if session.session_id == session_id:
                return session.summary
        return None

    def search_traces(self, **filters) -> List[DebugTrace]:
        results: List[DebugTrace] = []
        for session in self.active_sessions.values():
            results.extend(self._filter_traces(session.traces, filters))
        for session in self.trace_history:
            results.extend(self._filter_traces(session.traces, filters))
        return results

    def _filter_traces(self, traces: List[DebugTrace], filters: Dict[str, Any]) -> List[DebugTrace]:
        filtered: List[DebugTrace] = []
        for trace in traces:
            match = True
            for key, value in filters.items():
                if key == "step_name" and trace.step_name != value:
                    match = False
                    break
                elif key == "function_name" and trace.function_name != value:
                    match = False
                    break
                elif key == "has_error" and bool(trace.error) != value:
                    match = False
                    break
                elif key == "min_execution_time" and trace.execution_time < value:
                    match = False
                    break
                elif key == "max_execution_time" and trace.execution_time > value:
                    match = False
                    break
            if match:
                filtered.append(trace)
        return filtered

    def _generate_session_summary(self, session: DebugSession) -> Dict[str, Any]:
        if not session.traces:
            return {}
        execution_times = [t.execution_time for t in session.traces if t.execution_time > 0]
        memory_usages = [t.memory_usage for t in session.traces if t.memory_usage > 0]
        return {
            "total_traces": len(session.traces),
            "total_errors": len(session.errors),
            "steps_executed": list({t.step_name for t in session.traces}),
            "functions_called": list({t.function_name for t in session.traces}),
            "total_execution_time": sum(execution_times),
            "average_execution_time": sum(execution_times) / len(execution_times)
            if execution_times else 0,
            "max_execution_time": max(execution_times) if execution_times else 0,
            "average_memory_usage": sum(memory_usages) / len(memory_usages)
            if memory_usages else 0,
            "max_memory_usage": max(memory_usages) if memory_usages else 0,
        }

    @property
    def verbosity(self):
        if self._verbosity is None:
            try:
                from core.config_values import get_config
                cfg = get_config()
                self._verbosity = getattr(cfg, "DEBUG_VERBOSITY", "standard")
            except Exception:
                self._verbosity = "standard"
        return self._verbosity

    def _serialize_value(self, value: Any) -> Any:
        try:
            if isinstance(value, (int, float, bool, type(None))):
                return value
            elif isinstance(value, str):
                max_len = 200 if self.verbosity != "verbose" else 1000
                if len(value) > max_len:
                    return value[:max_len] + f"... [{len(value)} chars total]"
                return value
            elif isinstance(value, (list, tuple)):
                max_items = 5 if self.verbosity == "compact" else 10
                serialized = [self._serialize_value(item) for item in value[:max_items]]
                if len(value) > max_items:
                    serialized.append(f"... [{len(value)} items total]")
                return serialized
            elif isinstance(value, dict):
                max_keys = 5 if self.verbosity == "compact" else 10
                serialized: Dict[str, Any] = {}
                for k, v in list(value.items())[:max_keys]:
                    serialized[k] = self._serialize_value(v)
                if len(value) > max_keys:
                    serialized["_truncated"] = f"{len(value)} keys total"
                return serialized
            else:
                s = str(value)
                max_len = 200 if self.verbosity != "verbose" else 1000
                return s[:max_len] + "..." if len(s) > max_len else s
        except Exception:
            return "<serialization_error>"

    def _log_breakpoint(self, trace: DebugTrace):
        if self.config["detailed_logging"]:
            rag_logger.debug(
                "DEBUG_SESSION",
                f"{trace.step_name} @ {trace.function_name}:{trace.line_number}",
            )
            if trace.variables:
                rag_logger.debug("DEBUG_SESSION", f"Variables: {trace.variables}")

    def _capture_breakpoint(self, trace: DebugTrace):
        pass

    def save_session(self, session: DebugSession):
        try:
            debug_dir = _debug_dir()
            debug_dir.mkdir(parents=True, exist_ok=True)
            session_file = debug_dir / f"debug_session_{session.session_id}.json"
            with open(session_file, "w", encoding="utf-8") as f:
                json.dump(asdict(session), f, indent=2, ensure_ascii=False, default=str)
        except Exception as e:
            rag_logger.error("DEBUG_SESSION", f"Error saving debug session: {e}")

    def clear_all_sessions(self):
        try:
            with self.lock:
                self.active_sessions.clear()
                self.trace_history.clear()

            debug_dir = Path("debug")
            if debug_dir.exists():
                deleted_count = 0
                for file_path in debug_dir.glob("debug_session_*.json"):
                    try:
                        file_path.unlink()
                        deleted_count += 1
                        rag_logger.info(
                            "DEBUG_SESSION", f"Deleted debug session file: {file_path.name}"
                        )
                    except Exception as e:
                        rag_logger.error(
                            "DEBUG_SESSION", f"Error deleting file {file_path.name}: {e}"
                        )

                rag_logger.info(
                    "DEBUG_SESSION",
                    f"Successfully deleted {deleted_count} debug session files",
                )
                return {"success": True, "deleted_files": deleted_count}
            else:
                rag_logger.info("DEBUG_SESSION", "Debug directory does not exist")
                return {"success": True, "deleted_files": 0}

        except Exception as e:
            rag_logger.error("DEBUG_SESSION", f"Error clearing debug sessions: {e}")
            return {"success": False, "error": str(e)}

    def load_config(self):
        if self.config_file.exists():
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    loaded_config = json.load(f)
                self.config.update(loaded_config)
            except Exception as e:
                rag_logger.error("DEBUG_SESSION", f"Error loading debug config: {e}")

    def save_config(self):
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            rag_logger.error("DEBUG_SESSION", f"Error saving debug config: {e}")


__all__ = ["RAGDebugger"]
