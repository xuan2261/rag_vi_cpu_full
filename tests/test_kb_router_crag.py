"""Phase 7 — CRAG-style post-validation tests."""

from __future__ import annotations

from core.kb_router import (
    CandidateScore,
    KBRouter,
    RoutingDecision,
    RoutingMode,
    ValidationResult,
)


class _FakeEmbedding:
    def encode(self, _text, **_kwargs):
        return [1.0, 0.0]


class _FakeManager:
    def __init__(self, descriptors=None):
        self.descriptors = descriptors or {}

    def list_kbs(self):
        return list(self.descriptors)

    def get_descriptor(self, kb_name):
        return self.descriptors.get(kb_name)

    def get_kb_info(self, _kb_name):
        return None


def _decision(margin: float, top1: float = 0.5, top2_sim: float = 0.45,
              mode: RoutingMode = RoutingMode.RERANK_TIEBREAK) -> RoutingDecision:
    return RoutingDecision(
        kb_name="kb_a", mode=mode, confidence=top1,
        top1_sim=top1, margin=margin,
        top3_candidates=[
            CandidateScore("kb_a", top1),
            CandidateScore("kb_b", top2_sim),
        ],
    )


def _router(**kwargs) -> KBRouter:
    return KBRouter(_FakeEmbedding(), _FakeManager(**kwargs))


def test_validate_retrieval_no_retry_when_high_rerank_score():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.9}], _decision(margin=0.02)
    )
    assert isinstance(result, ValidationResult)
    assert result.should_retry is False
    assert result.retry_kb is None
    assert result.confidence_signal == 0.9


def test_validate_retrieval_no_retry_when_high_routing_margin():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.05}], _decision(margin=0.20)
    )
    assert result.should_retry is False


def test_validate_retrieval_triggers_retry_when_both_low():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}], _decision(margin=0.02)
    )
    assert result.should_retry is True
    assert result.retry_kb == "kb_b"


def test_validate_retrieval_picks_top2_kb_as_retry_target():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}], _decision(margin=0.02, top1=0.6, top2_sim=0.55)
    )
    assert result.retry_kb == "kb_b"


def test_validate_retrieval_no_retry_when_top2_below_abs_floor():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}], _decision(margin=0.02, top1=0.4, top2_sim=0.20)
    )
    assert result.should_retry is False


def test_validate_retrieval_no_retry_when_already_retried():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}],
        _decision(margin=0.02),
        already_retried=True,
    )
    assert result.should_retry is False


def test_validate_retrieval_no_retry_when_disambiguate_mode():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}],
        _decision(margin=0.02, mode=RoutingMode.DISAMBIGUATE),
    )
    assert result.should_retry is False


def test_validate_retrieval_no_retry_when_session_locked():
    result = _router().validate_retrieval(
        [{"rerank_score": 0.10}],
        _decision(margin=0.02),
        locked=True,
    )
    assert result.should_retry is False


def test_validate_retrieval_no_retry_when_top2_kb_not_go_live():
    mgr = _FakeManager(
        descriptors={"kb_a": {"go_live": True}, "kb_b": {"go_live": False}}
    )
    router = KBRouter(_FakeEmbedding(), mgr)
    result = router.validate_retrieval(
        [{"rerank_score": 0.10}], _decision(margin=0.02)
    )
    assert result.should_retry is False


def test_validate_retrieval_no_retry_when_no_top2_candidate():
    decision = RoutingDecision(
        kb_name="kb_a", mode=RoutingMode.SILENT, confidence=0.5,
        top1_sim=0.5, margin=0.5,
        top3_candidates=[CandidateScore("kb_a", 0.5)],
    )
    result = _router().validate_retrieval([{"rerank_score": 0.10}], decision)
    assert result.should_retry is False


def test_validate_retrieval_handles_empty_chunks():
    result = _router().validate_retrieval([], _decision(margin=0.02))
    assert result.should_retry is True
    assert result.confidence_signal == 0.0
