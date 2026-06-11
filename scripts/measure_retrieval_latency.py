"""Measure /ask retrieval latency (p50/p95) grouped by retrieval branch.

The production answer path records ``retrieval_time``/``generation_time`` and
exposes ``retrieval_retry``/``query_expansion`` metadata per response. This
script fires the golden questions at a RUNNING ``/ask`` server (real model +
index) and reports p50/p95 split by branch:

  - standard   : no retry attempted
  - retry      : retrieval_retry.attempted is true, expansion not used
  - expansion  : query_expansion.used is true

Latency is only meaningful against the real BGE embedding/reranker + LLM, so
this script intentionally talks to a live server rather than the deterministic
test harness. It does NOT fabricate numbers: if no server is reachable it exits
non-zero and writes nothing. Phase 5 (latency reduction) consumes this report.

Usage:
  python scripts/measure_retrieval_latency.py --endpoint http://127.0.0.1:8000 \
      --output-dir plans/reports
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG = ROOT / "tests" / "_golden" / "rag_accuracy" / "catalog.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Measure /ask retrieval latency p50/p95 by branch")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--endpoint", default="http://127.0.0.1:8000")
    parser.add_argument("--output-dir", default="plans/reports")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--repeat", type=int, default=1, help="repeat each query N times")
    return parser


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 4)
    rank = (pct / 100) * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 4)


def _branch(data: dict) -> str:
    expansion = data.get("query_expansion", {}) or {}
    retry = data.get("retrieval_retry", {}) or {}
    if expansion.get("used"):
        return "expansion"
    if retry.get("attempted"):
        return "retry"
    return "standard"


def _ask(endpoint: str, question: str, kb: str, timeout: int) -> dict:
    payload = json.dumps(
        {"question": question, "kb": kb, "top_k": 5, "use_hybrid": True,
         "use_reranker": True, "force_vietnamese": True},
        ensure_ascii=False,
    ).encode("utf-8")
    req = request.Request(
        f"{endpoint.rstrip('/')}/ask", data=payload,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))

    samples: dict[str, dict[str, list[float]]] = {}
    errors = 0
    for _ in range(max(1, args.repeat)):
        for case in catalog:
            try:
                data = _ask(args.endpoint, case["question"], case["kb"], args.timeout)
            except (error.URLError, TimeoutError, OSError) as exc:
                errors += 1
                if errors == 1:
                    print(f"Cannot reach {args.endpoint}/ask: {exc}", file=sys.stderr)
                    print("Latency needs a running server with real models — nothing written.",
                          file=sys.stderr)
                    return 2
                continue
            branch = _branch(data)
            bucket = samples.setdefault(branch, {"retrieval": [], "generation": [], "total": []})
            bucket["retrieval"].append(float(data.get("retrieval_time", 0) or 0))
            bucket["generation"].append(float(data.get("generation_time", 0) or 0))
            bucket["total"].append(float(data.get("total_time", 0) or 0))

    report = _render(samples)
    timestamp = datetime.now().strftime("%y%m%d-%H%M%S")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"retrieval-latency-baseline-{timestamp}.md"
    md_path.write_text(report, encoding="utf-8")
    print(md_path)
    return 0


def _render(samples: dict[str, dict[str, list[float]]]) -> str:
    lines = ["# Retrieval Latency Baseline (p50/p95 by branch)", ""]
    if not samples:
        lines.append("No samples collected.")
        return "\n".join(lines) + "\n"
    lines.append("| branch | n | phase | p50 (s) | p95 (s) | mean (s) |")
    lines.append("|---|---|---|---|---|---|")
    for branch in ("standard", "retry", "expansion"):
        bucket = samples.get(branch)
        if not bucket:
            continue
        n = len(bucket["total"])
        for phase in ("retrieval", "generation", "total"):
            vals = bucket[phase]
            lines.append(
                f"| {branch} | {n} | {phase} | {_percentile(vals, 50)} | "
                f"{_percentile(vals, 95)} | {round(statistics.fmean(vals), 4) if vals else 0.0} |"
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
