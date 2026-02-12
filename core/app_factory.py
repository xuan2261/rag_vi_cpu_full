"""
FastAPI application factory: app creation, middleware, static files, route mounting.
"""

from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from core.config_values import get_config
from core.rag_logger import rag_logger


def create_app(static_dir: Path, debug_dir: Path) -> FastAPI:
    """Create and configure FastAPI application with static files."""
    rag_logger.info("STARTUP", "Initializing FastAPI app...")
    app = FastAPI(title="RAG Vietnamese CPU", version="2.3.0")
    rag_logger.info("STARTUP", "FastAPI app created successfully")

    rag_logger.info("STARTUP", f"Mounting static files from: {static_dir}")
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    rag_logger.info("STARTUP", "Static files mounted successfully")

    if debug_dir.exists():
        rag_logger.info("STARTUP", f"Mounting debug files from: {debug_dir}")
        app.mount("/debug-files", StaticFiles(directory=str(debug_dir)), name="debug-files")
        rag_logger.info("STARTUP", "Debug files mounted successfully at /debug-files")
    else:
        rag_logger.info("STARTUP", f"Debug directory not found: {debug_dir}")

    @app.get("/")
    def redirect_to_index():
        """Redirect root path to main interface."""
        return RedirectResponse(url="/static/index.html")

    return app


def register_routers(app: FastAPI, data_dir: Path):
    """Mount all API routers onto the FastAPI app."""
    from routes import ask_router
    from routes.analytics import router as analytics_router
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
    app.include_router(debug_router)
    app.include_router(models_router)
    app.include_router(kb_router)
    app.include_router(system_router)
    app.include_router(system_config_router)
    app.include_router(embedding_migration_router)
    app.include_router(logging_metrics_router)
    app.include_router(api_v1_router)
    app.include_router(analytics_router)
    app.include_router(prompts_router)
    rag_logger.info("STARTUP", "All routers included successfully")

    # Upload endpoint
    @app.post("/upload")
    def api_upload(file: UploadFile = File(...)):
        data_dir.mkdir(parents=True, exist_ok=True)
        filename = file.filename or "uploaded_file"
        dest = data_dir / filename
        with open(dest, "wb") as f:
            f.write(file.file.read())
        return {"ok": True, "saved": str(dest)}
