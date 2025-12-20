"""
Routes package cho FastAPI application.

Chứa các APIRouter cho từng nhóm endpoints:
- debug.py: Debug và tracing endpoints
- models.py: Model loading/switching endpoints
- knowledge_base.py: KB management endpoints
- system.py: Config/health/logging endpoints
"""

from .knowledge_base import init_kb_dependencies
from .models import init_model_dirs
from .state import AppState, get_app_state, init_app_state
from .system import init_system_dependencies

__all__ = [
    "AppState",
    "get_app_state",
    "init_app_state",
    "init_model_dirs",
    "init_kb_dependencies",
    "init_system_dependencies",
]
