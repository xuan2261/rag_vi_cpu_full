"""Phase 8 — auto-calibration of KB router thresholds (TDD red phase)."""

from __future__ import annotations

import pytest


# ---------- dataset collection ----------


class _StubKBManager:
    def __init__(self, descriptors):
        self._descriptors = descriptors

    def list_kbs(self):
        return list(self._descriptors)

    def get_descriptor(self, kb_name):
        return self._descriptors.get(kb_name)


def test_collect_dataset_includes_only_go_live_kbs():
    from core.kb_router_calibration import collect_labeled_dataset

    mgr = _StubKBManager({
        "kb_a": {"go_live": True, "sample_queries": ["q1", "q2"]},
        "kb_b": {"go_live": False, "sample_queries": ["q3", "q4"]},
    })
    dataset = collect_labeled_dataset(mgr)
    kbs = {label for _q, label in dataset}
    assert kbs == {"kb_a"}


def test_collect_dataset_labels_each_query_with_source_kb():
    from core.kb_router_calibration import collect_labeled_dataset

    mgr = _StubKBManager({
        "kb_a": {"go_live": True, "sample_queries": ["q1", "q2"]},
        "kb_b": {"go_live": True, "sample_queries": ["q3"]},
    })
    dataset = collect_labeled_dataset(mgr)
    assert ("q1", "kb_a") in dataset
    assert ("q2", "kb_a") in dataset
    assert ("q3", "kb_b") in dataset
    assert len(dataset) == 3


def test_collect_dataset_handles_no_go_live_kbs_returns_empty():
    from core.kb_router_calibration import collect_labeled_dataset

    mgr = _StubKBManager({"kb_a": {"go_live": False, "sample_queries": ["q1"]}})
    assert collect_labeled_dataset(mgr) == []


def test_collect_dataset_skips_kbs_without_sample_queries():
    from core.kb_router_calibration import collect_labeled_dataset

    mgr = _StubKBManager({
        "kb_a": {"go_live": True, "sample_queries": []},
        "kb_b": {"go_live": True},
        "kb_c": {"go_live": True, "sample_queries": ["only"]},
    })
    dataset = collect_labeled_dataset(mgr)
    assert dataset == [("only", "kb_c")]


# ---------- threshold computation ----------


def _result(predicted_kb, expected_kb, top1, margin):
    return {
        "expected_kb": expected_kb,
        "predicted_kb": predicted_kb,
        "top1_sim": top1,
        "margin": margin,
        "correct": predicted_kb == expected_kb,
    }


def test_compute_thresholds_returns_percentile_based_values():
    from core.kb_router_calibration import compute_thresholds

    correct_margins = [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.28,
                       0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.28,
                       0.05, 0.08, 0.10, 0.12, 0.15]
    results = [_result("kb_a", "kb_a", 0.6, m) for m in correct_margins]
    thresholds = compute_thresholds(results)
    assert thresholds["delta_low"] < thresholds["delta_high"]
    assert 0.02 <= thresholds["delta_low"] <= 0.30
    assert 0.02 <= thresholds["delta_high"] <= 0.30


def test_compute_thresholds_falls_back_when_dataset_too_small():
    from core.kb_router_calibration import compute_thresholds
    from core.kb_router import (
        DEFAULT_DELTA_HIGH,
        DEFAULT_DELTA_LOW,
        DEFAULT_ABS_FLOOR,
    )

    results = [_result("kb_a", "kb_a", 0.6, 0.1) for _ in range(5)]
    thresholds = compute_thresholds(results)
    assert thresholds["delta_high"] == DEFAULT_DELTA_HIGH
    assert thresholds["delta_low"] == DEFAULT_DELTA_LOW
    assert thresholds["abs_floor"] == DEFAULT_ABS_FLOOR


def test_compute_thresholds_caps_extreme_values():
    from core.kb_router_calibration import compute_thresholds

    extreme = [_result("kb_a", "kb_a", 0.99, 0.95) for _ in range(25)]
    thresholds = compute_thresholds(extreme)
    assert thresholds["delta_high"] <= 0.30
    assert thresholds["delta_low"] >= 0.02


def test_compute_thresholds_with_zero_correct_routings_returns_defaults():
    from core.kb_router_calibration import compute_thresholds
    from core.kb_router import (
        DEFAULT_DELTA_HIGH,
        DEFAULT_DELTA_LOW,
        DEFAULT_ABS_FLOOR,
    )

    incorrect = [_result("kb_b", "kb_a", 0.5, 0.05) for _ in range(25)]
    thresholds = compute_thresholds(incorrect)
    assert thresholds["delta_high"] == DEFAULT_DELTA_HIGH
    assert thresholds["delta_low"] == DEFAULT_DELTA_LOW
    assert thresholds["abs_floor"] == DEFAULT_ABS_FLOOR


def test_compute_thresholds_uses_incorrect_top1_for_abs_floor():
    from core.kb_router_calibration import compute_thresholds

    correct = [_result("kb_a", "kb_a", 0.6, 0.10 + i * 0.005) for i in range(25)]
    incorrect = [_result("kb_b", "kb_a", 0.30, 0.01) for _ in range(10)]
    thresholds = compute_thresholds(correct + incorrect)
    assert thresholds["abs_floor"] >= 0.20


# ---------- persistence ----------


def test_persist_thresholds_writes_app_config(tmp_path):
    from core.app_config import AppConfigManager
    from core.kb_router_calibration import persist_thresholds

    cfg = AppConfigManager(config_file=str(tmp_path / "app_config.json"))
    persist_thresholds(cfg, {"delta_high": 0.18, "delta_low": 0.06, "abs_floor": 0.32})

    reloaded = AppConfigManager(config_file=str(tmp_path / "app_config.json"))
    stored = reloaded.get_kb_router_thresholds()
    assert stored["delta_high"] == pytest.approx(0.18)
    assert stored["delta_low"] == pytest.approx(0.06)
    assert stored["abs_floor"] == pytest.approx(0.32)


def test_persist_thresholds_overwrites_previous(tmp_path):
    from core.app_config import AppConfigManager
    from core.kb_router_calibration import persist_thresholds

    cfg = AppConfigManager(config_file=str(tmp_path / "app_config.json"))
    persist_thresholds(cfg, {"delta_high": 0.18, "delta_low": 0.06, "abs_floor": 0.32})
    persist_thresholds(cfg, {"delta_high": 0.20, "delta_low": 0.08, "abs_floor": 0.35})

    stored = cfg.get_kb_router_thresholds()
    assert stored["delta_high"] == pytest.approx(0.20)
    assert stored["delta_low"] == pytest.approx(0.08)
    assert stored["abs_floor"] == pytest.approx(0.35)


def test_persist_thresholds_rejects_invalid_ordering(tmp_path):
    from core.app_config import AppConfigManager
    from core.kb_router_calibration import persist_thresholds

    cfg = AppConfigManager(config_file=str(tmp_path / "app_config.json"))
    ok = persist_thresholds(
        cfg, {"delta_high": 0.05, "delta_low": 0.10, "abs_floor": 0.30}
    )
    assert ok is False


# ---------- end-to-end calibration ----------


class _StubRouter:
    """Hash-routes by string-prefix match of kb_name in query (deterministic)."""

    def __init__(self, kbs):
        self._kbs = kbs
        self.delta_high = 0.15
        self.delta_low = 0.05
        self.abs_floor = 0.30

    def route(self, query):
        from core.kb_router import RoutingDecision, RoutingMode, CandidateScore

        ranked = []
        for kb in self._kbs:
            score = 0.7 if query.startswith(kb) else 0.4
            ranked.append(CandidateScore(kb, score))
        ranked.sort(key=lambda c: c.similarity, reverse=True)
        if len(ranked) > 1:
            margin = ranked[0].similarity - ranked[1].similarity
        else:
            margin = ranked[0].similarity
        return RoutingDecision(
            kb_name=ranked[0].kb_name,
            mode=RoutingMode.SILENT if margin >= 0.15 else RoutingMode.RERANK_TIEBREAK,
            confidence=ranked[0].similarity,
            top1_sim=ranked[0].similarity,
            margin=margin,
            top3_candidates=ranked[:3],
        )


def test_run_router_on_dataset_records_results():
    from core.kb_router_calibration import run_router_on_dataset

    router = _StubRouter(["kb_a", "kb_b"])
    dataset = [("kb_a-question", "kb_a"), ("kb_b-question", "kb_b")]
    results = run_router_on_dataset(router, dataset)
    assert len(results) == 2
    assert all(r["correct"] for r in results)
    assert all("margin" in r and "top1_sim" in r for r in results)


def test_calibration_e2e_with_synthetic_kbs(tmp_path):
    from core.app_config import AppConfigManager
    from core.kb_router_calibration import (
        collect_labeled_dataset,
        compute_thresholds,
        persist_thresholds,
        run_router_on_dataset,
    )

    descriptors = {f"kb_{i}": {
        "go_live": True,
        "sample_queries": [f"kb_{i}-q{j}" for j in range(10)],
    } for i in range(3)}
    mgr = _StubKBManager(descriptors)
    router = _StubRouter([f"kb_{i}" for i in range(3)])

    dataset = collect_labeled_dataset(mgr)
    assert len(dataset) == 30
    results = run_router_on_dataset(router, dataset)
    thresholds = compute_thresholds(results)

    cfg = AppConfigManager(config_file=str(tmp_path / "app_config.json"))
    ok = persist_thresholds(cfg, thresholds)
    assert ok is True
    stored = cfg.get_kb_router_thresholds()
    assert stored["delta_high"] >= stored["delta_low"]


# ---------- report generation ----------


def test_generate_report_writes_markdown(tmp_path):
    from core.kb_router_calibration import generate_report

    results = [_result("kb_a", "kb_a", 0.7, 0.2) for _ in range(5)] + \
              [_result("kb_b", "kb_a", 0.4, 0.05) for _ in range(2)]
    thresholds = {"delta_high": 0.18, "delta_low": 0.06, "abs_floor": 0.30}
    report_path = tmp_path / "kb-router-calibration.md"
    generate_report(results, thresholds, report_path)

    body = report_path.read_text(encoding="utf-8")
    assert "delta_high" in body
    assert "0.18" in body
    assert "kb_a" in body


def test_generate_report_includes_per_kb_accuracy(tmp_path):
    from core.kb_router_calibration import generate_report

    results = [_result("kb_a", "kb_a", 0.7, 0.2) for _ in range(8)] + \
              [_result("kb_b", "kb_a", 0.4, 0.05) for _ in range(2)]
    report_path = tmp_path / "report.md"
    generate_report(
        results,
        {"delta_high": 0.15, "delta_low": 0.05, "abs_floor": 0.30},
        report_path,
    )
    body = report_path.read_text(encoding="utf-8")
    assert "kb_a" in body
    assert "80" in body or "0.80" in body


def test_generate_report_includes_misclassified_examples(tmp_path):
    from core.kb_router_calibration import generate_report

    misclass = {**_result("kb_b", "kb_a", 0.4, 0.05), "query": "ambiguous-question"}
    results = [misclass]
    report_path = tmp_path / "report.md"
    generate_report(
        results,
        {"delta_high": 0.15, "delta_low": 0.05, "abs_floor": 0.30},
        report_path,
    )
    body = report_path.read_text(encoding="utf-8")
    assert "ambiguous-question" in body
