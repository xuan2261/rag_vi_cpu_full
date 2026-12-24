"""KB resolver — Phase 9 of kb-auto-routing plan.

Pure orchestration of the chitchat → session-lock → embedding-router →
tiebreak → disambiguate fan-out. Designed to live behind ``/ask`` so the
endpoint stays a thin call into ``resolve_kb``. Side-effects on the session
store happen here (locks/centroid update) only when a route is taken.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import itertools
import threading
from typing import Any, Callable, List, Optional
import weakref

import numpy as np


_AUTO_SENTINEL = "auto"
_MEM_EMB_IDS: weakref.WeakKeyDictionary[Any, int] = weakref.WeakKeyDictionary()
_MEM_EMB_LOCK = threading.Lock()
_MEM_EMB_SEQ = itertools.count(1)


@dataclass
class ResolverDecision:
    """Outcome the endpoint can dispatch on."""
    mode: str
    kb_name: Optional[str]
    candidates: List[Any] = field(default_factory=list)
    chitchat_response: Optional[str] = None
    confidence: float = 0.0
    margin: float = 0.0
    from_session_lock: bool = False
    routing_decision: Optional[Any] = None
    query_embedding: Optional[np.ndarray] = None
    mode_downgrade: bool = False


def _embedding_model_id(embedding: Any, emb_path: str = "") -> str:
    if (path := (emb_path or str(getattr(embedding, "model_path", "") or "")).strip()):
        return path
    try:
        with _MEM_EMB_LOCK:
            if (tok := _MEM_EMB_IDS.get(embedding)) is None:
                tok = next(_MEM_EMB_SEQ)
                _MEM_EMB_IDS[embedding] = tok
        return f"mem:{tok}"
    except TypeError:
        return f"mem:{id(embedding)}"


def _normalize_query(query: str, normalize_fn: Optional[Callable[[str], str]] = None) -> str:
    if callable(normalize_fn):
        try:
            return normalize_fn(query)
        except Exception:
            pass
    try:
        from core.text_processing import normalize_text
        return normalize_text(query)
    except Exception:
        return query.strip()


def _encode_query(
    embedding, query: str, *, emb_path: str = "", normalize_fn: Optional[Callable[[str], str]] = None,
) -> Optional[np.ndarray]:
    if embedding is None:
        return None
    q_norm = _normalize_query(query, normalize_fn)
    model_id = _embedding_model_id(embedding, emb_path)
    emb_cache, use_mid = None, False
    try:
        from core.cache import get_embedding_cache

        emb_cache = get_embedding_cache()
        use_mid = bool(getattr(emb_cache, "supports_model_id", False))
        cached = emb_cache.get(q_norm, model_id=model_id) if use_mid else emb_cache.get(q_norm)
        if cached is not None:
            return np.asarray(cached, dtype=np.float32).reshape(-1)
    except Exception:
        emb_cache = None
    try:
        try:
            vec = embedding.encode(query, normalize_embeddings=True)
        except TypeError:
            vec = embedding.encode(query)
        arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    except Exception:
        return None
    if emb_cache is not None:
        try:
            emb_cache.put(q_norm, arr, model_id=model_id) if use_mid else emb_cache.put(q_norm, arr)
        except Exception:
            pass
    return arr


def _is_auto_request(requested_kb: Optional[str]) -> bool:
    return (requested_kb or "").strip().lower() == _AUTO_SENTINEL


def _try_chitchat(
    chitchat_gate, query: str, query_emb: Optional[np.ndarray]
) -> Optional[ResolverDecision]:
    if chitchat_gate is None:
        return None
    try:
        if not chitchat_gate.is_chitchat(query, query_embedding=query_emb):
            return None
    except Exception:
        return None
    response = ""
    try:
        response = chitchat_gate.get_response(query) or ""
    except Exception:
        response = ""
    return ResolverDecision(
        mode="chitchat",
        kb_name=None,
        chitchat_response=response,
        query_embedding=query_emb,
    )


def _try_session_lock(
    session_kb_store, session_id: Optional[str], query: str,
    query_emb: Optional[np.ndarray],
) -> Optional[ResolverDecision]:
    if session_kb_store is None or session_id is None or query_emb is None:
        return None
    try:
        inherited = session_kb_store.should_inherit(session_id, query, query_emb)
    except Exception:
        inherited = None
    if not inherited:
        return None
    return ResolverDecision(
        mode="session_lock",
        kb_name=inherited,
        from_session_lock=True,
        query_embedding=query_emb,
    )


def _route_via_kb_router(
    kb_router, query: str, query_emb: Optional[np.ndarray]
) -> Optional[Any]:
    if kb_router is None:
        return None
    from core.kb_router import NoLiveKBCandidates

    try:
        return kb_router.route(query, query_embedding=query_emb)
    except NoLiveKBCandidates:
        return "no_live"
    except Exception:
        return None


_DOWNGRADE_TO_DISAMBIGUATE = object()


def _maybe_tiebreak(
    kb_router, query: str, decision, search_fn, rerank_fn, top_k: int
) -> Optional[Any]:
    candidates = decision.top3_candidates[:2] if decision.top3_candidates else []
    if not candidates or search_fn is None or kb_router is None:
        return None
    try:
        winner = kb_router.resolve_tiebreak(
            query, candidates, search_fn, rerank_fn, top_k=top_k
        )
        if winner is None:
            return _DOWNGRADE_TO_DISAMBIGUATE
        return winner
    except Exception:
        return _DOWNGRADE_TO_DISAMBIGUATE


def _update_session(
    session_kb_store, session_id: Optional[str], kb_name: str,
    routing_decision, query_emb: Optional[np.ndarray],
) -> None:
    if session_kb_store is None or session_id is None or query_emb is None:
        return
    if routing_decision is None or routing_decision.mode is None:
        return
    try:
        session_kb_store.update(session_id, kb_name, routing_decision.mode, query_emb)
    except Exception:
        pass


def resolve_kb(
    query: str,
    requested_kb: str,
    session_id: Optional[str],
    kb_router,
    chitchat_gate,
    session_kb_store,
    embedding,
    *,
    search_fn: Optional[Callable] = None,
    rerank_fn: Optional[Callable] = None,
    top_k: int = 5,
    query_embedding: Optional[np.ndarray] = None,
    emb_path: str = "",
    normalize_fn: Optional[Callable[[str], str]] = None,
) -> ResolverDecision:
    """Drive the auto-routing fan-out and return what ``/ask`` should do next."""
    if not _is_auto_request(requested_kb):
        return ResolverDecision(mode="explicit", kb_name=(requested_kb or "default"))
    if kb_router is None:
        return ResolverDecision(mode="explicit", kb_name="default")

    if query_embedding is not None:
        query_emb = np.asarray(query_embedding, dtype=np.float32).reshape(-1)
    else:
        query_emb = _encode_query(
            embedding, query, emb_path=emb_path, normalize_fn=normalize_fn
        )

    chitchat_decision = _try_chitchat(chitchat_gate, query, query_emb)
    if chitchat_decision is not None:
        return chitchat_decision

    locked_decision = _try_session_lock(
        session_kb_store, session_id, query, query_emb
    )
    if locked_decision is not None:
        return locked_decision

    routed = _route_via_kb_router(kb_router, query, query_emb)
    if routed is None or routed == "no_live":
        return ResolverDecision(
            mode="disambiguate", kb_name=None,
            candidates=[], query_embedding=query_emb,
        )

    mode = getattr(routed.mode, "value", routed.mode)
    kb_name = routed.kb_name

    mode_downgrade = False
    if mode == "rerank_tiebreak":
        winner = _maybe_tiebreak(
            kb_router, query, routed, search_fn, rerank_fn, top_k
        )
        if winner is _DOWNGRADE_TO_DISAMBIGUATE:
            mode = "disambiguate"
            kb_name = None
            mode_downgrade = True
            routed.mode = "disambiguate"
            routed.kb_name = None
            routed.mode_downgrade = True
        else:
            kb_name = winner or kb_name

    if mode == "disambiguate":
        return ResolverDecision(
            mode="disambiguate",
            kb_name=None,
            candidates=list(routed.top3_candidates or []),
            confidence=routed.confidence,
            margin=routed.margin,
            routing_decision=routed,
            query_embedding=query_emb,
            mode_downgrade=mode_downgrade,
        )

    _update_session(session_kb_store, session_id, kb_name, routed, query_emb)

    return ResolverDecision(
        mode=mode,
        kb_name=kb_name,
        candidates=list(routed.top3_candidates or []),
        confidence=routed.confidence,
        margin=routed.margin,
        routing_decision=routed,
        query_embedding=query_emb,
        mode_downgrade=mode_downgrade,
    )


__all__ = ["ResolverDecision", "resolve_kb"]
