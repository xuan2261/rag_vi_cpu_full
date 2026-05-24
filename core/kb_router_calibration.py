"""KB router auto-calibration — Phase 8 of kb-auto-routing plan.

Run the embedding router across labeled sample_queries from go_live KBs and
turn the margin/top1 distribution into ``δ_high`` / ``δ_low`` / ``abs_floor``.
Falls back to hard-coded defaults when the dataset is too small (< 20 queries)
or when nothing routed correctly.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from core.kb_router import (
    DEFAULT_ABS_FLOOR,
    DEFAULT_DELTA_HIGH,
    DEFAULT_DELTA_LOW,
)

_MIN_DATASET_SIZE = 20
_DELTA_HIGH_CAP = 0.30
_DELTA_LOW_FLOOR = 0.02
_ABS_FLOOR_FLOOR = 0.10
_ABS_FLOOR_CAP = 0.50
_REPORT_MISCLASS_LIMIT = 10


def collect_labeled_dataset(kb_manager) -> List[Tuple[str, str]]:
    """Return ``[(query, kb_name)]`` from every go_live KB with sample_queries."""
    dataset: List[Tuple[str, str]] = []
    list_kbs = getattr(kb_manager, "list_kbs", None)
    if not callable(list_kbs):
        return dataset
    for kb_name in list_kbs():
        descriptor = kb_manager.get_descriptor(kb_name) or {}
        if not descriptor.get("go_live"):
            continue
        samples = descriptor.get("sample_queries") or []
        for query in samples:
            if not isinstance(query, str) or not query.strip():
                continue
            dataset.append((query, kb_name))
    return dataset


def run_router_on_dataset(router, dataset: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
    """Run ``router.route(query)`` for each (query, expected_kb) and collect outcomes."""
    results: List[Dict[str, Any]] = []
    for query, expected_kb in dataset:
        try:
            decision = router.route(query)
        except Exception:
            continue
        predicted = decision.kb_name
        results.append({
            "query": query,
            "expected_kb": expected_kb,
            "predicted_kb": predicted,
            "top1_sim": float(decision.top1_sim),
            "margin": float(decision.margin),
            "correct": predicted == expected_kb,
        })
    return results


def compute_thresholds(results: List[Dict[str, Any]]) -> Dict[str, float]:
    """Convert router-outcome distribution into routing thresholds."""
    defaults = {
        "delta_high": DEFAULT_DELTA_HIGH,
        "delta_low": DEFAULT_DELTA_LOW,
        "abs_floor": DEFAULT_ABS_FLOOR,
    }
    if len(results) < _MIN_DATASET_SIZE:
        return defaults
    correct_margins = [r["margin"] for r in results if r.get("correct")]
    if not correct_margins:
        return defaults

    delta_high = float(np.percentile(correct_margins, 80))
    delta_low = float(np.percentile(correct_margins, 20))
    delta_high = min(delta_high, _DELTA_HIGH_CAP)
    delta_low = max(delta_low, _DELTA_LOW_FLOOR)
    if delta_low >= delta_high:
        delta_low = max(_DELTA_LOW_FLOOR, delta_high - 0.02)

    incorrect_top1 = [r["top1_sim"] for r in results if not r.get("correct")]
    if incorrect_top1:
        mean = float(np.mean(incorrect_top1))
        std = float(np.std(incorrect_top1))
        abs_floor = mean - 2 * std
        abs_floor = max(_ABS_FLOOR_FLOOR, min(_ABS_FLOOR_CAP, abs_floor))
    else:
        abs_floor = DEFAULT_ABS_FLOOR

    return {
        "delta_high": round(delta_high, 4),
        "delta_low": round(delta_low, 4),
        "abs_floor": round(abs_floor, 4),
    }


def _per_kb_accuracy(results: List[Dict[str, Any]]) -> Dict[str, Tuple[int, int, float]]:
    counts: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    for r in results:
        counts[r["expected_kb"]][1] += 1
        if r.get("correct"):
            counts[r["expected_kb"]][0] += 1
    out: Dict[str, Tuple[int, int, float]] = {}
    for kb, (correct, total) in counts.items():
        acc = (correct / total) if total else 0.0
        out[kb] = (correct, total, acc)
    return out


def generate_report(
    results: List[Dict[str, Any]],
    thresholds: Dict[str, float],
    report_path: Path,
) -> Path:
    """Emit a markdown calibration report at ``report_path``."""
    report_path = Path(report_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    lines.append("# KB Router Calibration Report")
    lines.append("")
    lines.append("## Computed Thresholds")
    lines.append("")
    for key in ("delta_high", "delta_low", "abs_floor"):
        val = thresholds.get(key, 0.0)
        lines.append(f"- **{key}**: `{val:.4f}`")
    lines.append("")

    accuracy = _per_kb_accuracy(results)
    lines.append("## Per-KB Accuracy")
    lines.append("")
    lines.append("| KB | Correct | Total | Accuracy |")
    lines.append("|----|---------|-------|----------|")
    for kb in sorted(accuracy):
        correct, total, acc = accuracy[kb]
        lines.append(f"| {kb} | {correct} | {total} | {acc * 100:.0f}% ({acc:.2f}) |")
    lines.append("")

    misclass = [r for r in results if not r.get("correct")][:_REPORT_MISCLASS_LIMIT]
    lines.append("## Misclassified Examples")
    lines.append("")
    if not misclass:
        lines.append("_None — every routed query landed on its expected KB._")
    else:
        lines.append("| Query | Expected | Predicted | top1_sim | margin |")
        lines.append("|-------|----------|-----------|----------|--------|")
        for r in misclass:
            q = r.get("query", "_(unrecorded)_")
            lines.append(
                f"| {q} | {r['expected_kb']} | {r.get('predicted_kb','—')} | "
                f"{r.get('top1_sim',0):.3f} | {r.get('margin',0):.3f} |"
            )
    lines.append("")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


import random
import math

def split_train_holdout(
    results: List[Dict[str, Any]],
    *,
    train_ratio: float = 0.8,
    seed: int = 0,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Deterministically split results into training (fit) and hold-out (validation) sets."""
    # Deterministic sort first to ensure order is independent of source generation order
    sorted_results = sorted(results, key=lambda r: (r.get("expected_kb", ""), r.get("query", "")))
    
    # Shuffle deterministically
    rng = random.Random(seed)
    rng.shuffle(sorted_results)
    
    split_idx = int(len(sorted_results) * train_ratio)
    train_set = sorted_results[:split_idx]
    holdout_set = sorted_results[split_idx:]
    return train_set, holdout_set


def _wilson_lower_bound(correct: int, total: int, z: float = 1.96) -> float:
    """Calculate the Wilson score interval lower bound for binomial proportion."""
    if total == 0:
        return 0.0
    p = correct / total
    denominator = 1 + (z ** 2) / total
    center = p + (z ** 2) / (2 * total)
    spread = z * math.sqrt((p * (1 - p)) / total + (z ** 2) / (4 * (total ** 2)))
    return (center - spread) / denominator


def compute_thresholds_with_holdout(
    results: List[Dict[str, Any]],
    *,
    train_ratio: float = 0.8,
    seed: int = 0,
) -> Dict[str, Any]:
    """Calibrate thresholds with train/holdout split, Wilson lower bound gating, and detailed report."""
    # 1. Filter out cold-start KBs with < 5 samples
    kb_counts = defaultdict(int)
    for r in results:
        kb_counts[r.get("expected_kb")] += 1
        
    valid_kbs = {kb for kb, count in kb_counts.items() if count >= 5}
    filtered_results = [r for r in results if r.get("expected_kb") in valid_kbs]
    dropped_count = len(results) - len(filtered_results)
    
    defaults = {
        "delta_high": DEFAULT_DELTA_HIGH,
        "delta_low": DEFAULT_DELTA_LOW,
        "abs_floor": DEFAULT_ABS_FLOOR,
    }
    
    # Pre-calculate baseline accuracy on filtered results using default thresholds
    baseline_correct = sum(1 for r in filtered_results if r.get("correct"))
    baseline_acc = (baseline_correct / len(filtered_results)) if filtered_results else 0.0
    
    report = {
        "thresholds": defaults,
        "train_size": 0,
        "holdout_size": 0,
        "train_accuracy": 0.0,
        "holdout_accuracy": 0.0,
        "holdout_lower_bound": 0.0,
        "baseline_accuracy": baseline_acc,
        "per_kb_accuracy": {},
        "correct_margin_quantiles": {"p25": 0.0, "p50": 0.0, "p75": 0.0},
        "incorrect_top1_quantiles": {"p25": 0.0, "p50": 0.0, "p75": 0.0},
        "dropped_samples_count": dropped_count,
        "accept": False,
        "reject_reason": None,
    }
    
    # 2. Check dataset floor of 80 samples
    if len(filtered_results) < 80:
        report["reject_reason"] = f"Insufficient data: active dataset size {len(filtered_results)} is below the floor of 80 samples."
        return report
        
    # 3. Deterministic split
    train_set, holdout_set = split_train_holdout(filtered_results, train_ratio=train_ratio, seed=seed)
    report["train_size"] = len(train_set)
    report["holdout_size"] = len(holdout_set)
    
    # 4. Compute thresholds from train_set
    thresholds = compute_thresholds(train_set)
    report["thresholds"] = thresholds
    
    # 5. Evaluate accuracies
    # Train accuracy
    train_correct = sum(1 for r in train_set if r.get("correct"))
    report["train_accuracy"] = train_correct / len(train_set) if train_set else 0.0
    
    # Holdout accuracy (correct under new thresholds)
    # A prediction is correct if original is correct and it is not disambiguated by new abs_floor
    holdout_correct = sum(1 for r in holdout_set if r.get("correct") and r.get("top1_sim", 0.0) >= thresholds["abs_floor"])
    holdout_acc = holdout_correct / len(holdout_set) if holdout_set else 0.0
    report["holdout_accuracy"] = holdout_acc
    
    # Wilson lower bound
    holdout_lower = _wilson_lower_bound(holdout_correct, len(holdout_set))
    report["holdout_lower_bound"] = holdout_lower
    
    # 6. Quantiles and report details
    correct_margins = [r["margin"] for r in filtered_results if r.get("correct")]
    if correct_margins:
        report["correct_margin_quantiles"] = {
            "p25": float(np.percentile(correct_margins, 25)),
            "p50": float(np.percentile(correct_margins, 50)),
            "p75": float(np.percentile(correct_margins, 75)),
        }
        
    incorrect_top1s = [r["top1_sim"] for r in filtered_results if not r.get("correct")]
    if incorrect_top1s:
        report["incorrect_top1_quantiles"] = {
            "p25": float(np.percentile(incorrect_top1s, 25)),
            "p50": float(np.percentile(incorrect_top1s, 50)),
            "p75": float(np.percentile(incorrect_top1s, 75)),
        }
        
    # Per-KB accuracy calculation
    counts = defaultdict(lambda: [0, 0])
    for r in filtered_results:
        counts[r["expected_kb"]][1] += 1
        if r.get("correct"):
            counts[r["expected_kb"]][0] += 1
    for kb, (correct, total) in counts.items():
        acc = (correct / total) if total else 0.0
        report["per_kb_accuracy"][kb] = (correct, total, acc)
        
    # 7. Gating accept decision
    # Accept only when Wilson lower bound is >= baseline_accuracy * 0.95
    gate_limit = baseline_acc * 0.95
    if holdout_lower >= gate_limit:
        report["accept"] = True
    else:
        report["accept"] = False
        report["reject_reason"] = (
            f"Holdout accuracy Wilson lower bound {holdout_lower:.4f} "
            f"is below the baseline accuracy gate limit {gate_limit:.4f}."
        )
        
    return report


def persist_thresholds(
    config_manager,
    thresholds: Dict[str, float],
    *,
    accept: bool = True,
) -> bool:
    """Atomically persist thresholds via ``AppConfigManager``; reject invalid order or if accept is False."""
    if not accept:
        return False
    return bool(config_manager.update_kb_router_thresholds(**thresholds))


__all__ = [
    "collect_labeled_dataset",
    "compute_thresholds",
    "generate_report",
    "persist_thresholds",
    "run_router_on_dataset",
    "split_train_holdout",
    "compute_thresholds_with_holdout",
]
