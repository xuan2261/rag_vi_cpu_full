"""Safe condition evaluator + env helpers (Phase 04 split from core.rag_debugger).

The breakpoint condition string is user-supplied (debug_config.json).
We sandbox it through ast.parse + a whitelist of comparison ops so a
config rewrite cannot pop a shell.

Also hosts the env-driven persistence toggles:
  - RAG_DEBUG_PERSIST=0  -> no disk writes, redact captured strings
  - RAG_DEBUG_DIR=<path> -> override default "debug" output dir
"""

from __future__ import annotations

import ast
import operator
import os
import re
from pathlib import Path
from typing import Any


# H10-sec — session_id is used as a filename component and as a key in the
# in-memory trace store. Reject anything that could traverse, smuggle a null
# byte, or otherwise wander out of bounds.
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _validate_session_id(session_id: str) -> str:
    if not isinstance(session_id, str) or not _SESSION_ID_RE.match(session_id):
        raise ValueError(
            f"invalid session_id: must match {_SESSION_ID_RE.pattern}"
        )
    return session_id


def _persist_enabled() -> bool:
    """RAG_DEBUG_PERSIST=0 -> no disk writes, no raw text in traces."""
    return os.environ.get("RAG_DEBUG_PERSIST", "1") == "1"


def _debug_dir() -> Path:
    return Path(os.environ.get("RAG_DEBUG_DIR", "debug"))


def _strip_value_for_redact(value: Any) -> Any:
    """When persist is off, replace string/collection content with size
    metadata so traces remain useful for length-based debugging without
    exposing PII."""
    if isinstance(value, (int, float, bool, type(None))):
        return value
    if isinstance(value, str):
        return f"<redacted:{len(value)}-chars>"
    if isinstance(value, (list, tuple)):
        return f"<redacted:list len={len(value)}>"
    if isinstance(value, dict):
        return f"<redacted:dict keys={len(value)}>"
    return f"<redacted:{type(value).__name__}>"


# Safe operators whitelist for breakpoint condition evaluation.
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

    Supports: ==, !=, <, <=, >, >=, is, is not, in, not in.
    Variables come from the kwargs dict only. No function calls allowed.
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
                    return True
                if not op_func(left, right):
                    return False
            return True

        if isinstance(node, ast.Name):
            return bool(variables.get(node.id, True))

        return True
    except Exception:
        return True


__all__ = [
    "_validate_session_id",
    "_persist_enabled",
    "_debug_dir",
    "_strip_value_for_redact",
    "_safe_eval_condition",
]
