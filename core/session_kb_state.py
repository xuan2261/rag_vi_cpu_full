"""Session-lock + topic-shift detection — Phase 6 of kb-auto-routing plan.

Multi-turn UX glue that sits between the KB router and /ask. Once the router
returns RoutingMode.SILENT for the same KB twice in a row we lock that KB so
follow-up questions skip routing. We unlock on topic shift (cosine distance
to the running centroid > 0.4) or explicit user reset, and we let pronoun-
referring short queries inherit the lock even when their embedding drifted.

Single-process, in-memory (single-worker uvicorn assumption verified in plan
validation log). Multi-worker shared state is a Phase 2+ concern.
"""

from __future__ import annotations

import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from core.kb_router import RoutingMode

# Vietnamese anaphoric-reference tokens, diacritics PRESERVED. Matching with
# diacritics keeps genuine demonstratives ("này", "đó") distinct from common
# homographs that collapse onto them when diacritics are stripped — e.g.
# temporal "nay" ("năm nay" = this year) vs demonstrative "này", and causal
# "do" ("lý do" = reason) vs demonstrative "đó". Stripping conflated these and
# force-inherited the session lock for genuinely new short questions.
_PRONOUN_TOKENS = {
    "nó", "đó", "này", "đây", "đấy", "kia", "trên", "dưới",
}
_PRONOUN_PHRASES = {"vừa rồi"}
_TOPIC_SHIFT_THRESHOLD = 0.4
_PRONOUN_MAX_TOKENS = 15
_LOCK_WINDOW = 2
_CENTROID_WINDOW = 3
# Hard cap on concurrent sessions. Each session holds a ~3KB float32 centroid;
# without a cap the store leaks slowly over uptime. Generous vs realistic LAN
# concurrency (tens of users) so eviction is rare.
MAX_SESSIONS = 2000


def _strip_diacritics(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _has_pronoun_ref(query: str) -> bool:
    norm = (query or "").lower()
    if not norm:
        return False
    if any(phrase in norm for phrase in _PRONOUN_PHRASES):
        return True
    # Word-boundary match on diacritic-preserved tokens. \b is unreliable around
    # Vietnamese letters under Unicode, so split on non-letter separators.
    tokens = set(re.split(r"[^0-9A-Za-zÀ-ỹ]+", norm))
    return bool(tokens & _PRONOUN_TOKENS)


def _cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    if norm_a <= 0 or norm_b <= 0:
        return float("inf")
    cosine = float(np.dot(a, b) / (norm_a * norm_b))
    return 1.0 - cosine


@dataclass
class SessionKBState:
    locked_kb: Optional[str] = None
    recent_routes: List[str] = field(default_factory=list)
    recent_modes: List[RoutingMode] = field(default_factory=list)
    recent_embeddings: List[np.ndarray] = field(default_factory=list)
    query_centroid: Optional[np.ndarray] = None
    last_updated: float = field(default_factory=time.monotonic)
    # Separate access-recency timestamp: bumped on every read AND write so LRU
    # eviction does not drop a conversation kept alive purely via reads
    # (pronoun follow-ups that inherit the lock). last_updated stays write-only
    # for TTL expiry semantics.
    last_accessed: float = field(default_factory=time.monotonic)


class SessionKBStore:
    """In-memory per-session KB lock store with TTL eviction."""

    def __init__(self, ttl_minutes: int = 30):
        self.ttl_seconds = max(0.0, ttl_minutes * 60.0)
        self._sessions: Dict[str, SessionKBState] = {}
        self._lock = threading.RLock()
        # Strictly-increasing access counter for LRU ordering. time.monotonic()
        # has coarse resolution (~15ms on Windows) so a tight insert loop ties
        # many entries; a counter guarantees a total order so an actively-read
        # session is never tie-evicted. Caller must hold _lock to touch it.
        self._access_counter = 0

    def _touch_locked(self, state: "SessionKBState") -> None:
        """Mark a session most-recently-accessed. Caller MUST hold self._lock."""
        self._access_counter += 1
        state.last_accessed = self._access_counter

    def get(self, session_id: str) -> Optional[SessionKBState]:
        with self._lock:
            state = self._sessions.get(session_id)
            if state is not None:
                # Active read — bump recency so LRU eviction won't drop a
                # conversation that is still being referenced.
                self._touch_locked(state)
            return state

    def update(
        self,
        session_id: str,
        kb_name: str,
        mode: RoutingMode,
        query_embedding: np.ndarray,
    ) -> SessionKBState:
        with self._lock:
            # Opportunistic expiry on the insert path — no external scheduler.
            self._sweep_expired_locked()

            state = self._sessions.get(session_id)
            if state is None:
                state = SessionKBState()
                self._sessions[session_id] = state

            emb = np.asarray(query_embedding, dtype=np.float32).copy()
            state.recent_routes.append(kb_name)
            state.recent_modes.append(mode)
            state.recent_embeddings.append(emb)
            if len(state.recent_routes) > _CENTROID_WINDOW:
                state.recent_routes = state.recent_routes[-_CENTROID_WINDOW:]
                state.recent_modes = state.recent_modes[-_CENTROID_WINDOW:]
                state.recent_embeddings = state.recent_embeddings[-_CENTROID_WINDOW:]

            if state.recent_embeddings:
                stacked = np.vstack(state.recent_embeddings)
                state.query_centroid = stacked.mean(axis=0).astype(np.float32)
            state.locked_kb = self._compute_lock(state)
            state.last_updated = time.monotonic()
            self._touch_locked(state)

            # Enforce the hard cap with access-recency LRU eviction.
            self._evict_over_cap_locked()
            return state

    @staticmethod
    def _compute_lock(state: SessionKBState) -> Optional[str]:
        if len(state.recent_routes) < _LOCK_WINDOW:
            return None
        last_routes = state.recent_routes[-_LOCK_WINDOW:]
        last_modes = state.recent_modes[-_LOCK_WINDOW:]
        if not all(mode == RoutingMode.SILENT for mode in last_modes):
            return None
        if len(set(last_routes)) != 1:
            return None
        return last_routes[0]

    def should_inherit(
        self,
        session_id: str,
        query: str,
        query_embedding: np.ndarray,
    ) -> Optional[str]:
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None or state.locked_kb is None:
                return None
            # Active read on a locked session — bump recency so the LRU cap
            # won't evict a conversation being kept alive by follow-ups.
            self._touch_locked(state)
            emb = np.asarray(query_embedding, dtype=np.float32)
            topic_shift = (
                state.query_centroid is not None
                and _cosine_distance(emb, state.query_centroid) > _TOPIC_SHIFT_THRESHOLD
            )
            if not topic_shift:
                return state.locked_kb
            token_count = len((query or "").split())
            if _has_pronoun_ref(query) and token_count <= _PRONOUN_MAX_TOKENS:
                return state.locked_kb
            return None

    def unlock(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)

    def _sweep_expired_locked(self) -> int:
        """Drop entries past TTL. Caller MUST hold self._lock."""
        if self.ttl_seconds == float("inf"):
            return 0
        cutoff = time.monotonic() - self.ttl_seconds
        expired = [
            sid for sid, state in list(self._sessions.items())
            if state.last_updated <= cutoff
        ]
        for sid in expired:
            self._sessions.pop(sid, None)
        return len(expired)

    def _evict_over_cap_locked(self) -> int:
        """Evict least-recently-ACCESSED entries until at/below MAX_SESSIONS.
        Caller MUST hold self._lock."""
        overflow = len(self._sessions) - MAX_SESSIONS
        if overflow <= 0:
            return 0
        # Sort by access recency (oldest first) and drop the overflow.
        victims = sorted(
            self._sessions.items(), key=lambda kv: kv[1].last_accessed
        )[:overflow]
        for sid, _ in victims:
            self._sessions.pop(sid, None)
        return len(victims)

    def sweep_once(self) -> int:
        """Manually run expiry (test/admin hook). Returns count removed."""
        with self._lock:
            return self._sweep_expired_locked()

    def cleanup_expired(self) -> int:
        with self._lock:
            return self._sweep_expired_locked()


_session_kb_store: Optional[SessionKBStore] = None


def get_session_kb_store() -> SessionKBStore:
    global _session_kb_store
    if _session_kb_store is None:
        _session_kb_store = SessionKBStore()
    return _session_kb_store


def reset_session_kb_store() -> None:
    global _session_kb_store
    _session_kb_store = None


__all__ = [
    "SessionKBState",
    "SessionKBStore",
    "get_session_kb_store",
    "reset_session_kb_store",
]
