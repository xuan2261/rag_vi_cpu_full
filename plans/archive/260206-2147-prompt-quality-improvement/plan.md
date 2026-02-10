# Implementation Plan: Prompt Quality Improvement

**Created:** 2026-02-06 | **Status:** pending | **Priority:** High

---

## Overview

Cải thiện chất lượng câu trả lời của hệ thống RAG HVHQ v2.5 thông qua việc rewrite prompt templates với structured format, explicit instructions, và hallucination guardrails.

**Brainstorm Report:** [brainstormer-260206-2147-rag-system-analysis.md](../reports/brainstormer-260206-2147-rag-system-analysis.md)

---

## Problem Statement

| Issue | Impact | Current State |
|-------|--------|---------------|
| Generic prompts | LLM lacks domain expertise | "Bạn là trợ lý AI" |
| Weak hallucination guards | ~15% hallucination rate | Only "không tìm thấy" |
| Inconsistent format | Hard to read responses | No structured template |
| Poor citation | ~60% accuracy | "[n]" without source mapping |

---

## Goals

| Metric | Current | Target |
|--------|---------|--------|
| Response relevance | ~70% | 90%+ |
| Hallucination rate | ~15% | <5% |
| Citation accuracy | ~60% | 95%+ |
| Format consistency | Low | High |

---

## Phases

| Phase | Description | Effort | Status |
|-------|-------------|--------|--------|
| [Phase 1](./phase-01-rewrite-core-templates.md) | Rewrite qa_default, qa_legal, qa_technical | 1 day | pending |
| [Phase 2](./phase-02-update-secondary-templates.md) | Update remaining templates | 0.5 day | pending |
| [Phase 3](./phase-03-add-response-validation.md) | Add response validation helper | 1 day | pending |
| [Phase 4](./phase-04-testing-and-verification.md) | Testing & verification | 0.5 day | pending |

---

## Key Files

| File | Action |
|------|--------|
| `prompts/templates.yaml` | UPDATE - Rewrite all templates |
| `core/prompt_manager.py` | KEEP - No changes needed |
| `core/response_validator.py` | CREATE - New validation helper |
| `tests/test_prompt_templates.py` | CREATE - Template tests |

---

## Success Criteria

- [ ] All 8 templates rewritten with new structure
- [ ] Structured output format in all templates
- [ ] Hallucination guardrails in place
- [ ] Citation format standardized
- [ ] All existing tests pass
- [ ] Manual testing with 10+ sample queries

---

## Risks

| Risk | Mitigation |
|------|------------|
| Longer prompts = slower response | Monitor latency, keep prompts concise |
| Breaking existing behavior | Test with existing query set first |
| Over-constraining | Balance strictness with helpfulness |

---

## Dependencies

- None - This is a self-contained improvement

---

## Next Steps

After plan approval:
1. Run `/cook` with this plan
2. Implement Phase 1 first (highest impact)
3. Test before proceeding to Phase 2
