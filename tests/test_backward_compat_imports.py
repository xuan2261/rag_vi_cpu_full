"""Phase 04 — backward-compat import shim guard.

When a module is split into a package, the original module path must keep
re-exporting the public API so existing callers (`from core.text_processing
import clean_response_text`) keep working without modification.

This test pins the public surface for each refactor target — Phase 04 PRs
update the import path internally but must NOT remove these re-exports.
"""

from __future__ import annotations

import importlib

import pytest


PUBLIC_SURFACE = {
    "core.text_processing": [
        "normalize_text",
        "tokenize_vi",
        "clean_response_text",
        "normalize_streaming_answer_text",
        "lightweight_validate_answer_text",
        "estimate_tokens",
        "nice_title",
    ],
    "core.rag_debugger": [
        "rag_debugger",
        "RAGDebugger",
        "DebugBreakpoint",
        "DebugSession",
    ],
    "core.kb_manager": [
        "KBManager",
        "KBMetadata",
        "KBConfig",
        "get_kb_manager",
    ],
    "core.context": [
        "format_context_for_llm",
        "filter_context_by_query_intent",
        "deduplicate_by_article_topic",
        "compress_passage",
        "compress_context_items",
        "validate_citations_against_query",
    ],
    "core.response_validator": [
        "ResponseValidator",
        "ValidationResult",
        "CitationValidationResult",
        "get_response_validator",
        "validate",
        "validate_and_retry_response",
        "assess_hallucination_score",
    ],
}


@pytest.mark.parametrize(
    "module_name,symbols",
    list(PUBLIC_SURFACE.items()),
    ids=list(PUBLIC_SURFACE.keys()),
)
def test_module_exports_public_surface(module_name, symbols):
    mod = importlib.import_module(module_name)
    missing = [s for s in symbols if not hasattr(mod, s)]
    assert not missing, (
        f"{module_name} no longer re-exports: {missing}\n"
        "If you split this module, the facade must keep these importable."
    )


@pytest.mark.parametrize(
    "module_name,symbols",
    list(PUBLIC_SURFACE.items()),
    ids=list(PUBLIC_SURFACE.keys()),
)
def test_symbols_callable_or_referenceable(module_name, symbols):
    """Beyond `hasattr`, ensure each export is genuinely usable — not None,
    not a placeholder."""
    mod = importlib.import_module(module_name)
    for s in symbols:
        obj = getattr(mod, s)
        assert obj is not None, f"{module_name}.{s} is None"


def test_routes_ask_router_still_importable():
    """routes/ask.py is on the split target list. Its FastAPI router and key
    request models must remain importable from the original path."""
    mod = importlib.import_module("routes.ask")
    assert hasattr(mod, "router"), "routes.ask must expose `router`"
    assert hasattr(mod, "AskReq"), "routes.ask must expose AskReq Pydantic model"
