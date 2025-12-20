"""
Application State Management cho FastAPI Dependency Injection

Module này cung cấp một cách để truy cập global state từ các routers
mà không cần circular imports.
"""

from typing import Any, Callable, Optional


class AppState:
    """
    Singleton class để quản lý application state.
    Được sử dụng để chia sẻ state giữa main app và các routers.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # Core components (set by main app)
        self._llm_loader: Optional[Callable] = None
        self._emb_loader: Optional[Callable] = None
        self._index_loader: Optional[Callable] = None
        self._reranker_loader: Optional[Callable] = None

        # Managers
        self._kb_manager: Any = None
        self._app_config: Any = None

        # Loggers and debuggers
        self._rag_logger: Any = None
        self._rag_debugger: Any = None
        self._model_tracker: Any = None

        # Configuration values
        self._config: dict = {}

        # Current model paths
        self._current_llm_path: str = ""
        self._current_emb_path: str = ""

    # ==================== Setters ====================

    def set_llm_loader(self, loader: Callable):
        self._llm_loader = loader

    def set_emb_loader(self, loader: Callable):
        self._emb_loader = loader

    def set_index_loader(self, loader: Callable):
        self._index_loader = loader

    def set_reranker_loader(self, loader: Callable):
        self._reranker_loader = loader

    def set_kb_manager(self, manager):
        self._kb_manager = manager

    def set_app_config(self, config):
        self._app_config = config

    def set_rag_logger(self, logger):
        self._rag_logger = logger

    def set_rag_debugger(self, debugger):
        self._rag_debugger = debugger

    def set_model_tracker(self, tracker):
        self._model_tracker = tracker

    def set_config(self, key: str, value: Any):
        self._config[key] = value

    def set_current_llm_path(self, path: str):
        self._current_llm_path = path

    def set_current_emb_path(self, path: str):
        self._current_emb_path = path

    # ==================== Getters ====================

    def get_llm(self, model_path=None):
        if self._llm_loader:
            return self._llm_loader(model_path)
        raise RuntimeError("LLM loader not initialized")

    def get_emb(self, model_path=None):
        if self._emb_loader:
            return self._emb_loader(model_path)
        raise RuntimeError("Embedding loader not initialized")

    def get_index(self, kb: str):
        if self._index_loader:
            return self._index_loader(kb)
        raise RuntimeError("Index loader not initialized")

    def get_reranker(self):
        if self._reranker_loader:
            return self._reranker_loader()
        return None

    @property
    def kb_manager(self):
        return self._kb_manager

    @property
    def app_config(self):
        return self._app_config

    @property
    def rag_logger(self):
        return self._rag_logger

    @property
    def rag_debugger(self):
        return self._rag_debugger

    @property
    def model_tracker(self):
        return self._model_tracker

    @property
    def current_llm_path(self):
        return self._current_llm_path

    @property
    def current_emb_path(self):
        return self._current_emb_path

    @property
    def llm_loader(self):
        return self._llm_loader

    @property
    def emb_loader(self):
        return self._emb_loader

    def get_config(self, key: str, default=None):
        return self._config.get(key, default)


# Singleton instance
_app_state = None


def get_app_state() -> AppState:
    """Get the singleton AppState instance"""
    global _app_state
    if _app_state is None:
        _app_state = AppState()
    return _app_state


def init_app_state(
    llm_loader=None,
    emb_loader=None,
    index_loader=None,
    reranker_loader=None,
    kb_manager=None,
    app_config=None,
    rag_logger=None,
    rag_debugger=None,
    model_tracker=None,
    current_llm_path=None,
    current_emb_path=None,
    **config,
) -> AppState:
    """
    Initialize the AppState with all required components.
    Called once during application startup.
    """
    state = get_app_state()

    if llm_loader:
        state.set_llm_loader(llm_loader)
    if emb_loader:
        state.set_emb_loader(emb_loader)
    if index_loader:
        state.set_index_loader(index_loader)
    if reranker_loader:
        state.set_reranker_loader(reranker_loader)
    if kb_manager:
        state.set_kb_manager(kb_manager)
    if app_config:
        state.set_app_config(app_config)
    if rag_logger:
        state.set_rag_logger(rag_logger)
    if rag_debugger:
        state.set_rag_debugger(rag_debugger)
    if model_tracker:
        state.set_model_tracker(model_tracker)
    if current_llm_path:
        state.set_current_llm_path(current_llm_path)
    if current_emb_path:
        state.set_current_emb_path(current_emb_path)

    for key, value in config.items():
        state.set_config(key, value)

    return state
