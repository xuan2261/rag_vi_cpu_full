# RAG HVHQ v2.5 Upgrade -- 4 Phases Complete

**Date**: 2026-01-14
**Severity**: High
**Component**: RAG Pipeline (core upgrade)
**Status**: Completed

## What Happened

Upgraded RAG system from v2.3 to v2.5. Four phases, all completed on schedule. Added prompt templates, conversation memory, LangChain adapter, and semantic router. No regressions. Latency increase under 5%.

## The Brutal Truth

This one actually went well -- which is almost suspicious. The conversation memory rewrite was the scariest call. Original implementation was tangled enough that patching it would have been technical debt on top of technical debt. Rewriting from scratch felt like a gamble with a 2-day budget, but it paid off. Disk persistence via JSON files is not glamorous, but it works and it is debuggable. Sometimes boring is correct.

The LangChain pinning to 0.1.x was a pragmatic concession. LangChain's API churn is legendary -- pinning avoids the "update broke everything" scenario that has burned us before.

## Technical Details

**New pipeline flow:**
```
Query -> Conversation Memory -> Semantic Router -> Pipeline -> Prompt Template -> LLM
```

**Phase breakdown:**

| Phase | Feature | Priority | Duration | Status |
|-------|---------|----------|----------|--------|
| 1 | Prompt Templates | P0 | 1d | Done |
| 2 | Conversation Memory | P1 | 2d | Done |
| 3 | LangChain Adapter | P2 | 2d | Done |
| 4 | Semantic Router | P3 | 4d | Done |

- Prompts externalized to `prompts/templates.yaml`, hot-reload supported
- Conversation memory: session management, disk persistence (JSON files), multi-turn chat
- LangChain adapter: HVHQ retriever wrapped as LangChain-compatible, pinned `langchain==0.1.x`
- Semantic router: hybrid keyword + embedding intent classification, routes to Legal/Technical/General pipelines

## What We Tried

- **Conversation memory**: Considered patching existing impl. Rejected -- too coupled, too fragile. Full rewrite with clean session abstraction.
- **Intent classification**: Evaluated pure embedding vs pure keyword. Went hybrid -- keyword catches explicit signals, embedding handles ambiguous queries.
- **API compatibility**: Made `session_id` and `intent` fields optional. Zero breaking changes for existing clients.

## Root Cause Analysis

Not a failure journal -- this documents a successful upgrade. Root motivation: v2.3 had hardcoded prompts, no multi-turn support, no intent routing. System was functional but inflexible. v2.5 adds the extension points needed for domain-specific deployments.

## Lessons Learned

- **Rewrite > patch** when the original abstraction is wrong. Conversation memory rewrite took same time as patching would have, produced cleaner result.
- **Pin your dependencies.** LangChain 0.1.x pin saved us from API churn. Will revisit when 0.2.x stabilizes.
- **Hybrid > pure** for intent classification. Keywords alone miss nuance; embeddings alone miss obvious signals like "luat" or "dieu khoan".
- **Backward-compatible APIs** reduce coordination overhead. Optional fields mean existing clients keep working.

## Next Steps

- Monitor latency in production (currently <5% increase, acceptable)
- Evaluate LangChain 0.2.x migration when API stabilizes
- Add more intent routes as domain requirements emerge
- Consider Redis/SQLite for conversation persistence if JSON files hit scale limits
