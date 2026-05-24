from __future__ import annotations

import logging
import pytest
from unittest.mock import Mock, patch
from core.kb_router_tiebreak import resolve_tiebreak, pick_rerank_winner
from core.kb_router import RoutingDecision, RoutingMode, CandidateScore
from core.kb_resolver import resolve_kb, ResolverDecision
from routes.ask_routing import maybe_resolve_auto_kb
from core.routing_events import get_routing_events, clear_routing_events

# ----------------- core/kb_router_tiebreak.py tests -----------------

def test_resolve_tiebreak_returns_none_when_reranker_missing():
    def search_fn(query, kb_name, top_k):
        return [{"text": f"{kb_name} doc", "score": 0.8, "meta": {"source": kb_name, "order": 1}}]

    winner = resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, None)
    assert winner is None

def test_resolve_tiebreak_returns_none_when_merged_empty():
    def search_fn(query, kb_name, top_k):
        return []

    def rerank_fn(query, passages, top_k):
        return passages[:top_k]

    winner = resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, rerank_fn)
    assert winner is None

def test_resolve_tiebreak_returns_none_when_rerank_raises():
    def search_fn(query, kb_name, top_k):
        return [{"text": f"{kb_name} doc", "score": 0.8, "meta": {"source": kb_name, "order": 1}}]

    def rerank_fn(query, passages, top_k):
        raise RuntimeError("rerank error")

    winner = resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, rerank_fn)
    assert winner is None

def test_pick_rerank_winner_returns_none_on_unscored_ranked_output():
    def rerank_fn(query, passages, top_k):
        return [{"text": "doc", "_source_kb": "kb_a", "rerank_score": None}]

    passages = [{"text": "doc", "_source_kb": "kb_a", "meta": {"_source_kb": "kb_a"}}]
    winner = pick_rerank_winner("q", passages, rerank_fn, ["kb_a", "kb_b"])
    assert winner is None

def test_pick_rerank_winner_no_kb_order_fallback():
    def rerank_fn(query, passages, top_k):
        return []

    passages = [{"text": "doc", "_source_kb": "kb_a", "meta": {"_source_kb": "kb_a"}}]
    winner = pick_rerank_winner("q", passages, rerank_fn, ["kb_a", "kb_b"])
    assert winner is None

def test_resolve_tiebreak_returns_winner_on_happy_path():
    # Happy-path: reranker returns structured output with different scores
    def search_fn(query, kb_name, top_k):
        return [{"text": f"{kb_name} doc", "score": 0.8, "meta": {"source": kb_name, "order": 1}}]

    def rerank_fn(query, passages, top_k):
        # assign higher score to kb_b
        res = []
        for p in passages:
            copy = dict(p)
            copy["rerank_score"] = 0.9 if p["_source_kb"] == "kb_b" else 0.5
            res.append(copy)
        return sorted(res, key=lambda x: x["rerank_score"], reverse=True)

    winner = resolve_tiebreak("q", ["kb_a", "kb_b"], search_fn, rerank_fn)
    assert winner == "kb_b"

def test_tiebreak_failure_logs_structured_reason_with_kb_names(caplog):
    def search_fn(query, kb_name, top_k):
        return []

    with caplog.at_level(logging.WARNING):
        resolve_tiebreak("q", ["kb_alpha", "kb_beta"], search_fn, None)
        
    records = [r for r in caplog.records if r.name == "core.kb_router_tiebreak"]
    assert len(records) > 0
    assert "tiebreak_failed" in records[0].message
    assert "kb_alpha" in records[0].message
    assert "kb_beta" in records[0].message
    assert "no_reranker" in records[0].message

# ----------------- core/kb_resolver.py tests -----------------

def test_kb_resolver_downgrades_to_disambiguate_when_tiebreak_returns_none():
    mock_router = Mock()
    mock_router.route.return_value = RoutingDecision(
        kb_name="kb_a",
        mode=RoutingMode.RERANK_TIEBREAK,
        confidence=0.8,
        top1_sim=0.8,
        margin=0.02,
        top3_candidates=[CandidateScore("kb_a", 0.8), CandidateScore("kb_b", 0.78)]
    )
    mock_router.resolve_tiebreak.return_value = None  # fails tiebreak

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id=None,
        kb_router=mock_router,
        chitchat_gate=None,
        session_kb_store=None,
        embedding=Mock(),
        search_fn=Mock(),
        rerank_fn=Mock()
    )

    assert decision.mode == "disambiguate"
    assert decision.kb_name is None
    assert decision.routing_decision.mode_downgrade is True
    assert len(decision.candidates) == 2

def test_kb_resolver_distinguishes_no_tiebreak_attempted_from_downgrade():
    mock_router = Mock()
    mock_router.route.return_value = RoutingDecision(
        kb_name="kb_a",
        mode=RoutingMode.SILENT,  # no tiebreak needed
        confidence=0.8,
        top1_sim=0.8,
        margin=0.2,
        top3_candidates=[CandidateScore("kb_a", 0.8)]
    )

    decision = resolve_kb(
        query="q",
        requested_kb="auto",
        session_id=None,
        kb_router=mock_router,
        chitchat_gate=None,
        session_kb_store=None,
        embedding=Mock()
    )

    assert decision.mode == "silent"
    assert decision.kb_name == "kb_a"
    assert getattr(decision.routing_decision, "mode_downgrade", False) is False

# ----------------- routes/ask_routing.py & routing_events.py tests -----------------

def test_routing_decision_carries_mode_downgrade_flag():
    d = RoutingDecision(
        kb_name=None,
        mode=RoutingMode.DISAMBIGUATE,
        confidence=0.8,
        top1_sim=0.8,
        margin=0.02,
        mode_downgrade=True
    )
    assert d.mode_downgrade is True

def test_ask_routing_records_mode_downgrade_when_disambiguate():
    clear_routing_events()

    mock_req = Mock()
    mock_req.kb = "auto"
    mock_req.question = "secret question"
    mock_req.session_id = "sess_1"

    # Set up state with a router that will trigger a tiebreak downgrade
    mock_router = Mock()
    mock_router.route.return_value = RoutingDecision(
        kb_name="kb_a",
        mode=RoutingMode.RERANK_TIEBREAK,
        confidence=0.8,
        top1_sim=0.8,
        margin=0.02,
        top3_candidates=[CandidateScore("kb_a", 0.8), CandidateScore("kb_b", 0.78)]
    )
    mock_router.resolve_tiebreak.return_value = None  # downgrade triggers

    mock_state = Mock()
    mock_state.kb_router = mock_router
    mock_state.chitchat_gate = None
    mock_state.session_kb_store = None
    
    mock_emb = Mock()
    mock_emb.encode.return_value = [0.1, 0.2]
    mock_state.get_emb.return_value = mock_emb

    with patch("core.kb_resolver.resolve_kb") as mock_resolve:
        # Mock resolve_kb directly to return a downgrade ResolverDecision
        mock_resolve.return_value = ResolverDecision(
            mode="disambiguate",
            kb_name=None,
            candidates=[CandidateScore("kb_a", 0.8), CandidateScore("kb_b", 0.78)],
            confidence=0.8,
            margin=0.02,
            query_embedding=None,
            routing_decision=RoutingDecision(
                kb_name=None,
                mode=RoutingMode.DISAMBIGUATE,
                confidence=0.8,
                top1_sim=0.8,
                margin=0.02,
                top3_candidates=[CandidateScore("kb_a", 0.8), CandidateScore("kb_b", 0.78)],
                mode_downgrade=True
            ),
            mode_downgrade=True
        )
        
        outcome = maybe_resolve_auto_kb(mock_req, mock_state)
        
    assert outcome.early_response is not None
    assert outcome.early_response["mode"] == "disambiguate"
    
    events = get_routing_events()
    assert len(events) == 1
    assert events[0]["type"] == "routing_decided"
    assert events[0]["mode"] == "disambiguate"
    assert events[0]["mode_downgrade"] is True
