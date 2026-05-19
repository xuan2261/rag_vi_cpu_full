"""Phase 04 — module size guard.

Each Python module under core/ and routes/ must be ≤ 250 LOC unless
listed in tests/_data/module_size_exemptions.txt. Each Phase 04 PR
removes one line from the exemptions file as the corresponding module
gets split. Empty exemptions file = Phase 04 done.

Threshold rationale (from plan): 250 LOC = 3× working LLM context window
for one-shot reads, leaves headroom for surrounding context.
"""

from __future__ import annotations

from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
EXEMPTIONS_FILE = REPO_ROOT / "tests" / "_data" / "module_size_exemptions.txt"
THRESHOLD_LOC = 250

SCAN_DIRS = ("core", "routes")
EXCLUDE_DIRS = ("__pycache__", "tests")


def _load_exemptions() -> set[str]:
    if not EXEMPTIONS_FILE.exists():
        return set()
    out: set[str] = set()
    for line in EXEMPTIONS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Strip inline comment like "core/foo.py        # ..."
        path = line.split("#", 1)[0].strip()
        if path:
            out.add(path.replace("\\", "/"))
    return out


def _count_loc(path: Path) -> int:
    """Count non-blank, non-comment lines (Python LOC)."""
    n = 0
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        n += 1
    return n


def _scan_modules() -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for d in SCAN_DIRS:
        root = REPO_ROOT / d
        if not root.exists():
            continue
        for py in root.rglob("*.py"):
            if any(part in EXCLUDE_DIRS for part in py.parts):
                continue
            rel = py.relative_to(REPO_ROOT).as_posix()
            out.append((rel, _count_loc(py)))
    return out


def test_no_oversized_unexempted_modules():
    exempt = _load_exemptions()
    violations = []
    for rel, loc in _scan_modules():
        if loc <= THRESHOLD_LOC:
            continue
        if rel in exempt:
            continue
        violations.append(f"{rel}: {loc} LOC > {THRESHOLD_LOC}")
    assert not violations, (
        "Modules exceed size threshold and aren't on the exemption allowlist:\n  "
        + "\n  ".join(violations)
        + f"\n\nFix: split the module, OR add to {EXEMPTIONS_FILE.relative_to(REPO_ROOT).as_posix()}"
    )


def test_exemptions_file_entries_actually_exist():
    """Stale exemption entries pointing at non-existent files mask real
    violations — every entry must resolve to a real Python file."""
    missing = []
    for rel in _load_exemptions():
        if not (REPO_ROOT / rel).exists():
            missing.append(rel)
    assert not missing, (
        "Exemption file lists paths that no longer exist (stale entries):\n  "
        + "\n  ".join(missing)
    )


def test_exempted_modules_actually_oversized():
    """An exemption is wasted if the module is now under threshold —
    means a previous split already brought it down. Remove it from the file."""
    stale = []
    for rel in _load_exemptions():
        p = REPO_ROOT / rel
        if not p.exists():
            continue
        loc = _count_loc(p)
        if loc <= THRESHOLD_LOC:
            stale.append(f"{rel} = {loc} LOC (≤ {THRESHOLD_LOC} — exemption no longer needed)")
    assert not stale, (
        "Exempted modules are now under threshold — remove these lines from "
        f"{EXEMPTIONS_FILE.name}:\n  " + "\n  ".join(stale)
    )
