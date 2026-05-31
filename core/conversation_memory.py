"""
Conversation Memory Manager for multi-turn chat support.

Implements sliding window memory with automatic session cleanup.
Thread-safe singleton implementation with disk persistence.
"""

import json
import logging
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

logger = logging.getLogger(__name__)

# Session ID validation pattern: alphanumeric, dash, underscore only
SESSION_ID_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{1,64}$')


@dataclass
class Message:
    """Single message in conversation."""

    role: str  # "user" or "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)
    id: Optional[int] = None  # set when sourced from SQLite (Phase 03)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {"role": self.role, "content": self.content, "timestamp": self.timestamp}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        """Create from dictionary."""
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=data.get("timestamp", time.time()),
        )


@dataclass
class ConversationSession:
    """A conversation session with history."""

    session_id: str
    history: Deque[Message] = field(default_factory=lambda: deque(maxlen=20))
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    metadata: Dict = field(default_factory=dict)

    def add_exchange(self, user_msg: str, assistant_msg: str) -> None:
        """Add user question and assistant answer.

        In SQLite mode (``self._db_path`` set), the messages are persisted to
        ``conversation_messages`` and NOT cached in ``self.history`` — this
        keeps the manager pure-SQLite (H6-conc) so cross-worker writes are
        visible without a stale in-memory cache.
        """
        db_path = getattr(self, "_db_path", None)
        if db_path:
            from core.shared_store import open_durable_immediate
            import sqlite3
            from core.rag_logger import rag_logger

            now = time.time()
            try:
                with open_durable_immediate(db_path) as conn:
                    cur = conn.execute(
                        "SELECT coalesce(max(seq), -1) FROM conversation_messages WHERE session_id = ?",
                        (self.session_id,)
                    )
                    base = cur.fetchone()[0] + 1
                    
                    conn.executemany(
                        "INSERT INTO conversation_messages "
                        "(session_id, role, content, timestamp, seq) VALUES (?, ?, ?, ?, ?)",
                        [
                            (self.session_id, "user", user_msg, now, base),
                            (self.session_id, "assistant", assistant_msg, now, base + 1),
                        ]
                    )
                    conn.execute(
                        "UPDATE conversation_sessions SET last_active=? WHERE session_id=?",
                        (now, self.session_id),
                    )
            except sqlite3.IntegrityError as e:
                rag_logger.error("CONV_MEMORY", f"seq collision for session {self.session_id}: {e}")
                raise
            self.last_active = now
            return

        self.history.append(Message(role="user", content=user_msg))
        self.history.append(Message(role="assistant", content=assistant_msg))
        self.last_active = time.time()

    def get_context(self, max_turns: int = 5) -> str:
        """Get formatted history for prompt injection."""
        db_path = getattr(self, "_db_path", None)
        if db_path:
            from core.shared_store import open_durable_connection

            conn = open_durable_connection(db_path)
            try:
                rows = conn.execute(
                    "SELECT role, content FROM conversation_messages "
                    "WHERE session_id=? ORDER BY seq ASC, id ASC",
                    (self.session_id,),
                ).fetchall()
            finally:
                conn.close()
            recent = rows[-(max_turns * 2):]
            if not recent:
                return ""
            lines = []
            for role, content in recent:
                prefix = "User" if role == "user" else "Assistant"
                lines.append(f"{prefix}: {content}")
            return "\n".join(lines)

        # Get last N exchanges (each exchange = 2 messages)
        messages = list(self.history)[-(max_turns * 2) :]
        if not messages:
            return ""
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

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "session_id": self.session_id,
            "history": [msg.to_dict() for msg in self.history],
            "created_at": self.created_at,
            "last_active": self.last_active,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], maxlen: int = 20) -> "ConversationSession":
        """Create from dictionary."""
        session = cls(
            session_id=data["session_id"],
            history=deque(maxlen=maxlen),
            created_at=data.get("created_at", time.time()),
            last_active=data.get("last_active", time.time()),
            metadata=data.get("metadata", {}),
        )
        for msg_data in data.get("history", []):
            session.history.append(Message.from_dict(msg_data))
        return session


class ConversationManager:
    """
    Manages conversation sessions with automatic cleanup.
    Thread-safe implementation with optional disk persistence.
    """

    def __init__(
        self,
        max_sessions: int = 1000,
        session_timeout: int = 1800,  # 30 minutes
        cleanup_interval: int = 300,  # 5 minutes
        window_size: int = 10,  # Max exchanges per session
        storage_dir: Optional[str] = None,
        auto_save: bool = True,
        db_path: Optional[str] = None,
    ):
        self.sessions: Dict[str, ConversationSession] = {}
        self.max_sessions = max_sessions
        self.session_timeout = session_timeout
        self.window_size = window_size
        self.storage_dir = Path(storage_dir) if storage_dir else None
        self.auto_save = auto_save
        # Phase 03 Cycle 3: when db_path is set, sessions metadata + messages
        # live in SQLite (shared_state.db). The legacy `self.sessions` dict
        # may still hold session shells for the active call but never holds
        # message history in this mode (H6-conc).
        self.db_path = db_path
        self._lock = threading.RLock()
        self._running = True

        # Load persisted sessions if storage_dir exists (legacy mode only)
        if self.storage_dir and not self.db_path:
            self._load_sessions()

        # Start cleanup thread
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop, args=(cleanup_interval,), daemon=True
        )
        self._cleanup_thread.start()
        logger.info(
            f"ConversationManager initialized (max={max_sessions}, "
            f"timeout={session_timeout}s, sqlite={bool(self.db_path)})"
        )

    def get_or_create_session(
        self, session_id: Optional[str] = None
    ) -> ConversationSession:
        """Get existing session or create new one."""
        with self._lock:
            # Generate new ID if not provided
            if not session_id:
                session_id = self._generate_session_id()
            else:
                # Validate session_id to prevent path traversal
                if not self._validate_session_id(session_id):
                    logger.warning(f"Invalid session_id format: {session_id[:50]}")
                    session_id = self._generate_session_id()

            if self.db_path:
                # SQLite-backed mode (Phase 03 Cycle 3): persist session shell
                # in DB, return a thin proxy with `_db_path` set so its
                # methods read/write through SQLite (H6-conc).
                from core.shared_store import open_durable_connection

                now = time.time()
                conn = open_durable_connection(self.db_path)
                try:
                    row = conn.execute(
                        "SELECT created_at, last_active FROM conversation_sessions "
                        "WHERE session_id=?",
                        (session_id,),
                    ).fetchone()
                    if row is None:
                        conn.execute(
                            "INSERT INTO conversation_sessions"
                            "(session_id, created_at, last_active, metadata) "
                            "VALUES (?, ?, ?, ?)",
                            (session_id, now, now, None),
                        )
                        created_at = now
                    else:
                        created_at = row[0]
                        conn.execute(
                            "UPDATE conversation_sessions SET last_active=? "
                            "WHERE session_id=?",
                            (now, session_id),
                        )
                    conn.commit()
                finally:
                    conn.close()

                proxy = ConversationSession(
                    session_id=session_id,
                    history=deque(maxlen=self.window_size * 2),
                    created_at=created_at,
                    last_active=now,
                )
                proxy._db_path = self.db_path
                # Track the shell in self.sessions for shutdown bookkeeping,
                # but its `history` deque always stays empty (H6-conc check).
                self.sessions[session_id] = proxy
                return proxy

            if session_id not in self.sessions:
                # Evict oldest if at capacity
                if len(self.sessions) >= self.max_sessions:
                    self._evict_oldest()

                self.sessions[session_id] = ConversationSession(
                    session_id=session_id,
                    history=deque(maxlen=self.window_size * 2),  # *2 for user+assistant
                )
                logger.debug(f"Created session: {session_id}")
            else:
                # Update last_active for existing session
                self.sessions[session_id].last_active = time.time()

            return self.sessions[session_id]

    def get_history(self, session_id: str) -> List[Message]:
        """Read full message history for a session.

        SQLite mode: streamed from `conversation_messages` ORDER BY
        (timestamp, id). Legacy mode: snapshot of in-memory deque.
        """
        if self.db_path:
            from core.shared_store import open_durable_connection

            conn = open_durable_connection(self.db_path)
            try:
                rows = conn.execute(
                    "SELECT id, role, content, timestamp "
                    "FROM conversation_messages "
                    "WHERE session_id=? "
                    "ORDER BY timestamp ASC, id ASC",
                    (session_id,),
                ).fetchall()
            finally:
                conn.close()
            return [
                Message(role=role, content=content, timestamp=ts, id=mid)
                for (mid, role, content, ts) in rows
            ]

        session = self.sessions.get(session_id)
        if not session:
            return []
        return list(session.history)

    def get_session(self, session_id: str) -> Optional[ConversationSession]:
        """Get session if exists (thread-safe)."""
        with self._lock:
            return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        with self._lock:
            if self.db_path:
                from core.shared_store import open_durable_immediate

                with open_durable_immediate(self.db_path) as conn:
                    row = conn.execute(
                        "SELECT 1 FROM conversation_sessions WHERE session_id=?",
                        (session_id,),
                    ).fetchone()
                    if row is None and session_id not in self.sessions:
                        return False
                    conn.execute(
                        "DELETE FROM conversation_messages WHERE session_id=?",
                        (session_id,),
                    )
                    conn.execute(
                        "DELETE FROM conversation_sessions WHERE session_id=?",
                        (session_id,),
                    )
                self.sessions.pop(session_id, None)
                logger.debug(f"Deleted session: {session_id}")
                return True

            if session_id in self.sessions:
                del self.sessions[session_id]
                if self.auto_save and self.storage_dir:
                    self._delete_session_file(session_id)
                logger.debug(f"Deleted session: {session_id}")
                return True
            return False

    def clear_session_history(self, session_id: str) -> bool:
        """Clear history but keep session."""
        with self._lock:
            if self.db_path:
                from core.shared_store import open_durable_immediate

                with open_durable_immediate(self.db_path) as conn:
                    row = conn.execute(
                        "SELECT 1 FROM conversation_sessions WHERE session_id=?",
                        (session_id,),
                    ).fetchone()
                    if row is None and session_id not in self.sessions:
                        return False
                    conn.execute(
                        "DELETE FROM conversation_messages WHERE session_id=?",
                        (session_id,),
                    )
                    conn.execute(
                        "UPDATE conversation_sessions SET last_active=? WHERE session_id=?",
                        (time.time(), session_id),
                    )
                session = self.sessions.get(session_id)
                if session:
                    session.clear()
                logger.debug(f"Cleared history: {session_id}")
                return True

            session = self.sessions.get(session_id)
            if session:
                session.clear()
                if self.auto_save and self.storage_dir:
                    self._save_session(session)
                logger.debug(f"Cleared history: {session_id}")
                return True
            return False

    def save_exchange(
        self, session_id: str, user_msg: str, assistant_msg: str
    ) -> None:
        """Save an exchange and persist if auto_save enabled."""
        with self._lock:
            session = self.get_or_create_session(session_id)
            if session:
                session.add_exchange(user_msg, assistant_msg)
                if self.auto_save and self.storage_dir:
                    self._save_session(session)

    def _generate_session_id(self) -> str:
        """Generate unique session ID."""
        return f"sess-{int(time.time())}-{uuid.uuid4().hex[:8]}"

    def _validate_session_id(self, session_id: str) -> bool:
        """Validate session_id format to prevent path traversal attacks."""
        if not session_id or not isinstance(session_id, str):
            return False
        # Must match pattern: alphanumeric, dash, underscore, 1-64 chars
        return bool(SESSION_ID_PATTERN.match(session_id))

    def _evict_oldest(self) -> None:
        """Evict oldest session when at capacity."""
        if not self.sessions:
            return
        oldest_id = min(
            self.sessions.keys(), key=lambda k: self.sessions[k].last_active
        )
        if self.storage_dir:
            self._delete_session_file(oldest_id)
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
                sid
                for sid, session in self.sessions.items()
                if session.is_expired(self.session_timeout)
            ]
            for sid in expired:
                if self.storage_dir:
                    self._delete_session_file(sid)
                del self.sessions[sid]
            if expired:
                logger.info(f"Cleaned {len(expired)} expired sessions")

    def _save_session(self, session: ConversationSession) -> None:
        """Save session to disk."""
        if not self.storage_dir:
            return
        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            filepath = self.storage_dir / f"{session.session_id}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(session.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save session {session.session_id}: {e}")

    def _load_sessions(self) -> None:
        """Load sessions from disk on startup."""
        if not self.storage_dir or not self.storage_dir.exists():
            return
        try:
            loaded = 0
            for filepath in self.storage_dir.glob("*.json"):
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    session = ConversationSession.from_dict(
                        data, maxlen=self.window_size * 2
                    )
                    # Skip expired sessions
                    if not session.is_expired(self.session_timeout):
                        self.sessions[session.session_id] = session
                        loaded += 1
                    else:
                        filepath.unlink()  # Delete expired session file
                except Exception as e:
                    logger.warning(f"Failed to load session from {filepath}: {e}")
            if loaded:
                logger.info(f"Loaded {loaded} sessions from disk")
        except Exception as e:
            logger.error(f"Failed to load sessions: {e}")

    def _delete_session_file(self, session_id: str) -> None:
        """Delete session file from disk."""
        if not self.storage_dir:
            return
        try:
            filepath = self.storage_dir / f"{session_id}.json"
            if filepath.exists():
                filepath.unlink()
        except Exception as e:
            logger.warning(f"Failed to delete session file {session_id}: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get manager statistics."""
        return {
            "active_sessions": len(self.sessions),
            "max_sessions": self.max_sessions,
            "session_timeout": self.session_timeout,
            "window_size": self.window_size,
            "storage_enabled": self.storage_dir is not None,
        }

    def shutdown(self) -> None:
        """Stop cleanup thread and save all sessions."""
        self._running = False
        if self.storage_dir:
            with self._lock:
                for session in self.sessions.values():
                    self._save_session(session)
            logger.info("All sessions saved to disk")


# Singleton instance
_conversation_manager: Optional[ConversationManager] = None
_conversation_manager_lock = threading.Lock()


def get_conversation_manager(
    storage_dir: Optional[str] = None,
    **kwargs,
) -> ConversationManager:
    """Get or create singleton ConversationManager (thread-safe)."""
    global _conversation_manager
    if _conversation_manager is None:
        with _conversation_manager_lock:
            if _conversation_manager is None:
                _conversation_manager = ConversationManager(
                    storage_dir=storage_dir, **kwargs
                )
    return _conversation_manager


def reset_conversation_manager() -> None:
    """Reset singleton for testing purposes (thread-safe)."""
    global _conversation_manager
    with _conversation_manager_lock:
        if _conversation_manager:
            _conversation_manager.shutdown()
        _conversation_manager = None
