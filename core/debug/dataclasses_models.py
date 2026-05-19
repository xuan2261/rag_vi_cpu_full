"""Debug dataclasses (Phase 04 split from core.rag_debugger).

DebugBreakpoint configures a named tracepoint; DebugTrace captures one
hit; DebugSession aggregates traces between start_session/end_session.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional


@dataclass
class DebugBreakpoint:
    """Debug breakpoint configuration."""

    name: str
    enabled: bool = True
    condition: Optional[str] = None
    action: str = "log"
    capture_vars: List[str] = None
    callback: Optional[Callable] = None


@dataclass
class DebugTrace:
    """Single debug trace entry."""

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
    """Debug session containing multiple traces."""

    session_id: str
    start_time: str
    end_time: Optional[str]
    total_duration: float
    traces: List[DebugTrace]
    errors: List[Dict[str, Any]]
    summary: Dict[str, Any]
    last_breakpoint_time: float = 0.0


__all__ = ["DebugBreakpoint", "DebugTrace", "DebugSession"]
