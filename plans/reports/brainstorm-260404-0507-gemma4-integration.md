# Brainstorm: Tích hợp Gemma 4 vào HVHQ RAG

**Date:** 2026-04-04 | **Status:** Approved for planning

## Problem Statement

Gemma 4 (ra mắt 02/04/2026) - Google's most capable open models. Cần đánh giá khả năng tích hợp vào hệ thống RAG tiếng Việt CPU-only hiện tại.

## Current System

- **Engine:** llama-cpp-python v0.3.16
- **Models:** Qwen 2.5 1.5-3B (GGUF Q4_K_M, ~1-2GB)
- **RAM:** 32GB available
- **Mode:** CPU-only (n_gpu_layers=0)
- **API:** `Llama.create_chat_completion()` - config-driven via .env

## Gemma 4 Variants

| Variant | Total/Active Params | Context | GGUF Q4 Est. | CPU Feasibility |
|---------|-------------------|---------|-------------|-----------------|
| **E2B** | 5.1B / 2.3B | 128K | ~3GB | ✅ Excellent |
| **E4B** | 8B / 4.5B | 128K | ~5GB | ✅ Good |
| 26B A4B | 25.2B / 3.8B (MoE) | 256K | ~13GB | ❌ Too slow |
| 31B | 30.7B | 256K | ~18GB | ❌ Too large |

## Recommended Approach: Swap via .env

**Effort:** Very low | **Risk:** Low | **Code changes:** None

1. Update llama-cpp-python to latest (gemma4 support)
2. Download GGUF files for E2B + E4B
3. Change `GGUF_PATH` in .env
4. Test & benchmark vs current Qwen models

### Why no code changes needed
- `Llama()` auto-detects architecture from GGUF metadata
- `create_chat_completion()` API fully compatible
- Chat templates embedded in GGUF
- Config-driven model loading already exists

## RAM Budget (32GB)

| Component | E2B | E4B |
|-----------|-----|-----|
| LLM Model | 3.0 GB | 5.0 GB |
| Embedding | 2.5 GB | 2.5 GB |
| Reranker | 1.0 GB | 1.0 GB |
| FAISS + BM25 | 0.5 GB | 0.5 GB |
| OS + Python | 3.0 GB | 3.0 GB |
| **Total** | **~10 GB** ✅ | **~12 GB** ✅ |

## Benchmarks (Gemma 4 vs Gemma 3 27B)

| Benchmark | E2B | E4B | Gemma 3 27B |
|-----------|-----|-----|-------------|
| MMLU Pro | 60.0% | 69.4% | 67.6% |
| MMMLU (multilingual) | 67.4% | 76.6% | 70.7% |
| LiveCodeBench | 44.0% | 52.0% | 29.1% |

## Risks

| Risk | Probability | Mitigation |
|------|-------------|------------|
| llama-cpp-python version gap | Low | Build from source if needed |
| Chat template mismatch | Medium | GGUF metadata auto-detection |
| Vietnamese quality vs Qwen | Medium | Benchmark before deploy, keep Qwen fallback |
| Inference speed regression | Medium | E2B comparable to Qwen 3B speed |

## Decision

✅ **Proceed with E2B + E4B integration** via .env swap approach.

## Unresolved Questions

1. Exact llama-cpp-python version needed for gemma4 support?
2. Quality of Vietnamese generation (no public Vietnamese benchmarks yet)?
3. GGUF quantization variants available (Q4_K_M, Q5_K_M, etc.)?
