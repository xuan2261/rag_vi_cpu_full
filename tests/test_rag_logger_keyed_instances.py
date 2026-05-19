"""Phase 03 Cycle 8 — RAG logger keyed instances.

Multiple RAGLogger instances (e.g. one per worker) must not clear each
other's handlers when constructed. The previous module-level
``logging.getLogger("RAG")`` plus ``logger.handlers.clear()`` in __init__
created a global side-effect: instantiating logger N silently disabled
all output from logger N-1.

Contract: instantiating two RAGLogger objects keeps both functional.
"""

from __future__ import annotations

import logging

import pytest


class TestKeyedLoggerInstances:
    def test_second_instance_does_not_clear_first_handlers(self, tmp_path):
        from core.rag_logger import RAGLogger

        log_a = tmp_path / "a.log"
        log_b = tmp_path / "b.log"

        rl_a = RAGLogger.__new__(RAGLogger)
        rl_a._init_keyed(log_file=str(log_a), instance_key="worker_a")

        rl_b = RAGLogger.__new__(RAGLogger)
        rl_b._init_keyed(log_file=str(log_b), instance_key="worker_b")

        # Both logger objects must still have at least one handler attached.
        assert rl_a.logger.handlers, (
            "second RAGLogger instance cleared the first instance's handlers"
        )
        assert rl_b.logger.handlers

        # Logger names should be distinct so they don't share handler lists.
        assert rl_a.logger.name != rl_b.logger.name, (
            "keyed instances must use distinct underlying logger names"
        )

    def test_keyed_logger_init_helper_exists(self):
        from core.rag_logger import RAGLogger

        assert hasattr(RAGLogger, "_init_keyed"), (
            "RAGLogger must expose _init_keyed(log_file, instance_key) for "
            "per-worker isolation"
        )
