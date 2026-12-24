"""
FastAPI application factory: app creation, middleware, static files, route mounting.

`create_app(test_mode=True)` MUST register the same middleware, exception
handlers, and routers as production. Only optional StaticFiles mounts and
filesystem side-effects (data/index dir creation) MAY be skipped in tests.
This contract is enforced by tests/test_app_factory_test_mode.py.
"""

import os
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from core.config_values import get_config
from core.rag_logger import rag_logger


def _parse_cors_origins() -> List[str]:
    """Read HVHQ_CORS_ORIGINS env. Empty/unset => deny-all (empty list)."""
    raw = os.getenv("HVHQ_CORS_ORIGINS", "").strip()
    if not raw:
        return []
    origins: List[str] = []
    for item in raw.split(","):
        origin = item.strip()
        if not origin:
            continue
        if origin == "*":
            rag_logger.warning(
                "STARTUP",
                "[STARTUP] CORS: rejecting wildcard origin '*' because "
                "allow_credentials=True; set explicit origins instead.",
            )
            continue
        origins.append(origin)
    return origins


def _register_cors_middleware(app: FastAPI) -> None:
    """Register CORSMiddleware with explicit allowlist. Default deny-all.

    Always register the middleware so the stack is identical between
    test_mode and production (per tests/test_app_factory_test_mode.py).
    With an empty allowlist, starlette emits no CORS headers, which is
    the deny-by-default state we want.
    """
    origins = _parse_cors_origins()
    if not origins:
        rag_logger.warning(
            "STARTUP",
            "[STARTUP] CORS: deny-by-default (HVHQ_CORS_ORIGINS unset). "
            "Set explicit origins to enable cross-origin requests.",
        )
    else:
        rag_logger.info(
            "STARTUP",
            f"[STARTUP] CORS: allowlist={origins}",
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )


def create_app(
    static_dir: Optional[Path] = None,
    debug_dir: Optional[Path] = None,
    test_mode: bool = False,
) -> FastAPI:
    """Create and configure FastAPI application.

    Args:
        static_dir: Frontend static-files directory. Mounted at /static when
            it exists. In test_mode, a missing/None static_dir is silently
            skipped instead of raising.
        debug_dir: Debug session JSON directory. Mounted at /debug-files when
            it exists.
        test_mode: When True, skip optional StaticFiles mounts if their
            directories are missing. MUST NOT skip middleware, exception
            handlers, or routers — those are security-critical and tested
            for parity with production.
    """
    from core.auth import validate_token_strength

    validate_token_strength()
    rag_logger.info("STARTUP", "Initializing FastAPI app...")
    # Disable interactive docs in non-debug deployments — /openapi.json,
    # /docs, /redoc enumerate the entire API surface to unauthenticated
    # callers. Re-enable only when HVHQ_ENABLE_API_DOCS=1.
    docs_enabled = os.getenv("HVHQ_ENABLE_API_DOCS", "").strip() == "1"
    app = FastAPI(
        title="RAG Vietnamese CPU",
        version="2.3.0",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )
    rag_logger.info(
        "STARTUP",
        f"FastAPI app created (interactive docs={'on' if docs_enabled else 'off'})",
    )

    _register_cors_middleware(app)

    @app.middleware("http")
    async def _security_headers_middleware(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    from core.error_handlers import register_exception_handlers
    register_exception_handlers(app)

    if static_dir is not None and Path(static_dir).exists():
        rag_logger.info("STARTUP", f"Mounting static files from: {static_dir}")
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        rag_logger.info("STARTUP", "Static files mounted successfully")
    elif not test_mode:
        rag_logger.info("STARTUP", f"Static dir not mounted: {static_dir}")

    # NOTE: /debug-files is intentionally NOT mounted (Phase 01 Cycle 5).
    # Debug JSON files are served by the authed /debug/files/{name} endpoint
    # so that an unauthenticated attacker on the LAN cannot read traces.
    if debug_dir is not None and not test_mode:
        rag_logger.info(
            "STARTUP",
            f"Debug dir set ({debug_dir}); served via authed /debug/files/{{name}}",
        )

    @app.get("/")
    def redirect_to_index():
        """Redirect root path to main interface."""
        return RedirectResponse(url="/static/index.html")

    return app


def register_routers(app: FastAPI, data_dir: Path):
    """Mount all API routers onto the FastAPI app."""
    from routes import ask_router
    from routes.ask_session_endpoints import router as ask_session_router
    from routes.analytics import router as analytics_router
    from routes.analytics_routing import router as analytics_routing_router
    from routes.api_v1 import init_api_v1_dependencies
    from routes.api_v1 import router as api_v1_router
    from routes.debug import router as debug_router
    from routes.knowledge_base import router as kb_router
    from routes.models import router as models_router
    from routes.prompts import router as prompts_router
    from routes.state import get_app_state
    from routes.system import router as system_router
    from routes.system_config import router as system_config_router
    from routes.embedding_migration_routes import router as embedding_migration_router
    from routes.logging_metrics_routes import router as logging_metrics_router

    cfg = get_config()

    # Initialize API v1 dependencies
    init_api_v1_dependencies(
        app_state_getter=get_app_state,
        data_dir=cfg.DATA_DIR,
        index_dir=cfg.INDEX_DIR,
    )

    app.include_router(ask_router)
    app.include_router(ask_session_router)
    app.include_router(debug_router)
    app.include_router(models_router)
    app.include_router(kb_router)
    app.include_router(system_router)
    app.include_router(system_config_router)
    app.include_router(embedding_migration_router)
    app.include_router(logging_metrics_router)
    app.include_router(api_v1_router)
    app.include_router(analytics_router)
    app.include_router(analytics_routing_router)
    app.include_router(prompts_router)
    rag_logger.info("STARTUP", "All routers included successfully")

    # Upload endpoint — uses save_upload_safely (Phase 01 Cycle 7) for
    # filename validation, extension allowlist, size cap, MIME sniff, and
    # TOCTOU-safe atomic create. Shared with /kbs/{kb}/upload.
    from core.auth import require_admin
    from core.upload_safety import save_upload_safely

    @app.post("/upload", dependencies=[Depends(require_admin)])
    def api_upload(file: UploadFile = File(...)):
        saved = save_upload_safely(file, data_dir)
        return {"ok": True, "saved": saved.name}
