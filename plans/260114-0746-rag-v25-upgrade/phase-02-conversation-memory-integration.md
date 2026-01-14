# Phase 2: Conversation Memory Integration

## Context Links
- [Brainstorm Report](../reports/brainstorm-260114-0654-rag-upgrade-implementation-plan.md)
- [Phase 1: Prompt Templates](./phase-01-prompt-templates.md) - Prerequisite
- [routes/ask.py](../../routes/ask.py) - Lines 24-50 (AskReq model), 584-1019 (api_ask)
- [routes/state.py](../../routes/state.py) - AppState singleton

## Overview

| Field | Value |
|-------|-------|
| Priority | P1 |
| Status | completed |
| Effort | 2 days |
| Description | Integrate conversation memory for multi-turn chat support |

## Key Insights

1. **Conversation Memory NOT in codebase:** File `core/conversation_memory.py` does NOT exist
   - Need to create full implementation based on brainstorm design

2. **AskReq model (ask.py:24-50):** Currently has no `session_id` field
   - Need to add optional `session_id: Optional[str] = None`

3. **No history handling in ask.py:**
   - Lines 815-826: User prompt has no history section
   - Need to conditionally include history when session exists

4. **AppState pattern (state.py):** Follow singleton pattern for ConversationManager

## Requirements

### Functional
- FR-1: Create/get conversation sessions by session_id
- FR-2: Store conversation turns (user/assistant messages)
- FR-3: Sliding window to limit context size (default 10 turns)
- FR-4: Session timeout with automatic cleanup (default 30 min)
- FR-5: Clear history endpoint for session
- FR-6: Return session_id in response for frontend tracking

### Non-Functional
- NFR-1: Thread-safe session management
- NFR-2: Memory efficient (max 1000 sessions)
- NFR-3: Backward compatible (session_id optional)

## Architecture

```
core/
└── conversation_memory.py    # Full implementation

classes:
  Message(dataclass)          # Single message
  ConversationSession         # Session with history
  ConversationMemory          # Sliding window memory
  ConversationManager         # Session manager with cleanup
```

```
ConversationManager (Singleton)
├── get_or_create_session(session_id) -> ConversationSession
├── get_session(session_id) -> Optional[ConversationSession]
├── delete_session(session_id) -> bool
├── clear_session_history(session_id) -> bool
├── get_stats() -> Dict
└── _cleanup_expired() [background thread]

ConversationSession
├── session_id: str
├── history: Deque[Message]
├── created_at, last_active: float
├── add_exchange(user_msg, assistant_msg)
├── get_context(max_turns) -> str
└── is_expired(timeout) -> bool
```

## Related Code Files

### Files to Create
| File | LOC | Purpose |
|------|-----|---------|
| `core/conversation_memory.py` | 180 | Full conversation memory implementation |

### Files to Modify
| File | Changes |
|------|---------|
| `routes/ask.py` | Add session_id to AskReq, integrate memory, use qa_with_history template |
| `routes/state.py` | Add conversation_manager getter/setter |
| `index_and_run.py` | Initialize ConversationManager on startup |
| `static/index.html` | Add session management (optional) |

## Implementation Steps

### Step 1: Create conversation_memory.py (90 min)

```python
# core/conversation_memory.py
"""
Conversation Memory Manager for multi-turn chat support.
Implements sliding window memory with automatic session cleanup.
"""

import time
import threading
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Deque
import logging

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Single message in conversation."""
    role: str  # "user" or "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class ConversationSession:
    """A conversation session with history."""
    session_id: str
    history: Deque[Message] = field(default_factory=lambda: deque(maxlen=20))
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    metadata: Dict = field(default_factory=dict)

    def add_exchange(self, user_msg: str, assistant_msg: str) -> None:
        """Add user question and assistant answer."""
        self.history.append(Message(role="user", content=user_msg))
        self.history.append(Message(role="assistant", content=assistant_msg))
        self.last_active = time.time()

    def get_context(self, max_turns: int = 5) -> str:
        """Get formatted history for prompt injection."""
        # Get last N exchanges (each exchange = 2 messages)
        messages = list(self.history)[-(max_turns * 2):]
        lines = []
        for msg in messages:
            prefix = "User" if msg.role == "user" else "Assistant"
            lines.append(f"{prefix}: {msg.content}")
        return "\n".join(lines)

    def is_expired(self, timeout_seconds: int = 1800) -> bool:
        """Check if session expired (default 30 min)."""
        return (time.time() - self.last_active) > timeout_seconds

    def clear(self) -> None:
        """Clear history but keep session."""
        self.history.clear()


class ConversationManager:
    """
    Manages conversation sessions with automatic cleanup.
    Thread-safe singleton implementation.
    """

    def __init__(
        self,
        max_sessions: int = 1000,
        session_timeout: int = 1800,  # 30 minutes
        cleanup_interval: int = 300,  # 5 minutes
        window_size: int = 10  # Max exchanges per session
    ):
        self.sessions: Dict[str, ConversationSession] = {}
        self.max_sessions = max_sessions
        self.session_timeout = session_timeout
        self.window_size = window_size
        self._lock = threading.RLock()
        self._running = True

        # Start cleanup thread
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            args=(cleanup_interval,),
            daemon=True
        )
        self._cleanup_thread.start()
        logger.info(f"ConversationManager initialized (max={max_sessions}, timeout={session_timeout}s)")

    def get_or_create_session(self, session_id: Optional[str] = None) -> ConversationSession:
        """Get existing session or create new one."""
        with self._lock:
            # Generate new ID if not provided
            if not session_id:
                session_id = self._generate_session_id()

            if session_id not in self.sessions:
                # Evict oldest if at capacity
                if len(self.sessions) >= self.max_sessions:
                    self._evict_oldest()

                self.sessions[session_id] = ConversationSession(
                    session_id=session_id,
                    history=deque(maxlen=self.window_size * 2)  # *2 for user+assistant
                )
                logger.debug(f"Created session: {session_id}")
            else:
                # Update last_active for existing session
                self.sessions[session_id].last_active = time.time()

            return self.sessions[session_id]

    def get_session(self, session_id: str) -> Optional[ConversationSession]:
        """Get session if exists."""
        return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        with self._lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
                logger.debug(f"Deleted session: {session_id}")
                return True
            return False

    def clear_session_history(self, session_id: str) -> bool:
        """Clear history but keep session."""
        session = self.sessions.get(session_id)
        if session:
            session.clear()
            logger.debug(f"Cleared history: {session_id}")
            return True
        return False

    def _generate_session_id(self) -> str:
        """Generate unique session ID."""
        return f"sess-{int(time.time())}-{uuid.uuid4().hex[:8]}"

    def _evict_oldest(self) -> None:
        """Evict oldest session when at capacity."""
        if not self.sessions:
            return
        oldest_id = min(
            self.sessions.keys(),
            key=lambda k: self.sessions[k].last_active
        )
        del self.sessions[oldest_id]
        logger.debug(f"Evicted oldest: {oldest_id}")

    def _cleanup_loop(self, interval: int) -> None:
        """Background cleanup of expired sessions."""
        while self._running:
            time.sleep(interval)
            self._cleanup_expired()

    def _cleanup_expired(self) -> None:
        """Remove expired sessions."""
        with self._lock:
            expired = [
                sid for sid, session in self.sessions.items()
                if session.is_expired(self.session_timeout)
            ]
            for sid in expired:
                del self.sessions[sid]
            if expired:
                logger.info(f"Cleaned {len(expired)} expired sessions")

    def get_stats(self) -> Dict:
        """Get manager statistics."""
        return {
            "active_sessions": len(self.sessions),
            "max_sessions": self.max_sessions,
            "session_timeout": self.session_timeout,
            "window_size": self.window_size
        }

    def shutdown(self) -> None:
        """Stop cleanup thread."""
        self._running = False


# Singleton instance
_conversation_manager: Optional[ConversationManager] = None


def get_conversation_manager() -> ConversationManager:
    """Get or create singleton ConversationManager."""
    global _conversation_manager
    if _conversation_manager is None:
        _conversation_manager = ConversationManager()
    return _conversation_manager
```

### Step 2: Update AskReq model in ask.py (15 min)

```python
# routes/ask.py - Add session_id to AskReq (around line 27)

class AskReq(BaseModel):
    """Request model for RAG query with input validation"""

    question: str = Field(...)
    kb: str = Field(default="default")
    top_k: int = Field(default=5, ge=1, le=50)
    use_hybrid: bool = True
    use_reranker: bool = True
    multi_hop: bool = False
    llm_model: Optional[str] = None
    emb_model: Optional[str] = None
    force_vietnamese: bool = False
    include_debug: bool = False

    # NEW: Session ID for conversation memory
    session_id: Optional[str] = Field(
        default=None,
        description="Session ID for multi-turn conversation"
    )
```

### Step 3: Integrate memory in api_ask (45 min)

```python
# routes/ask.py - In api_ask function (around line 585)

from core.conversation_memory import get_conversation_manager
from core.prompt_manager import get_prompt_manager

@router.post("/ask")
def api_ask(req: AskReq):
    # ... existing code ...

    # Get conversation memory
    conv_manager = get_conversation_manager()
    session = conv_manager.get_or_create_session(req.session_id)
    history = session.get_context(max_turns=5)

    # Choose template based on history
    prompt_manager = get_prompt_manager()
    template_name = "qa_with_history" if history else "qa_default"
    template = prompt_manager.get_template(template_name)

    # Render prompt
    rendered = template.render(
        context=context,
        question=q,
        history=history
    )

    # Use rendered prompts for LLM
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": rendered["system"]},
            {"role": "user", "content": rendered["user"]},
        ],
        ...
    )

    # ... generate answer ...

    # Save to conversation memory
    session.add_exchange(req.question, ans)

    # Return with session_id
    response = {
        "answer": ans,
        "citations": cites,
        "mode": "rag",
        "kb": req.kb,
        "session_id": session.session_id  # NEW
    }
    return response
```

### Step 4: Add clear history endpoint (15 min)

```python
# routes/ask.py - Add new endpoint

from pydantic import BaseModel

class ClearHistoryRequest(BaseModel):
    session_id: str

@router.post("/ask/clear-history")
def clear_history(req: ClearHistoryRequest):
    """Clear conversation history for a session."""
    conv_manager = get_conversation_manager()
    success = conv_manager.clear_session_history(req.session_id)
    return {"success": success, "session_id": req.session_id}

@router.get("/ask/session/{session_id}")
def get_session_info(session_id: str):
    """Get session information."""
    conv_manager = get_conversation_manager()
    session = conv_manager.get_session(session_id)
    if not session:
        return {"error": "Session not found"}
    return {
        "session_id": session.session_id,
        "created_at": session.created_at,
        "last_active": session.last_active,
        "message_count": len(session.history)
    }
```

### Step 5: Update state.py (15 min)

```python
# routes/state.py - Add conversation manager

class AppState:
    def __init__(self):
        # ... existing code ...
        self._conversation_manager: Any = None

    def set_conversation_manager(self, manager):
        self._conversation_manager = manager

    @property
    def conversation_manager(self):
        return self._conversation_manager
```

### Step 6: Initialize in index_and_run.py (10 min)

```python
# index_and_run.py - Add initialization

from core.conversation_memory import get_conversation_manager

# After other initializations
conv_manager = get_conversation_manager()
rag_logger.info("INIT", "Conversation Manager initialized")

# In init_app_state call
init_app_state(
    # ... existing params ...
    conversation_manager=conv_manager,
)
```

### Step 7: Update streaming endpoint (30 min)

Apply same changes to `/ask/stream` endpoint (lines 332-581 in ask.py).

### Step 8: Frontend integration (optional, 45 min)

```javascript
// static/index.html - Add session management

class ChatSession {
    constructor() {
        this.sessionId = localStorage.getItem('sessionId') || null;
    }

    async ask(question, options = {}) {
        const response = await fetch('/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                question: question,
                session_id: this.sessionId,
                ...options
            })
        });
        const data = await response.json();

        // Save session_id from response
        if (data.session_id) {
            this.sessionId = data.session_id;
            localStorage.setItem('sessionId', this.sessionId);
        }
        return data;
    }

    async clearHistory() {
        if (!this.sessionId) return;
        await fetch('/ask/clear-history', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: this.sessionId })
        });
    }

    newSession() {
        this.sessionId = null;
        localStorage.removeItem('sessionId');
    }
}

const chatSession = new ChatSession();
```

### Step 9: Write tests (45 min)

```python
# tests/test_conversation_memory.py

import pytest
import time
from core.conversation_memory import (
    ConversationManager,
    ConversationSession,
    Message
)

def test_create_session():
    manager = ConversationManager(max_sessions=10)
    session = manager.get_or_create_session("test-1")
    assert session.session_id == "test-1"
    assert len(session.history) == 0

def test_add_exchange():
    manager = ConversationManager()
    session = manager.get_or_create_session("test-2")
    session.add_exchange("Hello", "Hi there!")
    assert len(session.history) == 2
    context = session.get_context()
    assert "User: Hello" in context
    assert "Assistant: Hi there!" in context

def test_session_expiry():
    manager = ConversationManager(session_timeout=1)
    session = manager.get_or_create_session("test-3")
    time.sleep(1.1)
    assert session.is_expired(timeout_seconds=1)

def test_evict_oldest():
    manager = ConversationManager(max_sessions=2)
    manager.get_or_create_session("first")
    time.sleep(0.1)
    manager.get_or_create_session("second")
    time.sleep(0.1)
    manager.get_or_create_session("third")  # Should evict "first"
    assert "first" not in manager.sessions
    assert "second" in manager.sessions
    assert "third" in manager.sessions

def test_clear_history():
    manager = ConversationManager()
    session = manager.get_or_create_session("test-4")
    session.add_exchange("Q1", "A1")
    manager.clear_session_history("test-4")
    assert len(session.history) == 0
```

## Todo List

- [x] Create `core/conversation_memory.py`
- [x] Add `session_id` field to AskReq model
- [x] Integrate ConversationManager in api_ask
- [x] Add `/ask/clear-history` endpoint
- [x] Add `/ask/session/{id}` info endpoint
- [x] Update state.py with conversation_manager
- [x] Initialize ConversationManager in index_and_run.py
- [x] Apply same changes to `/ask/stream` endpoint
- [x] Update frontend with session management (optional)
- [x] Write unit tests for conversation memory
- [x] Integration test: multi-turn conversation
- [x] Verify backward compatibility (no session_id = works)

## Success Criteria

1. **Sessions created:** POST /ask with session_id creates session
2. **History works:** Follow-up questions use context from history
3. **Clear works:** POST /ask/clear-history clears session history
4. **Backward compatible:** POST /ask without session_id works as before
5. **Auto-cleanup:** Expired sessions removed after timeout
6. **Tests pass:** All new and existing tests pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Memory leak from sessions | Medium | High | Automatic cleanup, max_sessions limit |
| Thread safety issues | Low | High | Use RLock, thorough testing |
| Breaking existing API | Low | High | session_id is optional |

## Security Considerations

- Session IDs are server-generated, not predictable
- No sensitive data stored in sessions (only Q&A text)
- Sessions auto-expire after timeout
- Max sessions limit prevents DoS

## Next Steps

After completing Phase 2:
1. Proceed to Phase 3: LangChain Adapter (independent)
2. Or Phase 4: Semantic Router (depends on Phase 1 & 2)
