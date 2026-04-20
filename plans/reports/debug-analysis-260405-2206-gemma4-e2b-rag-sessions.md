# Debug Analysis: Gemma 4 E2B RAG Sessions

**Date:** 2026-04-05 | **Model:** Gemma-4-E2B-it-Q4_K_M | **KB:** chucdanh (100 chunks)

## Executive Summary

3 debug sessions chạy thành công với Gemma 4 E2B trên knowledge base "chucdanh" (Tiêu chuẩn chức danh SQKT). Tất cả pipeline stages hoạt động OK — 0 errors. Model cho chất lượng tiếng Việt tốt, trả lời có citation, nhưng inference speed chậm hơn Qwen 1.5B.

## Session Overview

| # | Question | Total | Retrieval | Generation | TPS | Tokens | Answer Len |
|---|----------|-------|-----------|------------|-----|--------|------------|
| 1 | giảng viên chính cần điều kiện gì? | **158.8s** | 7.4s | 150.6s | 10.0 | 1500 | 5564 chars |
| 2 | làm thế nào để được miễn ngoại ngữ? | **23.2s** | 6.1s | 16.5s | 8.3 | 138 | 459 chars |
| 3 | điều kiện giảng viên chính trường học viện? | **42.4s** | 7.0s | 34.9s | 8.3 | 291 | 1111 chars |

## Pipeline Breakdown

### 1. Query Preprocessing (~0.3s)
- Query augmentation đang hoạt động — thêm synonyms/related terms
- Session 1: "giảng viên chính" → augmented thêm "giáo viên, nhà giáo, giảng dạy..."
- Session 2: "miễn ngoại ngữ" → augmented thêm "bậc khung, tiếng anh, năng lực"
- Effective pool: 80/100 chunks → query routing tốt

### 2. Hybrid Search (<0.2s) — Rất nhanh
- FAISS semantic + BM25 keyword fusion
- fusion_alpha=0.85 (semantic-heavy), bm25_boost=0.5
- Total candidates: 91-94 (from 100 chunks)
- Top FAISS scores: 0.50-0.60 range — semantic match vừa phải

### 3. Reranking (~6-7s) — Bottleneck retrieval
- BGE reranker FlagEmbedding, batch_size=8
- Input: 15 passages → Output: 3-13 passages (score-gap filter active)
- **Session 2 notable:** 15→3 passages (score gap rất lớn: top=0.898, #2=0.001)
  - Chỉ 1 passage thật sự relevant → filter hoạt động đúng
- Session 1 & 3: top scores 0.97-0.99 (rất confident)

### 4. LLM Generation — Bottleneck chính

| Session | TTFT | Gen Time | TPS | Context | Max Tokens | Used |
|---------|------|----------|-----|---------|------------|------|
| 1 | **11.7s** | 150.6s | 10.0 | 6727 | 1500 | **1500 (hit limit)** |
| 2 | **4.4s** | 16.5s | 8.3 | 3015 | 1500 | 138 |
| 3 | **9.9s** | 34.9s | 8.3 | 6710 | 1500 | 291 |

**Key observations:**
- TTFT tỉ lệ thuận context length: ~4s (3K ctx) → ~10-12s (6.7K ctx)
- Session 1 hit max_tokens=1500 → answer bị cắt, generation kéo dài 150s
- Session 2 & 3 dừng tự nhiên (138 & 291 tokens) → concise answers
- TPS range: 8.3-10.0 tok/s — consistent with benchmark results

### 5. Response Quality

**Session 1** — "giảng viên chính cần điều kiện gì?"
- Answer: 5564 chars, 5 citations, structured (headers + bullets)
- **Issue:** Quá dài (hit 1500 token limit) → answer có thể bị cắt
- Gemma 4 E2B có xu hướng generate dài khi context nhiều

**Session 2** — "làm thế nào để được miễn ngoại ngữ?"
- Answer: 459 chars, 3 citations
- Chỉ 3 passages relevant (score-gap filter tốt)
- Ngắn gọn, đúng trọng tâm

**Session 3** — "điều kiện giảng viên chính trường học viện?"
- Answer: 1111 chars, 5 citations
- Balanced length, structured response

## Performance Analysis

### Time Distribution (avg 3 sessions)

```
Query preprocessing:  0.3s  (  0.4%)
Hybrid search:        0.1s  (  0.1%)
Reranking:            6.7s  (  9.0%)
LLM generation:      67.3s ( 90.0%) ← bottleneck
─────────────────────────────────────
Total avg:           74.8s (100.0%)
```

### Gemma 4 E2B vs Expected (Qwen 1.5B baseline)

| Metric | Gemma 4 E2B | Qwen 1.5B (est.) | Delta |
|--------|-------------|-------------------|-------|
| TPS | 8.3-10.0 | ~20-25 | **-60%** |
| TTFT (6K ctx) | 10-12s | ~4-5s | **-60%** |
| Answer quality | Structured, cited | Shorter, less structured | **+Better** |
| Context adherence | High (citations) | Medium | **+Better** |

## Findings

### Positives
1. **Pipeline stability** — 0 errors across 3 sessions, all stages functioning correctly
2. **Retrieval quality** — Score-gap filter effectively prunes irrelevant passages (Session 2: 15→3)
3. **Answer quality** — Well-structured, Vietnamese fluent, proper citations [1]-[5]
4. **Context adherence** — Answers strictly from provided context, no hallucination observed

### Concerns
1. **Slow inference** — 8-10 TPS on CPU, TTFT 4-12s depending on context
2. **Token limit hit** — Session 1 exhausted 1500 max_tokens → consider dynamic max_tokens
3. **Reranker overhead** — 6-7s consistent across sessions → acceptable but significant % of retrieval
4. **Long generation** — Session 1 took 150s (2.5 min) — UX concern for streaming

### Recommendations
1. **Reduce max_tokens** for Gemma 4 E2B to 800-1000 — model generates quality answers in fewer tokens
2. **Keep Qwen 1.5B as default** for speed-sensitive use cases (2-3x faster)
3. **Use Gemma 4 E2B** when answer quality > speed (complex questions, formal context)
4. **Consider context_length tuning** — TTFT scales linearly, smaller context = faster first token

## Unresolved Questions
- E4B performance unknown (download failed, not tested)
- Memory usage not captured (all show 0.0MB — instrumentation gap?)
- Would reducing n_ctx from 32768 to 8192 improve TTFT significantly?
