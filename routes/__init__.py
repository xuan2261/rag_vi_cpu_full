"""
Routes package cho FastAPI application.

Chứa các APIRouter cho từng nhóm endpoints:
- debug.py: Debug và tracing endpoints
- config.py: Configuration endpoints
- kb.py: Knowledge Base management endpoints
- performance.py: Performance và logging endpoints
"""

from .state import AppState, get_app_state, init_app_state

__all__ = [
    "AppState",
    "get_app_state",
    "init_app_state",
]
