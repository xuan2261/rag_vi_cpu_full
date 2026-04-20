# Plan: Tích hợp Gemma 4 (E2B + E4B) vào HVHQ RAG

**Created:** 2026-04-04 | **Status:** COMPLETED ✅

## Overview

Tích hợp Google Gemma 4 E2B và E4B vào hệ thống RAG tiếng Việt CPU-only thông qua swap model .env. Không cần thay đổi application code.

## Phases

| # | Phase | Status | Priority |
|---|-------|--------|----------|
| 1 | [Update Dependencies](phase-01-update-dependencies.md) | ✅ Done | High |
| 2 | [Download Models](phase-02-download-models.md) | ⚠️ Partial | High |
| 3 | [Test Integration](phase-03-test-integration.md) | ✅ Done | High |
| 4 | [Benchmark Comparison](phase-04-benchmark-comparison.md) | ✅ Done | Medium |

## Key Dependencies

- llama-cpp-python phải hỗ trợ Gemma 4 architecture
- GGUF files có sẵn trên HuggingFace (unsloth)
- 32GB RAM available

## Context

- Brainstorm report: `plans/reports/brainstorm-260404-0507-gemma4-integration.md`
- Current model config: `core/config_values.py`, `core/model_initializer.py`
- Entry point: `index_and_run.py`
