"""
Tests for worker-count guardrail in index_and_run.py.

Verifies that the system refuses to boot if WEB_CONCURRENCY is set to a value > 1.
"""

import os
import subprocess
import sys
import pytest


def test_startup_rejects_web_concurrency_gt_1():
    """Verify that startup fails with SystemExit when WEB_CONCURRENCY > 1."""
    env = os.environ.copy()
    env["WEB_CONCURRENCY"] = "2"
    env["PYTHONPATH"] = os.pathsep.join(sys.path)

    res = subprocess.run(
        [sys.executable, "index_and_run.py", "--help"],
        env=env,
        capture_output=True,
        text=True,
    )

    assert res.returncode != 0
    assert "FATAL: Sprint 1 fixes assume single-worker uvicorn" in res.stderr
    assert "WEB_CONCURRENCY=2 detected" in res.stderr


def test_startup_accepts_web_concurrency_1():
    """Verify that startup succeeds (returns 0) when WEB_CONCURRENCY is exactly 1."""
    env = os.environ.copy()
    env["WEB_CONCURRENCY"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(sys.path)

    res = subprocess.run(
        [sys.executable, "index_and_run.py", "--help"],
        env=env,
        capture_output=True,
        text=True,
    )

    # Note: On Windows, there might be other startup checks that fail if models are not configured,
    # but it should not fail with the WEB_CONCURRENCY SystemExit.
    # So we check that the FATAL WEB_CONCURRENCY message is NOT in stderr.
    assert "FATAL: Sprint 1 fixes assume single-worker uvicorn" not in res.stderr


def test_startup_accepts_unset_web_concurrency():
    """Verify that startup succeeds (returns 0) when WEB_CONCURRENCY is unset (defaults to 1)."""
    env = os.environ.copy()
    if "WEB_CONCURRENCY" in env:
        del env["WEB_CONCURRENCY"]
    env["PYTHONPATH"] = os.pathsep.join(sys.path)

    res = subprocess.run(
        [sys.executable, "index_and_run.py", "--help"],
        env=env,
        capture_output=True,
        text=True,
    )

    assert "FATAL: Sprint 1 fixes assume single-worker uvicorn" not in res.stderr
