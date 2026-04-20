"""
Advanced Step-by-Step Debugging System for RAG Pipeline
Provides breakpoint logging, detailed tracing, and intermediate results capture
"""

import ast
import inspect
import json
import operator
import threading
import time
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# Safe operators whitelist for breakpoint condition evaluation
_SAFE_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _safe_resolve(node: ast.AST, variables: dict):
    """Resolve AST node to a Python value (names, constants only)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return variables.get(node.id)
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")


def _safe_eval_condition(condition: str, variables: dict) -> bool:
    """Safely evaluate a simple comparison expression.

    Supports: ==, !=, <, <=, >, >=, is, is not, in, not in
    Variables from kwargs dict only. No function calls allowed.

    Examples:
        "top_k > 5"
        "kb_name == 'default'"
        "score >= 0.5"
    """
    try:
        tree = ast.parse(condition, mode="eval")
        node = tree.body

        if isinstance(node, ast.Compare):
            left = _safe_resolve(node.left, variables)
            for op_node, comparator in zip(node.ops, node.comparators):
                right = _safe_resolve(comparator, variables)
                op_func = _SAFE_OPS.get(type(op_node))
                if op_func is None:
                    return True  # Unknown op → don't filter
                if not op_func(left, right):
                    return False
            return True

        # Allow simple Name (truthy check: "enabled")
        if isinstance(node, ast.Name):
            return bool(variables.get(node.id, True))

        # Reject everything else (function calls, subscripts, etc.)
        return True
    except Exception:
        return True  # On error, don't filter


@dataclass
class DebugBreakpoint:
    """Debug breakpoint configuration"""

    name: str
    enabled: bool = True
    condition: Optional[str] = None  # Python expression to evaluate
    action: str = "log"  # "log", "pause", "capture", "callback"
    capture_vars: List[str] = None  # Variables to capture
    callback: Optional[Callable] = None


@dataclass
class DebugTrace:
    """Single debug trace entry"""

    timestamp: str
    session_id: str
    step_name: str
    function_name: str
    line_number: int
    variables: Dict[str, Any]
    execution_time: float
    memory_usage: float
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DebugSession:
    """Debug session containing multiple traces"""

    session_id: str
    start_time: str
    end_time: Optional[str]
    total_duration: float
    traces: List[DebugTrace]
    errors: List[Dict[str, Any]]
    summary: Dict[str, Any]
    last_breakpoint_time: float = (
        0.0  # Track time of last breakpoint for auto-calculating execution_time
    )


class RAGDebugger:
    """Advanced debugging system for RAG pipeline"""

    def __init__(self, config_file: str = "debug_config.json"):
        self.config_file = Path(config_file)
        self.breakpoints: Dict[str, DebugBreakpoint] = {}
        self.active_sessions: Dict[str, DebugSession] = {}
        self.trace_history: List[DebugSession] = []
        self.lock = threading.Lock()
        self._thread_local = threading.local()

        # Debug configuration
        self.config = {
            "enabled": True,
            "max_sessions": 100,
            "max_traces_per_session": 1000,
            "capture_variables": True,
            "capture_stack_trace": True,
            "auto_save": True,
            "save_interval": 60,  # seconds
            "detailed_logging": False,
        }

        self.load_config()
        self._setup_default_breakpoints()

        # Verbosity level — lazy-loaded from config to avoid import cycle
        self._verbosity = None

    def _setup_default_breakpoints(self):
        """Setup default breakpoints for RAG pipeline"""
        default_breakpoints = [
            # Request lifecycle
            DebugBreakpoint(
                "request_start",
                True,
                None,
                "capture",
                ["question", "kb", "llm_model", "emb_model"],
            ),
            DebugBreakpoint(
                "response_complete",
                True,
                None,
                "capture",
                ["answer", "citations_count", "total_time"],
            ),
            DebugBreakpoint(
                "canonical_answer", True, None, "capture", ["answer", "total_time"]
            ),
            # RAG pipeline steps
            DebugBreakpoint(
                "query_preprocessing", True, None, "log", ["query", "normalized_query"]
            ),
            DebugBreakpoint(
                "embedding_encode", True, None, "capture", ["query", "embedding_time"]
            ),
            DebugBreakpoint(
                "faiss_search",
                True,
                None,
                "capture",
                ["query", "top_k", "scores", "indices"],
            ),
            DebugBreakpoint(
                "bm25_search", True, None, "capture", ["query", "bm25_scores"]
            ),
            DebugBreakpoint(
                "hybrid_fusion",
                True,
                None,
                "capture",
                ["faiss_results", "bm25_results", "final_results"],
            ),
            DebugBreakpoint(
                "reranking",
                True,
                None,
                "capture",
                ["passages", "reranked_passages", "rerank_scores"],
            ),
            DebugBreakpoint(
                "context_formatting",
                True,
                None,
                "capture",
                ["raw_passages", "formatted_context"],
            ),
            DebugBreakpoint(
                "llm_generation",
                True,
                None,
                "capture",
                ["prompt", "response", "tokens_used"],
            ),
            # Error handling
            DebugBreakpoint(
                "error_handling",
                True,
                None,
                "log",
                ["error_type", "error_message", "stack_trace"],
            ),
        ]

        for bp in default_breakpoints:
            self.breakpoints[bp.name] = bp

    def start_session(self, session_id: str = None) -> str:
        """Start a new debug session"""
        if not self.config["enabled"]:
            return ""

        if session_id is None:
            session_id = f"debug_{int(time.time() * 1000)}"

        with self.lock:
            session = DebugSession(
                session_id=session_id,
                start_time=datetime.now().isoformat(),
                end_time=None,
                total_duration=0.0,
                traces=[],
                errors=[],
                summary={},
                last_breakpoint_time=time.perf_counter(),  # Initialize for auto execution_time calculation
            )

            self.active_sessions[session_id] = session

            # Set current session in thread-local storage
            self._thread_local.current_session_id = session_id

            # Cleanup old sessions if needed
            if len(self.active_sessions) > self.config["max_sessions"]:
                oldest_session = min(self.active_sessions.keys())
                self.end_session(oldest_session)

        return session_id

    def end_session(self, session_id: str) -> Optional[DebugSession]:
        """End a debug session and return summary"""
        if session_id not in self.active_sessions:
            return None

        with self.lock:
            session = self.active_sessions[session_id]
            session.end_time = datetime.now().isoformat()

            # Calculate total duration based on start/end time
            start_time = datetime.fromisoformat(session.start_time)
            end_time = datetime.fromisoformat(session.end_time)
            session.total_duration = (end_time - start_time).total_seconds()

            # Generate summary
            session.summary = self._generate_session_summary(session)

            # Move to history
            self.trace_history.append(session)
            del self.active_sessions[session_id]

            # Clear thread-local session if it matches
            if getattr(self._thread_local, "current_session_id", None) == session_id:
                self._thread_local.current_session_id = None

            # Keep only recent history
            if len(self.trace_history) > self.config["max_sessions"]:
                self.trace_history = self.trace_history[-self.config["max_sessions"] :]

        if self.config["auto_save"]:
            self.save_session(session)

        return session

    def breakpoint(self, name: str, **kwargs) -> Any:
        """Hit a breakpoint and capture debug information"""
        if not self.config["enabled"] or name not in self.breakpoints:
            return kwargs.get("return_value")

        bp = self.breakpoints[name]
        if not bp.enabled:
            return kwargs.get("return_value")

        # Check condition if specified (safe evaluator, no arbitrary code execution)
        if bp.condition:
            if not _safe_eval_condition(bp.condition, kwargs):
                return kwargs.get("return_value")

        # Get caller information
        frame = inspect.currentframe().f_back
        function_name = frame.f_code.co_name
        line_number = frame.f_lineno

        # Capture variables
        captured_vars = {}
        if self.config["capture_variables"]:
            # First, capture all kwargs (comprehensive capture)
            for var_name, value in kwargs.items():
                if var_name not in [
                    "session_id",
                    "execution_time",
                    "memory_usage",
                    "error",
                    "return_value",
                ]:
                    captured_vars[var_name] = self._serialize_value(value)

            # Then, capture specific variables if defined
            if bp.capture_vars:
                for var_name in bp.capture_vars:
                    if var_name in kwargs:
                        captured_vars[var_name] = self._serialize_value(
                            kwargs[var_name]
                        )
                    elif var_name in frame.f_locals:
                        captured_vars[var_name] = self._serialize_value(
                            frame.f_locals[var_name]
                        )

        # Calculate execution_time automatically if not provided
        current_time = time.perf_counter()
        provided_execution_time = kwargs.get("execution_time", 0.0)
        session_id = kwargs.get("session_id", "default")

        # Auto-calculate execution_time from last breakpoint if not explicitly provided
        if provided_execution_time == 0.0 and session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            if session.last_breakpoint_time > 0:
                provided_execution_time = current_time - session.last_breakpoint_time

        # Create trace entry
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

        # Update last_breakpoint_time for next auto-calculation
        if session_id in self.active_sessions:
            self.active_sessions[session_id].last_breakpoint_time = current_time

        # Add trace to active session
        session_id = trace.session_id
        if session_id in self.active_sessions:
            with self.lock:
                session = self.active_sessions[session_id]
                session.traces.append(trace)

                # Limit traces per session
                if len(session.traces) > self.config["max_traces_per_session"]:
                    session.traces = session.traces[
                        -self.config["max_traces_per_session"] :
                    ]

        # Execute breakpoint action
        if bp.action == "log":
            self._log_breakpoint(trace)
        elif bp.action == "capture":
            self._capture_breakpoint(trace)
        elif bp.action == "callback" and bp.callback:
            bp.callback(trace)

        return kwargs.get("return_value")

    def trace_function(self, session_id: str = None):
        """Decorator to automatically trace function execution"""

        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                if not self.config["enabled"]:
                    return func(*args, **kwargs)

                # Try to get session_id from various sources
                actual_session_id = session_id
                if actual_session_id is None:
                    # Try to get from kwargs
                    actual_session_id = kwargs.get("session_id")
                    # Try to get from thread-local storage
                    if actual_session_id is None:
                        actual_session_id = getattr(
                            self._thread_local, "current_session_id", "default"
                        )

                start_time = time.perf_counter()
                function_name = func.__name__

                try:
                    # Execute function
                    result = func(*args, **kwargs)
                    execution_time = time.perf_counter() - start_time

                    # Create trace - ensure breakpoint exists first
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

                    # Log error - ensure breakpoint exists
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

                    # Add to session errors
                    if actual_session_id in self.active_sessions:
                        with self.lock:
                            self.active_sessions[actual_session_id].errors.append(
                                error_info
                            )

                    raise

            return wrapper

        return decorator

    def get_session_traces(self, session_id: str) -> List[DebugTrace]:
        """Get all traces for a session"""
        if session_id in self.active_sessions:
            return self.active_sessions[session_id].traces.copy()

        # Search in history
        for session in self.trace_history:
            if session.session_id == session_id:
                return session.traces.copy()

        return []

    def get_session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get summary for a session"""
        if session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            return self._generate_session_summary(session)

        # Search in history
        for session in self.trace_history:
            if session.session_id == session_id:
                return session.summary

        return None

    def search_traces(self, **filters) -> List[DebugTrace]:
        """Search traces with filters"""
        results = []

        # Search active sessions
        for session in self.active_sessions.values():
            results.extend(self._filter_traces(session.traces, filters))

        # Search history
        for session in self.trace_history:
            results.extend(self._filter_traces(session.traces, filters))

        return results

    def _filter_traces(
        self, traces: List[DebugTrace], filters: Dict[str, Any]
    ) -> List[DebugTrace]:
        """Filter traces based on criteria"""
        filtered = []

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
        """Generate summary statistics for a session"""
        if not session.traces:
            return {}

        # Calculate statistics
        execution_times = [
            t.execution_time for t in session.traces if t.execution_time > 0
        ]
        memory_usages = [t.memory_usage for t in session.traces if t.memory_usage > 0]

        summary = {
            "total_traces": len(session.traces),
            "total_errors": len(session.errors),
            "steps_executed": list(set(t.step_name for t in session.traces)),
            "functions_called": list(set(t.function_name for t in session.traces)),
            "total_execution_time": sum(execution_times),
            "average_execution_time": sum(execution_times) / len(execution_times)
            if execution_times
            else 0,
            "max_execution_time": max(execution_times) if execution_times else 0,
            "average_memory_usage": sum(memory_usages) / len(memory_usages)
            if memory_usages
            else 0,
            "max_memory_usage": max(memory_usages) if memory_usages else 0,
        }

        return summary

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
        """Serialize value for JSON storage with verbosity-aware truncation."""
        try:
            if isinstance(value, (int, float, bool, type(None))):
                return value
            elif isinstance(value, str):
                # String cap varies by verbosity
                max_len = 200 if self.verbosity != "verbose" else 1000
                if len(value) > max_len:
                    return value[:max_len] + f"... [{len(value)} chars total]"
                return value
            elif isinstance(value, (list, tuple)):
                max_items = 5 if self.verbosity == "compact" else 10
                serialized = [
                    self._serialize_value(item) for item in value[:max_items]
                ]
                if len(value) > max_items:
                    serialized.append(f"... [{len(value)} items total]")
                return serialized
            elif isinstance(value, dict):
                max_keys = 5 if self.verbosity == "compact" else 10
                serialized = {}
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
        """Log breakpoint information"""
        if self.config["detailed_logging"]:
            print(
                f"[DEBUG] {trace.step_name} @ {trace.function_name}:{trace.line_number}"
            )
            if trace.variables:
                print(f"  Variables: {trace.variables}")

    def _capture_breakpoint(self, trace: DebugTrace):
        """Capture breakpoint information for later analysis"""
        # This is handled by adding to session traces
        pass

    def save_session(self, session: DebugSession):
        """Save session to file in debug/ directory"""
        try:
            # Ensure debug directory exists
            debug_dir = Path("debug")
            debug_dir.mkdir(exist_ok=True)

            session_file = debug_dir / f"debug_session_{session.session_id}.json"
            with open(session_file, "w", encoding="utf-8") as f:
                json.dump(asdict(session), f, indent=2, ensure_ascii=False, default=str)
        except Exception as e:
            print(f"Error saving debug session: {e}")

    def clear_all_sessions(self):
        """Clear all debug sessions from memory and delete all debug files"""
        try:
            # Clear memory
            with self.lock:
                self.active_sessions.clear()
                self.trace_history.clear()

            # Delete all debug session files
            debug_dir = Path("debug")
            if debug_dir.exists():
                deleted_count = 0
                for file_path in debug_dir.glob("debug_session_*.json"):
                    try:
                        file_path.unlink()
                        deleted_count += 1
                        print(f"Deleted debug session file: {file_path.name}")
                    except Exception as e:
                        print(f"Error deleting file {file_path.name}: {e}")

                print(f"Successfully deleted {deleted_count} debug session files")
                return {"success": True, "deleted_files": deleted_count}
            else:
                print("Debug directory does not exist")
                return {"success": True, "deleted_files": 0}

        except Exception as e:
            print(f"Error clearing debug sessions: {e}")
            return {"success": False, "error": str(e)}

    def load_config(self):
        """Load debug configuration"""
        if self.config_file.exists():
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    loaded_config = json.load(f)
                self.config.update(loaded_config)
            except Exception as e:
                print(f"Error loading debug config: {e}")

    def save_config(self):
        """Save debug configuration"""
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving debug config: {e}")


# Global debugger instance
rag_debugger = RAGDebugger()
