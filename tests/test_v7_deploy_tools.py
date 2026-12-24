"""Contract checks for Windows 8 GB RAM V7.1 deployment docs and verifier script."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPLOY_DOC = REPO_ROOT / "docs" / "DEPLOY_WINDOWS_8GB_V7.md"
VERIFY_PS1 = REPO_ROOT / "scripts" / "verify_v7_deploy.ps1"


def test_windows_deploy_checklist_covers_v71_requirements():
    assert DEPLOY_DOC.is_file(), "docs/DEPLOY_WINDOWS_8GB_V7.md missing"
    text = DEPLOY_DOC.read_text(encoding="utf-8")
    assert "\x00" not in text
    required = [
        "requirements-zero-torch.txt",
        "Qwen3.5-2B",
        "llama-server.exe",
        "--no-chat-input-special",
        ".bm25s",
        "ALLOW_LEGACY_BM25_PICKLE=0",
        "benchmark_v7.py --mode full",
        "verify_v7_deploy.ps1",
        "start_v7_zero_torch.ps1",
        "CONTEXTUAL_INDEXING_ENABLED=true",
        "ORT_DISABLE_MEM_ARENA=1",
    ]
    missing = [token for token in required if token not in text]
    assert not missing, f"Checklist missing tokens: {missing}"


def test_verify_v7_deploy_ps1_contract_and_balanced_delimiters():
    assert VERIFY_PS1.is_file(), "scripts/verify_v7_deploy.ps1 missing"
    text = VERIFY_PS1.read_text(encoding="utf-8")
    assert "\x00" not in text
    assert text.count("{") == text.count("}"), "Unbalanced curly braces in verify_v7_deploy.ps1"
    assert text.count("(") == text.count(")"), "Unbalanced parentheses in verify_v7_deploy.ps1"
    required = [
        "torch",
        "has_onnx_model",
        "--no-chat-input-special",
        "build_index_for_kb",
        "bm25s_dir_for",
        "meta.json",
        "benchmark_v7.py",
        "--mode full",
        "/api/v1/health/ready",
        "ALLOW_LEGACY_BM25_PICKLE",
        "X-Content-Type-Options",
    ]
    missing = [token for token in required if token not in text]
    assert not missing, f"verify_v7_deploy.ps1 missing tokens: {missing}"
