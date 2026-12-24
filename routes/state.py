"""
Application State Management cho FastAPI Dependency Injection

Module này cung cấp một cách để truy cập global state từ các routers
mà không cần circular imports.
"""

import threading
from typing import Any, Callable, Optional


class AppState:
    """
    Singleton class để quản lý application state.
    Được sử dụng để chia sẻ state giữa main app và các routers.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # Double-check locking
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    @classmethod
    def reset(cls):
        """Reset singleton for testing"""
        with cls._lock:
            cls._instance = None
            global _app_state
            _app_state = None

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
        self._current_reranker_path: str = ""

        # Search functions
        self._hybrid_search: Optional[Callable] = None
        self._rerank_passages: Optional[Callable] = None
        self._multi_hop_context: Optional[Callable] = None
        self._try_canonical_answer: Optional[Callable] = None
        self._format_context: Optional[Callable] = None
        self._reorder_context: Optional[Callable] = None
        self._system_prompt: str = ""
        self._filter_context_by_query_intent: Optional[Callable] = None
        self._normalize_text: Optional[Callable] = None
        self._clean_response_text: Optional[Callable] = None
        self._nice_title: Optional[Callable] = None

        # Config flags
        self._strict_mode: bool = True
        self._hybrid_pool: int = 100

        # Conversation memory manager
        self._conversation_manager: Any = None

        self._intent_classifier: Any = None

        # KB auto-routing router (Phase 4 of kb-auto-routing plan)
        self._kb_router: Any = None

        # KB auto-routing companion singletons (Phase 5/6/9)
        self._chitchat_gate: Any = None
        self._session_kb_store: Any = None

        # ThreadPoolExecutor for descriptor pre-compute and re-compute (max_workers=2)
        from concurrent.futures import ThreadPoolExecutor
        self.kb_descriptor_executor = ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="descriptor-recompute",
        )
        self.kb_precompute_status: dict[str, tuple[Any, float]] = {}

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

    def set_current_reranker_path(self, path: str):
        self._current_reranker_path = path

    def set_hybrid_search(self, fn: Callable):
        self._hybrid_search = fn

    def set_rerank_passages(self, fn: Callable):
        self._rerank_passages = fn

    def set_multi_hop_context(self, fn: Callable):
        self._multi_hop_context = fn

    def set_try_canonical_answer(self, fn: Callable):
        self._try_canonical_answer = fn

    def set_format_context(self, fn: Callable):
        self._format_context = fn

    def set_reorder_context(self, fn: Callable):
        self._reorder_context = fn

    def set_system_prompt(self, prompt: str):
        self._system_prompt = prompt

    def set_filter_context_by_query_intent(self, fn: Callable):
        self._filter_context_by_query_intent = fn

    def set_normalize_text(self, fn: Callable):
        self._normalize_text = fn

    def set_clean_response_text(self, fn: Callable):
        self._clean_response_text = fn

    def set_nice_title(self, fn: Callable):
        self._nice_title = fn

    def set_strict_mode(self, value: bool):
        self._strict_mode = value

    def set_hybrid_pool(self, value: int):
        self._hybrid_pool = value

    def set_conversation_manager(self, manager):
        self._conversation_manager = manager

    def set_intent_classifier(self, classifier):
        self._intent_classifier = classifier

    def set_kb_router(self, router):
        self._kb_router = router

    def set_chitchat_gate(self, gate):
        self._chitchat_gate = gate

    def set_session_kb_store(self, store):
        self._session_kb_store = store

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
    def current_reranker_path(self):
        return self._current_reranker_path

    @property
    def llm_loader(self):
        return self._llm_loader

    @property
    def emb_loader(self):
        return self._emb_loader

    def get_config(self, key: str, default=None):
        return self._config.get(key, default)

    @property
    def hybrid_search(self):
        return self._hybrid_search

    @property
    def rerank_passages(self):
        return self._rerank_passages

    @property
    def multi_hop_context(self):
        return self._multi_hop_context

    @property
    def try_canonical_answer(self):
        return self._try_canonical_answer

    @property
    def format_context(self):
        return self._format_context

    @property
    def reorder_context(self):
        return self._reorder_context

    @property
    def system_prompt(self):
        return self._system_prompt

    @property
    def filter_context_by_query_intent(self):
        return self._filter_context_by_query_intent

    @property
    def normalize_text(self):
        return self._normalize_text

    @property
    def clean_response_text(self):
        return self._clean_response_text

    @property
    def nice_title(self):
        return self._nice_title

    @property
    def strict_mode(self):
        return self._strict_mode

    @property
    def hybrid_pool(self):
        return self._hybrid_pool

    @property
    def conversation_manager(self):
        return self._conversation_manager

    @property
    def intent_classifier(self):
        return self._intent_classifier

    @property
    def kb_router(self):
        return self._kb_router

    @property
    def chitchat_gate(self):
        return self._chitchat_gate

    @property
    def session_kb_store(self):
        return self._session_kb_store

    def get_kb_version(self, kb: str) -> str:
        """Get version hash for KB (based on index modification time)."""
        import hashlib
        from pathlib import Path

        # Use INDEX_DIR from config if available
        index_dir = self.get_config("INDEX_DIR", Path("index"))
        if isinstance(index_dir, str):
            index_dir = Path(index_dir)

        mtimes = []
        index_path = index_dir / kb
        if index_path.exists():
            # Scan recursively so nested .bm25s/* index files invalidate cache
            for f in index_path.rglob("*"):
                if f.is_file():
                    mtimes.append(str(f.stat().st_mtime_ns))
        else:
            # Fall back to legacy flat layout under INDEX_DIR
            for name in (
                f"regulations_{kb}.faiss",
                f"meta_{kb}.json",
                f"bm25_{kb}.pkl",
            ):
                candidate = index_dir / name
                if candidate.is_file():
                    mtimes.append(str(candidate.stat().st_mtime_ns))
            bm25s_dir = index_dir / f"bm25_{kb}.bm25s"
            if bm25s_dir.exists():
                for f in bm25s_dir.rglob("*"):
                    if f.is_file():
                        mtimes.append(str(f.stat().st_mtime_ns))

        if not mtimes:
            return "unknown"

        version_str = ":".join(sorted(mtimes))
        return hashlib.sha256(version_str.encode()).hexdigest()[:8]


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
    hybrid_search=None,
    rerank_passages=None,
    multi_hop_context=None,
    try_canonical_answer=None,
    format_context=None,
    reorder_context=None,
    system_prompt=None,
    filter_context_by_query_intent=None,
    normalize_text=None,
    clean_response_text=None,
    nice_title=None,
    strict_mode=None,
    hybrid_pool=None,
    conversation_manager=None,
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
    if hybrid_search:
        state.set_hybrid_search(hybrid_search)
    if rerank_passages:
        state.set_rerank_passages(rerank_passages)
    if multi_hop_context:
        state.set_multi_hop_context(multi_hop_context)
    if try_canonical_answer:
        state.set_try_canonical_answer(try_canonical_answer)
    if format_context:
        state.set_format_context(format_context)
    if reorder_context:
        state.set_reorder_context(reorder_context)
    if system_prompt:
        state.set_system_prompt(system_prompt)
    if filter_context_by_query_intent:
        state.set_filter_context_by_query_intent(filter_context_by_query_intent)
    if normalize_text:
        state.set_normalize_text(normalize_text)
    if clean_response_text:
        state.set_clean_response_text(clean_response_text)
    if nice_title:
        state.set_nice_title(nice_title)
    if strict_mode is not None:
        state.set_strict_mode(strict_mode)
    if hybrid_pool is not None:
        state.set_hybrid_pool(hybrid_pool)
    if conversation_manager:
        state.set_conversation_manager(conversation_manager)

    # Auto-build KB router (Phase 4 of kb-auto-routing) when both
    # an embedding loader and a KB manager are wired in this call.
    if emb_loader and kb_manager and state.kb_router is None:
        try:
            from core.kb_router import KBRouter, set_kb_router
            from core.kb_descriptor import DescriptorBuilder
            from core.chitchat_gate import ChitchatGate, set_chitchat_gate
            from core.session_kb_state import get_session_kb_store

            emb_path = state.current_emb_path
            emb_hash = DescriptorBuilder.compute_embedding_model_hash(emb_path)
            emb_model = emb_loader(None)
            state.set_session_kb_store(get_session_kb_store())
            if state.chitchat_gate is None:
                gate = ChitchatGate(
                    {
                        "keywords": [],
                        "samples": [],
                        "canned_responses": {"default": ""},
                    },
                    emb_model,
                )
                state.set_chitchat_gate(gate)
                set_chitchat_gate(gate)
            built = KBRouter(
                emb_model,
                kb_manager,
                current_embedding_model_hash=emb_hash,
            )
            state.set_kb_router(built)
            set_kb_router(built)
        except Exception as e:
            from core.rag_logger import rag_logger
            rag_logger.error("STATE", f"KBRouter build failed: {e}", exc_info=True)

    for key, value in config.items():
        state.set_config(key, value)

    return state


def rebuild_kb_routing_components(state: AppState, new_emb_path: str) -> None:
    """Idempotent rebuild after embedding-model swap. Lives next to set_kb_router.
    
    Recomputes hash, fetches the active embedding model, builds a new KBRouter,
    mutates state atomically, and triggers ChitChatGate centroid rebuild.
    """
    from core.kb_descriptor import DescriptorBuilder
    from core.kb_router import KBRouter, set_kb_router
    from core.rag_logger import rag_logger

    try:
        new_hash = DescriptorBuilder.compute_embedding_model_hash(new_emb_path)
        new_emb = state.get_emb()  # already swapped
        new_router = KBRouter(
            new_emb,
            state.kb_manager,
            current_embedding_model_hash=new_hash,
        )
        state.set_kb_router(new_router)
        set_kb_router(new_router)
        if state.chitchat_gate is not None:
            state.chitchat_gate.rebuild_centroid(new_emb)
        
        # Sprint 4 Phase 02: Stale recompute trigger
        if state.kb_manager is not None:
            state.kb_descriptor_executor.submit(
                state.kb_manager.recompute_stale_descriptors, new_hash
            )
            
        rag_logger.info("STATE", f"Successfully rebuilt KB routing components with new hash: {new_hash}")
    except Exception as e:
        rag_logger.error("STATE", f"Failed to rebuild KB routing components after model swap: {e}", exc_info=True)
