"""Phase 02 TDD: runtime route walk to assert all admin POST endpoints have strict Pydantic schemas (no untyped Dict/List)."""
from __future__ import annotations

import inspect
from pathlib import Path
from fastapi.routing import APIRoute
from pydantic import BaseModel
import pytest


def test_admin_endpoints_consistent_extra_forbid(monkeypatch):
    monkeypatch.setenv("STRICT_CONFIG_SCHEMA", "forbid")
    from core.config_values import get_config
    get_config().reload()
    
    import importlib
    import routes.system_config
    import routes.models
    import routes.debug
    import routes.knowledge_base
    import routes.logging_metrics_routes
    importlib.reload(routes.system_config)
    importlib.reload(routes.models)
    importlib.reload(routes.debug)
    importlib.reload(routes.knowledge_base)
    importlib.reload(routes.logging_metrics_routes)
    
    try:
        from core.app_factory import create_app, register_routers
        from core.auth import require_admin
        
        app = create_app(test_mode=True)
        register_routers(app, data_dir=Path("/tmp/data"))
        
        admin_routes_checked = 0
        for route in app.routes:
            if not isinstance(route, APIRoute):
                continue
            
            # Kiểm tra xem route có requires_admin hay không.
            # Có thể check trong route.dependencies hoặc dependencies của route.endpoint
            is_admin_route = False
            
            # 1. Check route-level dependencies
            for dep in route.dependencies:
                if dep.dependency == require_admin:
                    is_admin_route = True
                    break
                    
            # 2. Check function signature Depends(require_admin)
            if not is_admin_route:
                sig = inspect.signature(route.endpoint)
                for param in sig.parameters.values():
                    if param.default and hasattr(param.default, "dependency") and param.default.dependency == require_admin:
                        is_admin_route = True
                        break
            
            if not is_admin_route:
                continue
                
            # Chúng ta chỉ check các admin endpoint POST/PUT/PATCH có nhận request body
            if route.methods and ("POST" in route.methods or "PUT" in route.methods or "PATCH" in route.methods):
                # Lấy signature để tìm parameters được nhận từ request body
                sig = inspect.signature(route.endpoint)
                for param in sig.parameters.values():
                    # Bỏ qua các special parameters của FastAPI
                    if param.name in ("request", "response", "_admin", "background_tasks") or param.annotation == inspect.Parameter.empty:
                        continue
                    
                    # Check xem parameter có phải là Pydantic BaseModel hay không
                    if isinstance(param.annotation, type) and issubclass(param.annotation, BaseModel):
                        admin_routes_checked += 1
                        model = param.annotation
                        # Kiểm tra model_config extra là forbid (khi env set forbid)
                        # Hoặc model_config['extra'] == 'forbid'
                        extra = model.model_config.get("extra")
                        assert extra == "forbid", (
                            f"Admin route {route.path} ({route.methods}) parameter '{param.name}' "
                            f"uses Pydantic model {model.__name__} but does not configure extra='forbid' (got {extra!r})"
                        )
                    elif param.annotation in (dict, list, 'Dict[str, Any]', 'List[str]') or "Dict" in str(param.annotation) or "List" in str(param.annotation):
                        pytest.fail(
                            f"Admin route {route.path} ({route.methods}) parameter '{param.name}' "
                            f"uses untyped annotation: {param.annotation!r}. "
                            f"Must use a dedicated Pydantic model with strict validation."
                        )
                        
        assert admin_routes_checked >= 4, f"Expected to check at least 4 admin routes with schemas, only found {admin_routes_checked}"
    finally:
        monkeypatch.undo()
        get_config().reload()
        importlib.reload(routes.system_config)
        importlib.reload(routes.models)
        importlib.reload(routes.debug)
        importlib.reload(routes.knowledge_base)
        importlib.reload(routes.logging_metrics_routes)
