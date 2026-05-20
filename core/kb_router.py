"""KB router — Phase 3 of kb-auto-routing plan.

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
from typing import List, Optional

import numpy as np

DEFAULT_DELTA_HIGH = 0.15
DEFAULT_DELTA_LOW = 0.05
DEFAULT_ABS_FLOOR = 0.30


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
    ):
        self.embedding = embedding
        self.kb_manager = kb_manager
        self.delta_high = delta_high
        self.delta_low = delta_low
        self.abs_floor = abs_floor

    def _list_candidate_kbs(self) -> List[str]:
        list_kbs = getattr(self.kb_manager, "list_kbs", None)
        if callable(list_kbs):
            return list(list_kbs())
        return []

    def _ensure_descriptor_vector(
        self, kb_name: str, query_dim: int
    ) -> Optional[np.ndarray]:
        from core.kb_descriptor import DescriptorBuilder
        from core.kb_pkg.models import KBMetadata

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
        embedded = self.embedding.encode(descriptor_text)
        new_vec = np.asarray(embedded, dtype=np.float32).tolist()
        try:
            self.kb_manager.set_descriptor_vector(kb_name, new_vec)
        except Exception:
            pass
        return _to_unit_vector(new_vec)

    def _score_candidates(
        self, query_embedding: np.ndarray
    ) -> List[CandidateScore]:
        q_unit = _to_unit_vector(query_embedding)
        if q_unit is None:
            return []
        query_dim = int(q_unit.shape[0])
        scores: List[CandidateScore] = []
        for kb_name in self._list_candidate_kbs():
            descriptor = self.kb_manager.get_descriptor(kb_name) or {}
            if not descriptor.get("go_live"):
                continue
            kb_unit = self._ensure_descriptor_vector(kb_name, query_dim)
            if kb_unit is None or kb_unit.shape[0] != query_dim:
                continue
            similarity = float(np.dot(q_unit, kb_unit))
            scores.append(CandidateScore(kb_name=kb_name, similarity=similarity))
        scores.sort(key=lambda c: c.similarity, reverse=True)
        return scores

    def _decide(self, scored: List[CandidateScore]) -> RoutingDecision:
        if not scored:
            raise ValueError("No go_live KB candidates available")
        top = scored[0]
        if len(scored) == 1:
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
        scored = self._score_candidates(query_embedding)
        return self._decide(scored)


_router_instance: Optional[KBRouter] = None


def get_kb_router() -> Optional[KBRouter]:
    return _router_instance


def set_kb_router(router: Optional[KBRouter]) -> None:
    global _router_instance
    _router_instance = router


__all__ = [
    "CandidateScore",
    "KBRouter",
    "RoutingDecision",
    "RoutingMode",
    "DEFAULT_DELTA_HIGH",
    "DEFAULT_DELTA_LOW",
    "DEFAULT_ABS_FLOOR",
    "get_kb_router",
    "set_kb_router",
]
