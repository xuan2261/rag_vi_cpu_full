"""Phase 10 (H1) — wire token-overlap groundedness into ResponseValidator.validate().

Decision (validate 2026-05-30): soft-warning + retry @ threshold 0.5.
Groundedness is a SOFT signal — above the threshold it flags `is_grounded=False`
and triggers a retry via the orchestrator, but it does NOT hard-invalidate the
response (it must not flip `is_valid` on its own). Not-found answers are exempt.
"""
from __future__ import annotations

import pytest


class TestGroundednessWiredIntoValidate:
    def setup_method(self):
        from core.validation.response_validator_core import ResponseValidator
        self.validator = ResponseValidator()

    def test_ungrounded_answer_flagged(self):
        # Answer content tokens absent from context → ungrounded.
        response = "**Tra loi:** Sao Hoa co bau khi quyen day dac va dai duong rong lon [1]."
        context = "Hoc vien Hai quan thanh lap nam 1955 tai Nha Trang."
        result = self.validator.validate(response, context=context, question="")
        assert result.is_grounded is False
        assert result.groundedness_score > 0.5
        # Soft signal: groundedness alone must NOT hard-invalidate.
        # (is_valid may be False for OTHER reasons, but not because of groundedness.)

    def test_grounded_answer_passes(self):
        response = "**Tra loi:** Hoc vien Hai quan thanh lap nam 1955 [1]."
        context = "Hoc vien Hai quan Viet Nam thanh lap nam 1955 tai Nha Trang."
        result = self.validator.validate(response, context=context, question="")
        assert result.is_grounded is True

    def test_not_found_answer_exempt(self):
        response = "Khong tim thay thong tin trong tai lieu."
        context = "Hoc vien Hai quan thanh lap nam 1955."
        result = self.validator.validate(response, context=context, question="")
        assert result.is_grounded is True
        assert result.is_valid is True

    def test_groundedness_does_not_flip_is_valid(self):
        # A well-formed answer (citations + structure) that is ungrounded must
        # still be is_valid=True — groundedness is soft, not hard-invalidating.
        response = (
            "**Tra loi:**\nSao Hoa co bau khi quyen day dac va dai duong rong lon [1].\n\n"
            "**Nguon:**\n[1] Tai lieu thien van"
        )
        context = "Hoc vien Hai quan thanh lap nam 1955 tai Nha Trang."
        result = self.validator.validate(response, context=context, question="")
        assert result.is_grounded is False
        assert result.is_valid is True

    def test_threshold_is_single_source(self, monkeypatch):
        import core.validation.response_validator_core as rvc
        from core.validation.hallucination_check import GROUNDEDNESS_THRESHOLD

        assert GROUNDEDNESS_THRESHOLD == 0.5
        response = "**Tra loi:** noi dung [1]."
        context = "noi dung can cu"

        # Just above threshold → ungrounded.
        monkeypatch.setattr(rvc, "assess_hallucination_score",
                            lambda a, c: GROUNDEDNESS_THRESHOLD + 0.01)
        assert self.validator.validate(response, context=context).is_grounded is False

        # At/below threshold → grounded (strict > comparison).
        monkeypatch.setattr(rvc, "assess_hallucination_score",
                            lambda a, c: GROUNDEDNESS_THRESHOLD)
        assert self.validator.validate(response, context=context).is_grounded is True


class TestGroundednessTriggersRetry:
    def test_ungrounded_valid_answer_triggers_retry(self):
        """A well-formed but ungrounded answer must NOT short-circuit as valid in
        the orchestrator — it should attempt a retry."""
        from core.validation.retry_orchestrator import validate_and_retry_response

        ungrounded = (
            "**Tra loi:**\nSao Hoa co bau khi quyen [1].\n\n**Nguon:**\n[1] x"
        )
        context = "Hoc vien Hai quan thanh lap nam 1955 tai Nha Trang."
        ctx_items = [{"text": context, "meta": {"source": "doc", "article": ""}, "score": 0.95}]

        retry_calls = {"n": 0}

        class FakeLLM:
            def create_chat_completion(self, **kwargs):
                retry_calls["n"] += 1
                return {"choices": [{"message": {"content":
                    "**Tra loi:**\nHoc vien Hai quan thanh lap nam 1955 tai Nha Trang [1]."}}]}

        class Cfg:
            MAX_TOKENS = 512
            TOP_P = 0.9

        out = validate_and_retry_response(
            ungrounded, context, "Hoc vien thanh lap nam nao?", ctx_items,
            FakeLLM(), Cfg(), lambda s: s, lambda s: s,
        )
        assert retry_calls["n"] == 1, "ungrounded valid answer did not trigger a retry"
