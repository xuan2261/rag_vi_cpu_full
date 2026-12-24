"""Phase 9 — /ask auto-routing adapter.

Thin bridge between the FastAPI request model and core.kb_resolver. Returns
a structured outcome the endpoint can dispatch on without re-implementing
orchestration. Backward-compat: only triggers when ``req.kb == 'auto'``;
explicit / legacy KB names short-circuit to a no-op passthrough.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class AutoRoutingOutcome:
    """What the endpoint should do next.

    early_response  — a complete dict the endpoint should return immediately
                      (chitchat reply or disambiguation payload).
    resolved_kb     — when set, the endpoint should rewrite ``req.kb`` to
                      this value before retrieval. ``None`` means leave
                      ``req.kb`` untouched (admin/legacy explicit path).
    routing_metadata — fields to attach to the final response under a
                       ``routing_metadata`` key.
    """
    early_response: Optional[Dict[str, Any]] = None
    resolved_kb: Optional[str] = None
    routing_metadata: Dict[str, Any] = field(default_factory=dict)
    query_embedding: Optional[Any] = None


def _candidates_for_payload(candidates) -> list:
    out = []
    for c in candidates or []:
        kb_name = getattr(c, "kb_name", None) or getattr(c, "name", None)
        sim = getattr(c, "similarity", None)
        if kb_name is None:
            continue
        out.append({"kb_name": kb_name, "similarity": float(sim) if sim is not None else 0.0})
    return out


def _build_metadata(decision) -> Dict[str, Any]:
    return {
        "routing_mode": decision.mode,
        "kb_resolved": decision.kb_name,
        "confidence": float(getattr(decision, "confidence", 0.0) or 0.0),
        "margin": float(getattr(decision, "margin", 0.0) or 0.0),
        "from_session_lock": bool(getattr(decision, "from_session_lock", False)),
    }


def _safe_embedding(state):
    try:
        return state.get_emb()
    except Exception:
        return None


def _record_event(decision, query: str, session_id) -> None:
    from core.routing_events import record_routing_decided

    top3 = []
    for cand in (decision.candidates or [])[:3]:
        name = getattr(cand, "kb_name", None) or getattr(cand, "name", None)
        score = getattr(cand, "similarity", None)
        if name is None:
            continue
        top3.append((name, float(score) if score is not None else 0.0))
    try:
        record_routing_decided(
            kb=decision.kb_name or "",
            mode=decision.mode,
            confidence=float(getattr(decision, "confidence", 0.0) or 0.0),
            margin=float(getattr(decision, "margin", 0.0) or 0.0),
            top3=top3,
            session_id=session_id,
            query=query,
            mode_downgrade=bool(getattr(decision, "mode_downgrade", False)),
        )
    except Exception:
        pass


def maybe_resolve_auto_kb(req, state, query_embedding=None) -> AutoRoutingOutcome:
    """Run the resolver if the request opted into auto-routing.

    Returns a no-op outcome when ``req.kb`` is anything other than ``'auto'``
    so the existing pipeline keeps its current behavior for legacy/admin
    callers.
    """
    requested_kb = getattr(req, "kb", "") or ""
    if requested_kb.strip().lower() != "auto":
        return AutoRoutingOutcome()

    from core.kb_resolver import resolve_kb

    kb_router = getattr(state, "kb_router", None)
    query = getattr(req, "question", "") or ""
    session_id = getattr(req, "session_id", None)
    emb_path = str(getattr(req, "emb_model", "") or getattr(state, "current_emb_path", "") or "")
    normalize_fn = getattr(state, "normalize_text", None)

    if query_embedding is None and kb_router is not None and emb_path:
        try:
            from core.cache import get_embedding_cache

            q_norm = normalize_fn(query) if callable(normalize_fn) else query.strip()
            emb_cache = get_embedding_cache()
            if getattr(emb_cache, "supports_model_id", False):
                query_embedding = emb_cache.get(q_norm, model_id=emb_path)
        except Exception:
            pass

    embedding = None if (query_embedding is not None or kb_router is None) else _safe_embedding(state)
    decision = resolve_kb(
        query=query,
        requested_kb=requested_kb,
        session_id=session_id,
        kb_router=kb_router,
        chitchat_gate=getattr(state, "chitchat_gate", None),
        session_kb_store=getattr(state, "session_kb_store", None),
        embedding=embedding,
        query_embedding=query_embedding,
        emb_path=emb_path,
        normalize_fn=normalize_fn,
    )

    if decision.mode == "explicit":
        return AutoRoutingOutcome(
            resolved_kb=decision.kb_name or "default",
            query_embedding=decision.query_embedding,
        )

    if decision.mode == "chitchat":
        from core.output_safety import sanitize_answer
        return AutoRoutingOutcome(
            early_response={
                "answer": sanitize_answer(decision.chitchat_response or ""),
                "citations": [],
                "mode": "chitchat",
                "kb": None,
            },
            query_embedding=decision.query_embedding,
        )

    if decision.mode == "disambiguate":
        _record_event(decision, query, session_id)
        return AutoRoutingOutcome(
            early_response={
                "answer": "",
                "citations": [],
                "mode": "disambiguate",
                "candidates": _candidates_for_payload(decision.candidates),
            },
            query_embedding=decision.query_embedding,
        )

    _record_event(decision, query, session_id)
    return AutoRoutingOutcome(
        resolved_kb=decision.kb_name,
        routing_metadata=_build_metadata(decision),
        query_embedding=decision.query_embedding,
    )


__all__ = ["AutoRoutingOutcome", "maybe_resolve_auto_kb"]
