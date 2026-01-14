---
title: "RAG HVHQ v2.5 Upgrade"
description: "Nang cap he thong RAG voi Prompt Templates, Conversation Memory, LangChain Adapter, Semantic Router"
status: in-progress
priority: P1
effort: 9d
branch: feature/rag-v25-upgrade
tags: [rag, prompt-templates, conversation-memory, langchain, semantic-router]
created: 2026-01-14
---

# RAG HVHQ v2.5 Upgrade Plan

## Overview

Nang cap he thong RAG tu v2.3 len v2.5 voi 4 tinh nang moi:
1. **Prompt Templates** - Tach prompts ra khoi code, ho tro hot-reload
2. **Conversation Memory** - Ho tro multi-turn chat voi session management
3. **LangChain Adapter** - Wrap HVHQ retriever thanh LangChain-compatible
4. **Semantic Router** - Phan loai intent va route den pipeline phu hop

## Phases

| Phase | Feature | Priority | Effort | Status |
|-------|---------|----------|--------|--------|
| [Phase 1](./phase-01-prompt-templates.md) | Prompt Templates | P0 | 1d | **DONE** |
| [Phase 2](./phase-02-conversation-memory-integration.md) | Conversation Memory Integration | P1 | 2d | **DONE** |
| [Phase 3](./phase-03-langchain-adapter.md) | LangChain Adapter | P2 | 2d | **DONE** |
| [Phase 4](./phase-04-semantic-router.md) | Semantic Router | P3 | 4d | pending |

## Architecture

```
Current (v2.3):
Query -> Hybrid Search -> Rerank -> LLM

New (v2.5):
Query -> Conversation Memory -> Semantic Router -> Pipeline -> Prompt Template -> LLM
                                      |
                    +-----------------+------------------+
                    |                 |                  |
              Legal Pipeline   Technical Pipeline   General Pipeline
```

## Dependencies

```
Phase 1 (Prompt Templates) <-- Phase 2 (Conversation Memory)
                                      |
                                      v
                           Phase 4 (Semantic Router)

Phase 3 (LangChain Adapter) -- Independent
```

## Key Files

**Modify:**
- `routes/ask.py` - Add session_id, integrate memory, use templates
- `routes/state.py` - Add new managers to AppState
- `index_and_run.py` - Initialize new managers

**Create:**
- `prompts/templates.yaml` - Template definitions
- `core/prompt_manager.py` - Prompt management singleton
- `config/intents.yaml` - Intent definitions
- `core/intent_classifier.py` - Intent classification
- `core/semantic_router.py` - Query routing
- `pipelines/*.py` - Specialized pipelines
- `adapters/langchain_adapter.py` - LangChain wrapper

## Success Criteria

- [x] Prompts externalized to YAML, hot-reload works
- [x] Multi-turn conversations work with session_id
- [x] LangChain integration tested with RetrievalQA
- [ ] Intent classification routes to correct pipeline
- [ ] All existing tests pass
- [ ] Performance not degraded (< 5% latency increase)

## Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Breaking existing API | High | Maintain backward compatibility, session_id optional |
| Performance degradation | Medium | Benchmark before/after each phase |
| LangChain version conflicts | Low | Test with multiple versions |

---

## Validation Summary

**Validated:** 2026-01-14
**Questions asked:** 6

### Confirmed Decisions

| Decision | User Choice | Impact |
|----------|-------------|--------|
| Conversation Memory | Viết lại từ đầu | Bỏ file `conversation_memory.py` cũ, viết mới theo design |
| Session Persistence | Lưu vào disk (JSON files) | ConversationManager cần auto_save, storage_dir |
| Intent Classification | Hybrid (keyword + embedding) | Phase 4 cần thêm embedding similarity fallback |
| LangChain Version | 0.1.x | Pin `langchain>=0.1.0,<0.2.0` trong requirements |
| API Response | Backward compatible | Thêm `intent` field nhưng không đổi schema cũ |
| Scope | Full (9 days) | Làm đủ 4 phases |

### Action Items (Plan Updates Needed)

- [x] **Phase 2**: Xóa note "file đã tồn tại", implement mới với disk persistence
- [ ] **Phase 4**: Thêm embedding-based fallback khi keyword confidence thấp
- [ ] **Phase 3**: Pin LangChain 0.1.x trong requirements.txt
- [ ] **All phases**: Ensure backward compatibility for /ask response

### Implementation Notes

1. **Conversation Memory**: Viết mới `core/conversation_memory.py` với:
   - `storage_dir` parameter cho disk persistence
   - `auto_save=True` default
   - JSON file format như code hiện tại

2. **Intent Classifier**: Hybrid approach:
   - Step 1: Keyword matching (fast, <5ms)
   - Step 2: Nếu confidence < threshold → dùng embedding similarity
   - Dùng embedding model có sẵn (vietnamese-bi-encoder)

3. **API Compatibility**:
   - Thêm optional fields: `session_id`, `intent`
   - Không đổi required fields hoặc response structure
