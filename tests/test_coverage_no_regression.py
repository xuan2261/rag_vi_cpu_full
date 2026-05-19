"""Phase 04 - branch coverage no-regression gate (C1-refac).

Compares current branch coverage against the Phase 00 baseline at
tests/_data/branch_coverage_baseline.json. If the baseline is empty
(captured_at is null) the test is INFORMATIONAL only — it never fails.

Once a real baseline is captured (`captured_at` set), this test enforces
that branch coverage for each measured file does NOT drop after the
Phase 04 refactor lands. New files inherit baseline 0%.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


BASELINE_PATH = Path(__file__).resolve().parents[1] / "tests" / "_data" / "branch_coverage_baseline.json"


def test_baseline_file_exists():
    """Phase 00 ships the placeholder; the file must always be present so
    Phase 04 PRs have a target to write into."""
    assert BASELINE_PATH.exists(), (
        f"missing {BASELINE_PATH.relative_to(BASELINE_PATH.parents[2])} — "
        "Phase 00 setup incomplete"
    )


def test_baseline_schema():
    data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert "captured_at" in data
    assert "files" in data
    assert isinstance(data["files"], dict)


def test_baseline_or_skip_branch_coverage():
    """When baseline is populated AND a current coverage report exists,
    enforce no-regression. Otherwise skip (informational stage)."""
    data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    if not data.get("captured_at"):
        pytest.skip(
            "branch coverage baseline not yet captured — informational stage. "
            "Capture via `pytest --cov=core --cov=routes --cov-branch "
            "--cov-report=json:tests/_data/branch_coverage_baseline.json`"
        )

    current_path = Path(__file__).resolve().parents[1] / "coverage.json"
    if not current_path.exists():
        pytest.skip(
            "no coverage.json in repo root — run `pytest --cov ... "
            "--cov-report=json:coverage.json` first"
        )

    current = json.loads(current_path.read_text(encoding="utf-8"))
    baseline_files = data["files"]
    current_files = current.get("files", {})
    regressions = []
    for fpath, b in baseline_files.items():
        baseline_pct = b.get("summary", {}).get("percent_covered", 0)
        current_pct = (
            current_files.get(fpath, {}).get("summary", {}).get("percent_covered", 0)
        )
        if current_pct + 0.5 < baseline_pct:  # 0.5pp tolerance
            regressions.append(
                f"{fpath}: {baseline_pct:.1f}% -> {current_pct:.1f}%"
            )
    assert not regressions, (
        "branch coverage regressed below baseline:\n  " + "\n  ".join(regressions)
    )
