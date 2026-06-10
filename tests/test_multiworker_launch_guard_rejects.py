"""Launching with more than one worker must be rejected: per-process state (SSE
counter, conversation memory, KB router, embedding cache) desynchronises across
workers, so the guard must trip regardless of how the worker count is supplied."""
from __future__ import annotations

import sys
from unittest.mock import MagicMock

import pytest

sys.modules.setdefault("faiss", MagicMock())


def test_worker_count_above_one_rejected():
    from index_and_run import assert_supported_worker_count

    with pytest.raises(SystemExit):
        assert_supported_worker_count(2)


def test_worker_count_one_allowed():
    from index_and_run import assert_supported_worker_count

    # Must not raise for the supported single-worker configuration.
    assert_supported_worker_count(1)
