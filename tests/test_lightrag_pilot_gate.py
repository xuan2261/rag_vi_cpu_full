from __future__ import annotations

from experiments.lightrag_pilot import decide_lightrag_pilot, render_decision_report


def _result(case_id: str, tags: list[str], article_hit: bool = True):
    return {
        "case": {"id": case_id, "tags": tags},
        "metrics": {
            "article_hit": article_hit,
            "citation_valid": article_hit,
            "must_contain_pass": True,
            "must_not_contain_pass": True,
        },
        "error": "",
    }


def test_gate_rejects_pilot_when_graph_failures_below_threshold():
    decision = decide_lightrag_pilot(
        [
            _result("multi_ok", ["multi-hop"], article_hit=True),
            _result("exact_fail", ["exact-article"], article_hit=False),
        ],
        threshold=1,
    )

    assert decision.decision == "pilot_rejected"
    assert decision.approved is False
    assert decision.graph_cases == 1
    assert decision.graph_failures == 0


def test_gate_recommends_pilot_when_graph_failures_reach_threshold():
    decision = decide_lightrag_pilot(
        [
            _result("compare_fail", ["comparison"], article_hit=False),
            _result("multi_fail", ["multi-hop"], article_hit=False),
            _result("exact_fail", ["exact-article"], article_hit=False),
        ],
        threshold=2,
    )

    assert decision.decision == "pilot_recommended"
    assert decision.approved is True
    assert decision.failed_case_ids == ("compare_fail", "multi_fail")


def test_decision_report_is_explicit_go_or_no_go():
    decision = decide_lightrag_pilot([_result("multi_ok", ["multi-hop"])])
    report = render_decision_report(decision, "eval.json")

    assert "Decision: **NO-GO**" in report
    assert "Source eval: `eval.json`" in report
    assert "Unresolved Questions" in report
