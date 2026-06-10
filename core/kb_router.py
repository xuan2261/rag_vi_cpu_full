"""KB router — Phase 3 + Phase 4 of kb-auto-routing plan.

Embedding-based KB selection with 3-zone confidence margins:
  SILENT          — margin >= delta_high          (auto-pick top1, no UI hint)
  BADGE           — delta_low < margin < delta_high (auto-pick + "matched X" badge)
  RERANK_TIEBREAK — margin <= delta_low AND top1 >= abs_floor (Phase 4 hands off)
  DISAMBIGUATE    — top1 < abs_floor              (ask the user)

Embedding-only path: BM25 short-query fallback intentionally dropped; see
plan validation log entry "Vietnamese tokenizer".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Iterable, List, Optional, Sequence

import numpy as np

from core.kb_router_crag import ValidationResult

DEFAULT_DELTA_HIGH = 0.15
DEFAULT_DELTA_LOW = 0.05
DEFAULT_ABS_FLOOR = 0.30


import threading
from concurrent.futures import Future

_inflight_lock = threading.Lock()
_inflight: dict[tuple, Future] = {}
_LAZY_TIMEOUT = 2.0


class NoLiveKBCandidates(ValueError):
    """No go_live KB survived filtering (empty pool / all stale / dim mismatch)."""


class RoutingMode(str, Enum):
    SILENT = "silent"
    BADGE = "badge"
    DISAMBIGUATE = "disambiguate"
    RERANK_TIEBREAK = "rerank_tiebreak"


@dataclass
class CandidateScore:
    kb_name: str
    similarity: float


@dataclass
class RoutingDecision:
    kb_name: Optional[str]
    mode: RoutingMode
    confidence: float
    top1_sim: float
    margin: float
    top3_candidates: List[CandidateScore] = field(default_factory=list)
    mode_downgrade: bool = False


def _to_unit_vector(vec) -> Optional[np.ndarray]:
    if vec is None:
        return None
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm <= 0:
        return None
    return arr / norm


class KBRouter:
    """Score KB descriptors against a query embedding and emit a routing decision."""

    def __init__(
        self,
        embedding,
        kb_manager,
        delta_high: float = DEFAULT_DELTA_HIGH,
        delta_low: float = DEFAULT_DELTA_LOW,
        abs_floor: float = DEFAULT_ABS_FLOOR,
        current_embedding_model_hash: Optional[str] = None,
    ):
        self.embedding = embedding
        self.kb_manager = kb_manager
        self.delta_high = delta_high
        self.delta_low = delta_low
        self.abs_floor = abs_floor
        self.current_embedding_model_hash = current_embedding_model_hash

    def _list_candidate_kbs(self) -> List[str]:
        list_kbs = getattr(self.kb_manager, "list_kbs", None)
        if callable(list_kbs):
            return list(list_kbs())
        return []

    def _is_stale_hash(self, descriptor_hash: Optional[str]) -> bool:
        if not self.current_embedding_model_hash:
            from core.rag_logger import rag_logger
            if not getattr(self, "_warned_none_hash", False):
                self._warned_none_hash = True
                rag_logger.warning(
                    "KB_ROUTER",
                    "current_embedding_model_hash is None: treating all candidates as stale (fail closed)",
                )
            return True
        if not descriptor_hash:
            return True
        return descriptor_hash != self.current_embedding_model_hash

    def _ensure_descriptor_vector(
        self, kb_name: str, query_dim: int
    ) -> Optional[np.ndarray]:
        from core.kb_descriptor import DescriptorBuilder
        from core.kb_pkg.models import KBMetadata
        from core.rag_logger import rag_logger

        descriptor = self.kb_manager.get_descriptor(kb_name) or {}
        existing = descriptor.get("descriptor_vector")
        if existing is not None and len(existing) == query_dim:
            unit = _to_unit_vector(existing)
            if unit is not None:
                return unit

        kb_info = self.kb_manager.get_kb_info(kb_name) or {}
        metadata_dict = kb_info.get("metadata")
        if not metadata_dict:
            return None
        try:
            metadata = KBMetadata.from_dict(metadata_dict)
        except Exception:
            return None
        descriptor_text = DescriptorBuilder.compute_descriptor_text(metadata)
        if not descriptor_text:
            return None

        # Single-flight check
        key = (kb_name, self.current_embedding_model_hash)
        with _inflight_lock:
            fut = _inflight.get(key)
            if fut is None:
                fut = Future()
                _inflight[key] = fut
                producer = True
            else:
                producer = False

        if producer:
            try:
                embedded = self.embedding.encode(descriptor_text)
                self.kb_manager.set_descriptor_vector(
                    kb_name,
                    np.asarray(embedded, dtype=np.float32).tolist(),
                    hash=self.current_embedding_model_hash,
                    expected_go_live=True,
                )
                fut.set_result(embedded)
            except Exception as exc:
                fut.set_exception(exc)
                raise
            finally:
                with _inflight_lock:
                    _inflight.pop(key, None)
        
        try:
            res = fut.result(timeout=_LAZY_TIMEOUT)
            return _to_unit_vector(res)
        except Exception as e:
            with _inflight_lock:
                _inflight.pop(key, None)
            rag_logger.warning(
                "KB_ROUTER",
                f"Failed lazy descriptor vector calculation for {kb_name}: {e}"
            )
            return None

    def _score_candidates(
        self, query_embedding: np.ndarray
    ) -> List[CandidateScore]:
        scores, _live_kb_count = self._score_candidates_with_live_count(
            query_embedding
        )
        return scores

    def _score_candidates_with_live_count(
        self, query_embedding: np.ndarray
    ) -> tuple[List[CandidateScore], int]:
        """Score go_live candidates and count them in a SINGLE candidate pass.

        Returning the live count alongside the scores avoids a second loop over
        the candidate KBs (which re-fetched descriptors and risked a TOCTOU
        skew if the descriptor set changed between passes). ``live_kb_count``
        counts every go_live KB, including those filtered out for stale embedding
        hashes, matching the prior two-loop semantics.
        """
        q_unit = _to_unit_vector(query_embedding)
        if q_unit is None:
            # Zero-norm query can't be scored, but still count go_live KBs so the
            # decision path matches the prior two-loop behaviour (DISAMBIGUATE
            # when live KBs exist rather than NoLiveKBCandidates).
            live_kb_count = 0
            for kb_name in self._list_candidate_kbs():
                descriptor = self.kb_manager.get_descriptor(kb_name) or {}
                if descriptor.get("go_live"):
                    live_kb_count += 1
            return [], live_kb_count
        query_dim = int(q_unit.shape[0])
        scores: List[CandidateScore] = []
        stale_count = 0
        live_kb_count = 0
        for kb_name in self._list_candidate_kbs():
            descriptor = self.kb_manager.get_descriptor(kb_name) or {}
            if not descriptor.get("go_live"):
                continue
            live_kb_count += 1
            if self._is_stale_hash(descriptor.get("embedding_model_hash")):
                stale_count += 1
                continue
            kb_unit = self._ensure_descriptor_vector(kb_name, query_dim)
            if kb_unit is None or kb_unit.shape[0] != query_dim:
                continue
            similarity = float(np.dot(q_unit, kb_unit))
            scores.append(CandidateScore(kb_name=kb_name, similarity=similarity))
        if stale_count > 0:
            from core.rag_logger import rag_logger
            rag_logger.warning(
                "KB_ROUTER",
                f"Filtered out {stale_count} candidates due to embedding model hash drift in _score_candidates."
            )
        scores.sort(key=lambda c: c.similarity, reverse=True)
        return scores, live_kb_count

    def _decide(
        self,
        scored: List[CandidateScore],
        has_original_candidates: bool = False,
        live_kb_count: int = 1,
    ) -> RoutingDecision:
        if not scored:
            if has_original_candidates:
                return RoutingDecision(
                    kb_name=None,
                    mode=RoutingMode.DISAMBIGUATE,
                    confidence=0.0,
                    top1_sim=0.0,
                    margin=0.0,
                    top3_candidates=[],
                )
            raise NoLiveKBCandidates("No go_live KB candidates available")
        top = scored[0]
        if len(scored) == 1:
            # Apply abs_floor: a below-floor single candidate auto-routing
            # confidently is meaningless when MULTIPLE go-live KBs exist.
            # But with exactly ONE go-live KB, still route to the sole KB —
            # downstream "không tìm thấy trong tài liệu" handles off-topic
            # relevance; a disambiguate dead-end would break one-KB installs.
            if live_kb_count > 1 and top.similarity < self.abs_floor:
                return RoutingDecision(
                    kb_name=None,
                    mode=RoutingMode.DISAMBIGUATE,
                    confidence=top.similarity,
                    top1_sim=top.similarity,
                    margin=top.similarity,
                    top3_candidates=scored[:3],
                )
            return RoutingDecision(
                kb_name=top.kb_name,
                mode=RoutingMode.SILENT,
                confidence=top.similarity,
                top1_sim=top.similarity,
                margin=top.similarity,
                top3_candidates=scored[:3],
            )
        margin = top.similarity - scored[1].similarity
        if top.similarity < self.abs_floor:
            mode = RoutingMode.DISAMBIGUATE
        elif margin >= self.delta_high:
            mode = RoutingMode.SILENT
        elif margin > self.delta_low:
            mode = RoutingMode.BADGE
        else:
            mode = RoutingMode.RERANK_TIEBREAK
        return RoutingDecision(
            kb_name=top.kb_name,
            mode=mode,
            confidence=top.similarity,
            top1_sim=top.similarity,
            margin=margin,
            top3_candidates=scored[:3],
        )

    def route(
        self,
        query: str,
        query_embedding: Optional[np.ndarray] = None,
    ) -> RoutingDecision:
        if query_embedding is None:
            query_embedding = np.asarray(
                self.embedding.encode(query), dtype=np.float32
            )
        else:
            query_embedding = np.asarray(query_embedding, dtype=np.float32)
        scored, live_kb_count = self._score_candidates_with_live_count(
            query_embedding
        )
        return self._decide(
            scored,
            has_original_candidates=live_kb_count > 0,
            live_kb_count=live_kb_count,
        )

    def route_kb(self, query: str, candidates: Iterable[Any]) -> RoutingDecision:
        """Public surface scoring an explicit list of KBMetadata candidates.

        Skips KBs that are not go_live, have a stale ``embedding_model_hash``
        relative to ``current_embedding_model_hash``, or carry a descriptor
        vector with the wrong dimension. Raises ``NoLiveKBCandidates`` if no
        candidate survives the filter.
        """
        query_emb = np.asarray(self.embedding.encode(query), dtype=np.float32)
        q_unit = _to_unit_vector(query_emb)
        if q_unit is None:
            raise NoLiveKBCandidates("query embedding has zero norm")
        query_dim = int(q_unit.shape[0])
        scores: List[CandidateScore] = []
        stale_count = 0
        live_kb_count = 0
        for metadata in candidates:
            if not getattr(metadata, "go_live", False):
                continue
            live_kb_count += 1
            if self._is_stale_hash(getattr(metadata, "embedding_model_hash", None)):
                stale_count += 1
                continue
            vec = getattr(metadata, "descriptor_vector", None)
            if vec is None or len(vec) != query_dim:
                continue
            kb_unit = _to_unit_vector(vec)
            if kb_unit is None:
                continue
            similarity = float(np.dot(q_unit, kb_unit))
            scores.append(CandidateScore(kb_name=metadata.name, similarity=similarity))
        if stale_count > 0:
            from core.rag_logger import rag_logger
            rag_logger.warning(
                "KB_ROUTER",
                f"Filtered out {stale_count} candidates due to embedding model hash drift in route_kb."
            )
        scores.sort(key=lambda c: c.similarity, reverse=True)
        return self._decide(
            scores,
            has_original_candidates=live_kb_count > 0,
            live_kb_count=live_kb_count,
        )

    def resolve_tiebreak(
        self,
        query: str,
        candidates: Sequence[Any],
        search_fn: Callable[[str, str, int], List[dict]],
        rerank_fn: Optional[Callable[[str, List[dict], int], List[dict]]],
        top_k: int = 5,
    ) -> Optional[str]:
        """Thin delegate — see ``core.kb_router_tiebreak.resolve_tiebreak``."""
        from core.kb_router_tiebreak import resolve_tiebreak as _resolve

        return _resolve(query, candidates, search_fn, rerank_fn, top_k=top_k)

    def validate_retrieval(
        self,
        reranked_chunks: List[dict],
        routing_decision: RoutingDecision,
        *,
        locked: bool = False,
        already_retried: bool = False,
        rerank_threshold: float = 0.25,
    ) -> "ValidationResult":
        """Thin delegate — see ``core.kb_router_crag.validate_retrieval``.

        Not yet integrated into the live /ask path; retained for a future
        post-retrieval routing-validation feature.
        """
        from core.kb_router_crag import validate_retrieval as _validate

        return _validate(
            self,
            reranked_chunks,
            routing_decision,
            locked=locked,
            already_retried=already_retried,
            rerank_threshold=rerank_threshold,
        )


_router_instance: Optional[KBRouter] = None


def get_kb_router() -> Optional[KBRouter]:
    return _router_instance


def set_kb_router(router: Optional[KBRouter]) -> None:
    global _router_instance
    _router_instance = router


__all__ = [
    "CandidateScore",
    "KBRouter",
    "NoLiveKBCandidates",
    "RoutingDecision",
    "RoutingMode",
    "ValidationResult",
    "DEFAULT_DELTA_HIGH",
    "DEFAULT_DELTA_LOW",
    "DEFAULT_ABS_FLOOR",
    "get_kb_router",
    "set_kb_router",
]
