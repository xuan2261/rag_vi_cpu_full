"""Session + intent endpoints for /ask (Phase 04 split from routes/ask.py).

Moved here so ask.py shrinks below the 250-LOC guard while keeping the
public surface (mounted on the same router instance via include_router-
style include in core/app_factory.py).
"""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth import require_admin
from core.conversation_memory import get_conversation_manager, SESSION_ID_PATTERN
from core.intent_classifier import get_intent_classifier
from core.responses import ErrorCode, error_response
from .state import get_app_state
from pydantic import BaseModel, Field, field_validator


logger = logging.getLogger(__name__)

router = APIRouter(tags=["ask-session"])


def _conversation_manager():
    state_manager = get_app_state().conversation_manager
    return state_manager or get_conversation_manager()


def _require_valid_session_id(session_id: str) -> None:
    from fastapi import HTTPException
    if not isinstance(session_id, str) or not SESSION_ID_PATTERN.match(session_id):
        raise HTTPException(status_code=422, detail="Invalid session_id format")


class ClearHistoryRequest(BaseModel):
    session_id: str = Field(..., description="Session ID to clear history for")

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, v: str) -> str:
        if not isinstance(v, str) or not SESSION_ID_PATTERN.match(v):
            raise ValueError("Invalid session_id format")
        return v


@router.post("/ask/clear-history")
def clear_conversation_history(req: ClearHistoryRequest, _admin=Depends(require_admin)):
    """Clear conversation history for a session."""
    conv_manager = _conversation_manager()
    success = conv_manager.clear_session_history(req.session_id)
    if success:
        return {"success": True, "session_id": req.session_id, "message": "History cleared"}
    return {"success": False, "session_id": req.session_id, "message": "Session not found"}


@router.get("/ask/session/{session_id}")
def get_session_info(session_id: str, _admin=Depends(require_admin)):
    """Get information about a conversation session."""
    _require_valid_session_id(session_id)
    conv_manager = _conversation_manager()
    session = conv_manager.get_session(session_id)
    if not session:
        return error_response(ErrorCode.NOT_FOUND, f"Session '{session_id}' not found", status_code=404)
    return {
        "session_id": session.session_id,
        "created_at": session.created_at,
        "last_active": session.last_active,
        "message_count": len(session.history),
        "history_preview": session.get_context(max_turns=2) if session.history else None,
    }


@router.delete("/ask/session/{session_id}")
def delete_session(session_id: str, _admin=Depends(require_admin)):
    """Delete a conversation session completely."""
    _require_valid_session_id(session_id)
    conv_manager = _conversation_manager()
    success = conv_manager.delete_session(session_id)
    if not success:
        return error_response(ErrorCode.NOT_FOUND, f"Session '{session_id}' not found", status_code=404)
    return {"success": True, "session_id": session_id, "message": "Session deleted"}


@router.get("/ask/sessions/stats")
def get_sessions_stats(_admin=Depends(require_admin)):
    """Get conversation manager statistics."""
    conv_manager = _conversation_manager()
    return conv_manager.get_stats()


class ClassifyRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="Query to classify")


@router.post("/ask/classify")
def classify_intent(req: ClassifyRequest):
    """Classify query intent without executing RAG pipeline."""
    try:
        classifier = get_intent_classifier()
        result = classifier.classify(req.question)
        return {
            "success": True, "question": req.question,
            "classification": {
                "intent": result.intent, "confidence": result.confidence,
                "matched_keywords": result.matched_keywords, "pipeline": result.pipeline,
                "prompt_template": result.prompt_template, "search_config": result.search_config,
            },
        }
    except Exception:
        logger.exception("Classification failed")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.get("/ask/intents")
def list_intents():
    """List all available intents."""
    try:
        classifier = get_intent_classifier()
        return {
            "success": True, "intents": classifier.list_intents(),
            "default_intent": classifier.default_intent,
            "confidence_threshold": classifier.confidence_threshold,
        }
    except Exception:
        logger.exception("Failed to list intents")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


@router.post("/ask/intents/reload", dependencies=[Depends(require_admin)])
def reload_intents():
    """Reload intent configuration from disk."""
    try:
        classifier = get_intent_classifier()
        classifier.reload()
        return {"success": True, "message": "Intents reloaded", "intents": classifier.list_intents()}
    except Exception:
        logger.exception("Failed to reload intents")
        return error_response(ErrorCode.INTERNAL_ERROR, "Internal server error", status_code=500)


__all__ = ["router"]
