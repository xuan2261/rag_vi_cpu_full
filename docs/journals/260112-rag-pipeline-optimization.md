# RAG Pipeline Full Optimization - 5 Phases in One Day

**Date**: 2026-01-12
**Severity**: High
**Component**: RAG Pipeline (search, reranker, LLM, caching, architecture)
**Status**: Completed

## What Happened

Full optimization plan executed across 5 phases in a single day. Starting point: 79.69s total response time. LLM generation alone consumed 75.35s -- 94.5% of wall clock. Throughput a miserable 2.73 tok/s. Target: under 30s on CPU, under 5s on GPU.

## The Brutal Truth

The system was borderline unusable. Nearly 80 seconds per answer on CPU is not a product, it is a patience test. The frustrating part: 94.5% of that time sat in LLM generation. All the clever retrieval engineering in the world meant nothing when the bottleneck was a single slow inference call. We should have profiled this from day one instead of optimizing search first.

## Technical Details

| Metric | Before | Target |
|--------|--------|--------|
| Total response | 79.69s | <30s CPU / <5s GPU |
| LLM generation | 75.35s (94.5%) | -- |
| Throughput | 2.73 tok/s | -- |

## What We Did (5 Phases)

**Phase 1 - Config Tuning (Quick Wins)**
- Kept `TOP_K=5` after testing. Reducing further hurt answer quality.
- Tuned generation params for speed without sacrificing coherence.

**Phase 2 - Cache Layer**
- Semantic cache with similarity threshold 0.88.
- Repeat/near-duplicate queries now return instantly from cache.

**Phase 3 - Reranker Optimization**
- 50-70% improvement in reranker latency.
- Tighter passage filtering before LLM context window.

**Phase 4 - LLM/GPU Optimization**
- Auto-detect GPU at startup; use it if available.
- Single model only -- no fast/slow routing. KISS.

**Phase 5 - Architecture Improvements**
- Async search: FAISS + BM25 run concurrently instead of sequentially.
- Context compression: reduce token count fed to LLM.
- Streaming: first tokens arrive before full generation completes.
- Feature flag rollback strategy for all new paths.

## Key Decisions

- **TOP_K=5**: Lower values degraded quality. Not worth the tradeoff.
- **Cache threshold 0.88**: Tight enough to avoid false hits, loose enough to catch paraphrases.
- **GPU auto-detect**: No manual config. Runtime detection keeps deployment simple.
- **No fast model routing**: Rejected dual-model approach. Single model, optimize it well.
- **Context compression**: YES. Fewer tokens = faster generation. Direct attack on the 94.5% bottleneck.
- **Async search**: YES. FAISS and BM25 are independent. No reason to run sequentially.
- **Feature flags**: Every optimization toggleable. Rollback without redeploy.

## Root Cause Analysis

LLM inference on CPU is fundamentally slow. No amount of retrieval tuning fixes a 75s generation call. The real fix required attacking the problem on multiple fronts: reduce input tokens (compression), reduce redundant calls (cache), and enable GPU when available. Should have profiled end-to-end before optimizing individual components.

## Lessons Learned

- Profile first, optimize second. Always.
- When one component is 94.5% of latency, everything else is noise.
- Semantic caching is high-value, low-effort. Should be default in any RAG system.
- Feature flags are cheap insurance for aggressive optimization.

## Validation

Tested with 7 representative questions covering different query types and knowledge base domains. All phases validated same day.

## Next Steps

- Monitor cache hit rates in production usage.
- Benchmark actual GPU speedup once hardware available.
- Track whether 0.88 threshold needs tuning with real user queries.
