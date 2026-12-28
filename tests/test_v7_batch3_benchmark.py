from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import benchmark_v7


def test_benchmark_v7_offline_formula_writes_reports(tmp_path: Path, capsys) -> None:
    rc = benchmark_v7.main(
        [
            "--mode",
            "offline-bm25s",
            "--tag",
            "formula",
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0

    stdout = capsys.readouterr().out
    assert "| Profile |" in stdout
    assert "bm25s_only" in stdout
    assert "bm25s_parent_child" in stdout
    assert "hybrid_fast_path" in stdout

    json_files = sorted(tmp_path.glob("v7-benchmark-*.json"))
    md_files = sorted(tmp_path.glob("v7-benchmark-*.md"))
    assert len(json_files) == 1
    assert len(md_files) == 1

    payload = json.loads(json_files[0].read_text(encoding="utf-8"))
    assert payload["mode"] == "offline-bm25s"
    assert payload["cases_count"] >= 1
    assert "profiles" in payload
    for prof_name in ("bm25s_only", "bm25s_parent_child", "hybrid_fast_path"):
        assert prof_name in payload["profiles"]
        prof = payload["profiles"][prof_name]
        assert "summary" in prof
        assert "telemetry" in prof
        assert "cases" in prof
        assert "mrr" in prof["summary"]
        assert "article_hit" in prof["summary"]
        assert "latency_p50_ms" in prof["telemetry"]
        assert "latency_p95_ms" in prof["telemetry"]
        assert "rss_peak_mb" in prof["telemetry"]
        assert "reranker_skip_rate" in prof["telemetry"]
        assert "parent_expanded_cases" in prof["telemetry"]

    md_text = md_files[0].read_text(encoding="utf-8")
    assert "v7 Benchmark Report" in md_text
    assert "hybrid_fast_path" in md_text


def test_benchmark_v7_no_write_creates_no_files(tmp_path: Path, capsys) -> None:
    rc = benchmark_v7.main(
        [
            "--mode",
            "offline-bm25s",
            "--tag",
            "formula",
            "--output-dir",
            str(tmp_path),
            "--no-write",
        ]
    )
    assert rc == 0
    assert list(tmp_path.iterdir()) == []
    stdout = capsys.readouterr().out
    assert "bm25s_only" in stdout
    assert "Wrote:" not in stdout


def test_start_v7_zero_torch_ps1_contract() -> None:
    ps1_path = ROOT / "scripts" / "start_v7_zero_torch.ps1"
    assert ps1_path.exists()
    content = ps1_path.read_text(encoding="utf-8")

    required_tokens = [
        "--no-chat-input-special",
        "--parallel",
        "--cache-ram",
        "-ctk q8_0",
        "LLM_BACKEND",
        "EMBEDDING_BACKEND",
        "RERANKER_BACKEND",
        "PARENT_CHILD_EXPANSION_ENABLED",
        "ADAPTIVE_FAST_PATH_ENABLED",
    ]
    for token in required_tokens:
        assert token in content, f"Missing required token in PS1 launcher: {token}"
    assert "mlock" not in content, "llama.cpp 1.x exits on --mlock/--no-mlock"
