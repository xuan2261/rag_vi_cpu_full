from __future__ import annotations

from dataclasses import dataclass
from typing import Any


GRAPH_FAILURE_TAGS = frozenset({
    "relation",
    "multi-hop",
    "comparison",
    "cross-document",
    "cross-document-comparison",
})

FAILURE_METRICS = (
    "article_hit",
    "citation_valid",
    "must_contain_pass",
    "must_not_contain_pass",
)


@dataclass(frozen=True)
class GateDecision:
    decision: str
    graph_cases: int
    graph_failures: int
    threshold: int
    failed_case_ids: tuple[str, ...]

    @property
    def approved(self) -> bool:
        return self.decision == "pilot_recommended"


def decide_lightrag_pilot(
    eval_results: list[dict[str, Any]],
    threshold: int = 2,
    graph_tags: set[str] | frozenset[str] = GRAPH_FAILURE_TAGS,
) -> GateDecision:
    """Return go/no-go for an isolated LightRAG experiment."""
    failed_case_ids: list[str] = []
    graph_cases = 0
    for result in eval_results:
        case = result.get("case", {})
        tags = set(case.get("tags", []))
        if not tags.intersection(graph_tags):
            continue
        graph_cases += 1
        metrics = result.get("metrics", {})
        if _has_relevant_failure(metrics):
            failed_case_ids.append(str(case.get("id", "unknown")))

    decision = "pilot_recommended" if len(failed_case_ids) >= threshold else "pilot_rejected"
    return GateDecision(
        decision=decision,
        graph_cases=graph_cases,
        graph_failures=len(failed_case_ids),
        threshold=threshold,
        failed_case_ids=tuple(failed_case_ids),
    )


def render_decision_report(decision: GateDecision, source_report: str) -> str:
    status = "GO" if decision.approved else "NO-GO"
    lines = [
        "# LightRAG Pilot Gate Decision",
        "",
        "Date: 2026-05-31",
        "",
        f"Source eval: `{source_report}`",
        f"Decision: **{status}** ({decision.decision})",
        "",
        "## Gate",
        "",
        f"- Graph-relevant cases: {decision.graph_cases}",
        f"- Graph-relevant failures: {decision.graph_failures}",
        f"- Failure threshold: {decision.threshold}",
        f"- Failed case IDs: {', '.join(decision.failed_case_ids) or 'none'}",
        "",
        "## Outcome",
        "",
    ]
    if decision.approved:
        lines.extend([
            "- Create an isolated `experiments/lightrag_pilot/` pilot plan.",
            "- Keep production `/ask` path unchanged until pilot metrics beat baseline.",
        ])
    else:
        lines.extend([
            "- Do not start a LightRAG pilot in this phase.",
            "- Continue improving retrieval with cheaper metadata/context fixes first.",
        ])
    lines.extend(["", "## Unresolved Questions", "", "- None.", ""])
    return "\n".join(lines)


def _has_relevant_failure(metrics: dict[str, Any]) -> bool:
    return any(metrics.get(name) is False for name in FAILURE_METRICS)
