"""Phase 07 M13 (+ red-team F6) — the 1-candidate routing branch must apply
abs_floor so a meaningless query doesn't auto-route confidently, WHILE keeping
single-go-live-KB installs answerable (route to the sole KB; downstream
"không tìm thấy" handles off-topic relevance).
"""
from __future__ import annotations

import pytest

from core.kb_router import CandidateScore, KBRouter, RoutingMode, DEFAULT_ABS_FLOOR


class _FakeManager:
    def __init__(self):
        self.descriptors = {}
        self.infos = {}

    def list_kbs(self):
        return []

    def get_descriptor(self, kb_name):
        return None

    def get_kb_info(self, kb_name):
        return None


def _router():
    return KBRouter(embedding=object(), kb_manager=_FakeManager())


class TestSingleCandidateFloor:
    def test_relevant_single_candidate_still_routes(self):
        # >= abs_floor → SILENT route (no regression, regardless of KB count).
        r = _router()
        d = r._decide([CandidateScore("only", DEFAULT_ABS_FLOOR + 0.1)], live_kb_count=1)
        assert d.mode == RoutingMode.SILENT
        assert d.kb_name == "only"

    def test_below_floor_single_kb_still_answerable(self):
        # 1 candidate < floor, exactly one go-live KB → still routes to the
        # sole KB (NOT a disambiguate dead-end).
        r = _router()
        d = r._decide([CandidateScore("only", DEFAULT_ABS_FLOOR - 0.1)], live_kb_count=1)
        assert d.mode == RoutingMode.SILENT
        assert d.kb_name == "only"

    def test_below_floor_multi_kb_not_silent(self):
        # 1 candidate survived filtering but < floor while MULTIPLE go-live KBs
        # exist → must NOT confidently SILENT-route.
        r = _router()
        d = r._decide([CandidateScore("only", DEFAULT_ABS_FLOOR - 0.1)], live_kb_count=3)
        assert d.mode != RoutingMode.SILENT

    def test_below_floor_default_count_stays_answerable(self):
        # Backward compat: callers not passing live_kb_count (degenerate unit
        # tests) keep the prior answerable behavior.
        r = _router()
        d = r._decide([CandidateScore("only", DEFAULT_ABS_FLOOR - 0.1)])
        assert d.mode == RoutingMode.SILENT
