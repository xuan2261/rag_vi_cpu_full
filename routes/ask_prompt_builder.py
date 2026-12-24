"""Prompt-building helpers for /ask."""

from __future__ import annotations

import logging

from core.config_values import get_config
from core.conversation_memory import get_conversation_manager
from core.intent_classifier import get_intent_classifier
from core.prompt_manager import get_prompt_manager
from core.prompt_safety import _CONTROL_CHARS, _PROMPT_DELIMITERS, escape_user_query


logger = logging.getLogger(__name__)


def _sanitize_context(context: str | None) -> str:
    """Strip control chars and chat-template special tokens from context."""
    if not context or not isinstance(context, str):
        return ""
    out = _CONTROL_CHARS.sub("", context)
    for marker in _PROMPT_DELIMITERS:
        if marker in out:
            out = out.replace(marker, " ")
            logger.warning("Stripped chat-template token from retrieved context")
    return out


INSTITUTION_LABEL_ALLOWLIST = frozenset({
    "HVQP",
    "Trường SQ/ĐH",
    "HV chuyên ngành",
    "Trường CĐ",
    "Trường TC",
    "Trường QS QK",
})


def build_institution_headers(ctx_items, allowlist=INSTITUTION_LABEL_ALLOWLIST, cap=5):
    """Build institution headers list from typed metadata only."""
    from core.search import _extract_institution_label

    seen = []
    for item in ctx_items or []:
        if not isinstance(item, dict):
            continue
        label = _extract_institution_label(item)
        if label and label in allowlist and label not in seen:
            seen.append(label)
            if len(seen) >= cap:
                break
    return seen


def is_vi_qwen_rag_model(state, req) -> bool:
    """Check if current LLM is a Vi-Qwen2-RAG model."""
    from core.config_helpers import resolve_model_profile_target

    llm_path = resolve_model_profile_target(req.llm_model or state.current_llm_path or "").lower()
    return "vi-qwen2" in llm_path and "rag" in llm_path


def select_template_by_intent(question: str, prompt_manager, classification=None) -> str:
    """Select prompt template based on intent classification.

    When ``classification`` is provided it is reused as-is (single classify per
    request, red-team F4); otherwise the classifier is invoked here.
    """
    try:
        if classification is None:
            classifier = get_intent_classifier()
            result = classifier.classify(question)
            threshold = classifier.confidence_threshold
        else:
            result = classification
            threshold = get_intent_classifier().confidence_threshold
        if result.confidence >= threshold and result.prompt_template:
            template = prompt_manager.get_template(result.prompt_template)
            if template:
                logger.debug(
                    "Intent '%s' (%.2f) -> template '%s'",
                    result.intent, result.confidence, result.prompt_template,
                )
                return result.prompt_template
    except Exception as e:
        logger.debug("Intent classification skipped: %s", e)
    return "qa_default"


def build_prompts(req, state, context, q, ctx_items=None, classification=None):
    """Build system and user prompts from templates."""
    prompt_manager = get_prompt_manager()
    conv_manager = state.conversation_manager or get_conversation_manager()
    session = conv_manager.get_or_create_session(req.session_id) if req.session_id else None
    history = session.get_context(max_turns=5) if session else ""

    use_vi_qwen = is_vi_qwen_rag_model(state, req)
    strict_mode = getattr(req, "strict_mode", False) or state.strict_mode
    if use_vi_qwen and not history:
        template_name = "qa_vi_qwen_rag"
    elif history:
        template_name = "qa_with_history"
    elif getattr(req, "force_vietnamese", False):
        template_name = "qa_force_vietnamese"
    elif strict_mode:
        template_name = "qa_strict"
    else:
        template_name = select_template_by_intent(q, prompt_manager, classification=classification)

    template = prompt_manager.get_template(template_name)
    safe_context = _sanitize_context(context)
    safe_q = escape_user_query(q)
    render_kwargs = {"context": safe_context, "question": safe_q}
    if history:
        render_kwargs["history"] = history
    rendered = template.render(**render_kwargs)

    if use_vi_qwen:
        sys_prompt = rendered["system"]
    else:
        config = get_config()
        llm_path = req.llm_model or state.current_llm_path or ""
        base_sys = config.get_system_prompt_for_model(llm_path)
        template_sys = rendered["system"]
        sys_prompt = (
            f"{base_sys}\n\n{template_sys}"
            if base_sys and template_sys
            else (base_sys or template_sys)
        )
    user_prompt = rendered["user"]

    institution_headers = build_institution_headers(ctx_items or [])
    if len(institution_headers) > 1:
        headers_list = ", ".join([f"'{h}'" for h in institution_headers])
        user_prompt += (
            f"\n\n[LƯU Ý QUAN TRỌNG: Tài liệu quy định điều kiện khác nhau cho "
            f"các đối tượng: {headers_list}. Bạn BẮT BUỘC phải trả lời tách biệt "
            f"thành {len(institution_headers)} mục cho từng loại trường, KHÔNG "
            f"ĐƯỢC GỘP CHUNG và KHÔNG ĐƯỢC BỎ SÓT.]"
        )

    return sys_prompt, user_prompt, session


__all__ = [
    "INSTITUTION_LABEL_ALLOWLIST",
    "build_institution_headers",
    "is_vi_qwen_rag_model",
    "select_template_by_intent",
    "build_prompts",
]
