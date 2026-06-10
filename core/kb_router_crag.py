"""CRAG-style post-retrieval validation — Phase 7 of kb-auto-routing plan.

Split out of ``core/kb_router.py`` to keep that module under the 250-LOC budget.
Decides whether to retry retrieval against the next-best KB candidate when the
reranker is uncertain *and* the router itself was uncertain (margin below
``delta_high``). Respects session locks, disambiguation mode, and an idempotent
``already_retried`` flag from the caller.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from core.kb_router import KBRouter, RoutingDecision


@dataclass
class ValidationResult:
    """Outcome of CRAG-style post-retrieval validation."""
    should_retry: bool
    retry_kb: Optional[str]
    confidence_signal: float


def validate_retrieval(
    router: "KBRouter",
    reranked_chunks: List[dict],
    routing_decision: "RoutingDecision",
    *,
    locked: bool = False,
    already_retried: bool = False,
    rerank_threshold: float = 0.25,
) -> ValidationResult:
    """Decide whether to retry retrieval against the next KB candidate.

    NOT YET INTEGRATED: this validation is not invoked on the live /ask path;
    it is retained for a future post-retrieval routing-validation feature.
    Until it is wired in, the crag-retry analytics endpoint reports
    ``instrumented: false``.

    Defensive go_live re-check on top-2 catches the case where a KB went offline
    between routing and validation.
    """
    from core.kb_router import RoutingMode

    max_rerank = max(
        (float(c.get("rerank_score", 0.0)) for c in reranked_chunks),
        default=0.0,
    )

    if locked or already_retried:
        return ValidationResult(False, None, max_rerank)
    if routing_decision.mode == RoutingMode.DISAMBIGUATE:
        return ValidationResult(False, None, max_rerank)
    if max_rerank >= rerank_threshold:
        return ValidationResult(False, None, max_rerank)
    if routing_decision.margin >= router.delta_high:
        return ValidationResult(False, None, max_rerank)

    candidates = routing_decision.top3_candidates
    if len(candidates) < 2:
        return ValidationResult(False, None, max_rerank)
    top2 = candidates[1]
    if top2.similarity < router.abs_floor:
        return ValidationResult(False, None, max_rerank)

    descriptor = None
    try:
        descriptor = router.kb_manager.get_descriptor(top2.kb_name)
    except Exception:
        descriptor = None
    if descriptor is not None and not descriptor.get("go_live", False):
        return ValidationResult(False, None, max_rerank)

    return ValidationResult(True, top2.kb_name, max_rerank)


__all__ = ["ValidationResult", "validate_retrieval"]
