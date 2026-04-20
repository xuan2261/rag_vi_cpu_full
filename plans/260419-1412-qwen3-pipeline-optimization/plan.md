# Plan: Qwen3 RAG Pipeline Optimization

**Created:** 2026-04-19 | **Status:** pending | **Branch:** master
**Based on:** [brainstorm_report.md](../../brainstorm_report.md)

---

## Objective

Tối ưu hiệu năng pipeline RAG cho Qwen3-1.7B-Q4_K_M trên CPU-only:
- **TTFT:** 18.1s → < 6s (giảm 67%)
- **Throughput:** 7.6 → > 10 tok/s (tăng 30%)
- **Debug file:** 180KB → < 30KB (giảm 83%)
- **Quality:** Giữ nguyên hoặc cải thiện

## Target Outcome
- TTFT < 6s cho mọi query type
- Throughput > 10 tok/s ổn định
- Debug file < 30KB/session
- Citation accuracy giữ nguyên (100%)
- 0 regression trên test suite (364 tests)

---

## Phases Overview

| # | Phase | Status | Priority | Effort |
|---|-------|--------|----------|--------|
| 1 | [Inference Infrastructure Quick Wins](phase-01-inference-quick-wins.md) | ⬜ Pending | 🔴 Critical | 1h |
| 2 | [Context Budget & Passage Control](phase-02-context-budget-control.md) | ⬜ Pending | 🔴 Critical | 2h |
| 3 | [Debug & Monitoring Optimization](phase-03-debug-monitoring.md) | ⬜ Pending | 🟡 High | 1.5h |
| 4 | [Retrieval Intelligence](phase-04-retrieval-intelligence.md) | ⬜ Pending | 🟡 High | 3h |
| 5 | [Quality & Prompt Engineering](phase-05-quality-prompt.md) | ⬜ Pending | 🟢 Medium | 3h |

## Key Dependencies

- Phase 2 phụ thuộc Phase 1 (model init cần load trước)
- Phase 4 phụ thuộc Phase 2 (context budget phải set trước khi tune retrieval)
- Phase 3 & 5 độc lập, có thể chạy song song

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| KV Q8_0 gây lỗi trên một số llama-cpp version | Medium | Try/except fallback, version check |
| Context cap quá chặt làm mất info | High | Benchmark với nhiều query type, min 2 passages |
| Debug truncation ẩn bug | Low | Giữ verbose mode cho development |

## Success Metrics

| Metric | Before | Target | Measurement |
|--------|--------|--------|-------------|
| TTFT (long query) | 18.1s | < 6s | Debug session trace |
| TTFT (short query) | 4.5s | < 3s | Debug session trace |
| tok/s | 7.6-10.2 | > 10 | Debug session trace |
| Debug file size | 116-182KB | < 30KB | File size check |
| Test suite | 364 pass | 364 pass | pytest |
