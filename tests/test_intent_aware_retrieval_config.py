"""Phase 3 — intent-aware retrieval config (Phương án C).

The live /ask path resolves retrieval config inside _do_retrieval. Phase 3
lets a per-intent search profile (alpha/top_k from config/intents.yaml, carried
on ClassificationResult.search_config) override the complexity-based default —
but ONLY when the classifier is confident enough to trust the intent.

Guard rationale (red-team F5/F6): the classify threshold is 0.2 and a single
common keyword scores 0.25, so routing on bare intent over-fires on words like
"hơn"/"giữa". The override threshold is therefore set HIGHER (0.5 ~ two
keywords), and only intents with real golden corpus coverage may override.
"""
from __future__ import annotations

from core.intent_classifier import ClassificationResult


def _classification(intent, confidence, *, alpha, top_k, template="qa_default"):
    return ClassificationResult(
        intent=intent,
        confidence=confidence,
        matched_keywords=[],
        pipeline=intent,
        prompt_template=template,
        search_config={"alpha": alpha, "top_k": top_k, "use_rerank": True},
    )


class TestGetIntentAwareConfig:
    def test_legal_high_confidence_overrides_alpha_and_top_k(self):
        from core.query import get_intent_aware_config

        cls = _classification("legal", 0.6, alpha=0.7, top_k=8, template="qa_legal")
        cfg = get_intent_aware_config("Điều 9 quy định điều kiện thi lại thế nào?", cls)
        assert cfg["alpha"] == 0.7
        assert cfg["top_k"] == 8
        assert cfg.get("intent_override") is True

    def test_definition_high_confidence_overrides(self):
        from core.query import get_intent_aware_config

        cls = _classification("definition", 0.55, alpha=0.85, top_k=4)
        cfg = get_intent_aware_config("Khái niệm giảng viên chính là gì, định nghĩa thế nào?", cls)
        assert cfg["alpha"] == 0.85
        assert cfg["top_k"] == 4
        assert cfg.get("intent_override") is True

    def test_low_confidence_does_not_override(self):
        # Over-route guard: one common keyword (e.g. 'hơn') -> conf 0.25 < 0.5.
        from core.query import get_intent_aware_config, get_pipeline_config

        q = "Học viên đến chậm giờ thi bao lâu thì không được vào phòng thi?"
        cls = _classification("comparison", 0.25, alpha=0.75, top_k=10)
        cfg = get_intent_aware_config(q, cls)
        base = get_pipeline_config(q)
        assert cfg["alpha"] == base["alpha"]
        assert cfg["top_k"] == base["top_k"]
        assert cfg.get("intent_override") is False

    def test_confidence_just_below_threshold_does_not_override(self):
        from core.query import get_intent_aware_config, get_pipeline_config

        q = "Điều kiện thi lại?"
        cls = _classification("legal", 0.49, alpha=0.7, top_k=8)
        cfg = get_intent_aware_config(q, cls)
        assert cfg["alpha"] == get_pipeline_config(q)["alpha"]
        assert cfg.get("intent_override") is False

    def test_non_corpus_intent_does_not_override_even_when_confident(self):
        # technical/comparison have no golden corpus -> their config is dead (F6).
        from core.query import get_intent_aware_config, get_pipeline_config

        q = "Quy trình vận hành radar và bảo trì động cơ tàu thế nào?"
        cls = _classification("technical", 0.9, alpha=0.8, top_k=6)
        cfg = get_intent_aware_config(q, cls)
        assert cfg["alpha"] == get_pipeline_config(q)["alpha"]
        assert cfg["top_k"] == get_pipeline_config(q)["top_k"]
        assert cfg.get("intent_override") is False

    def test_none_classification_matches_legacy_pipeline_config(self):
        # Backward-compat: no intent threaded -> identical to old get_pipeline_config.
        from core.query import get_intent_aware_config, get_pipeline_config

        for q in ("Học phí bao nhiêu?", "So sánh quy chế đào tạo đại học và vừa làm vừa học về tốt nghiệp"):
            base = get_pipeline_config(q)
            cfg = get_intent_aware_config(q, None)
            assert cfg["alpha"] == base["alpha"]
            assert cfg["top_k"] == base["top_k"]
            assert cfg["max_tokens"] == base["max_tokens"]
            assert cfg["complexity"] == base["complexity"]


class TestSingleSourceClassification:
    def test_template_selection_reuses_passed_classification(self, monkeypatch):
        # F4: alpha-intent and template-intent must come from ONE classify call.
        from routes import ask_prompt_builder
        from core.intent_classifier import get_intent_classifier

        classifier = get_intent_classifier()
        calls = {"n": 0}
        original = classifier.classify

        def counting_classify(q):
            calls["n"] += 1
            return original(q)

        monkeypatch.setattr(classifier, "classify", counting_classify)

        cls = _classification("legal", 0.6, alpha=0.7, top_k=8, template="qa_legal")

        class _PM:
            def get_template(self, name):
                return object() if name == "qa_legal" else None

        template = ask_prompt_builder.select_template_by_intent(
            "Điều 9?", _PM(), classification=cls
        )
        assert template == "qa_legal"
        assert calls["n"] == 0, "passed classification must not trigger re-classify"

    def test_template_selection_classifies_when_not_passed(self, monkeypatch):
        from routes import ask_prompt_builder
        from core.intent_classifier import get_intent_classifier

        classifier = get_intent_classifier()
        calls = {"n": 0}
        original = classifier.classify

        def counting_classify(q):
            calls["n"] += 1
            return original(q)

        monkeypatch.setattr(classifier, "classify", counting_classify)

        class _PM:
            def get_template(self, name):
                return object()

        ask_prompt_builder.select_template_by_intent("Điều 9?", _PM())
        assert calls["n"] == 1
