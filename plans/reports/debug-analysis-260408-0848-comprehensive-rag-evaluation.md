# RAG Debug Session Analysis — Comprehensive Evaluation
**Date:** 2026-04-08 | **Sessions analyzed:** 17 (5 today, 7 yesterday, 5 old)
**Analyst:** debugger agent

---

## 1. Executive Summary

- **Overall answer quality: 71% GOOD / 12% PARTIAL / 18% WRONG** across 17 sessions
- **Root cause of 2/3 WRONG answers (old sessions):** Old prompt template (v1.0 + system_prompt_vi_v6.txt) lacked sufficient anti-hallucination constraints; LLM hallucinated unrelated content despite correct retrieval
- **Root cause of 1/3 WRONG answer (today 08:39):** Typo in query (`giàng` → `giảng`) bypassed `filter_context_by_query_intent` (exact string match only); reranker retrieved irrelevant passages (score 0.26 max); `RERANKER_MIN_PASSAGES=3` guarantee forced those low-confidence passages into context; LLM hallucinated from training memory
- **Post-fix (yesterday afternoon + today) quality improved to ~88% GOOD** — prompt overhaul (`qa_vi_qwen_rag` template) eliminated the old hallucination pattern
- **Critical performance regression today vs yesterday:** avg total time 47.2s vs 25.0s (+89%) — chucdanh KB questions generate much longer answers (905 tokens max) causing gen time explosion
- **Reranking bottleneck: ~7s/query** consistently — single biggest latency component before generation
- **Session 16:23 had TTFT=0.23s / total=10.4s** — LLM cache hit, proves caching works and is worth maximizing

---

## 2. Session Summary Table

| # | Group | Time | Question (truncated) | KB | Top Rerank | Passages | Gen(s) | TPS | Total(s) | Quality |
|---|-------|------|---------------------|-----|-----------|---------|--------|-----|---------|---------|
| 1 | today | 08:32 | khi nào thì đạt được chức danh giảng viên chính? | chucdanh | 0.807 | 4 | 38.1 | 12.69 | 46.0 | GOOD |
| 2 | today | 08:33 | điều kiện giảng viên chính là gì? | chucdanh | 0.972 | 5 | 63.6 | 14.23 | 71.5 | GOOD (VERBOSE) |
| 3 | today | 08:35 | kỹ sư chính cần điều kiện thế nào? | chucdanh | 0.996 | 4 | 29.3 | 13.63 | 37.1 | GOOD |
| 4 | today | 08:36 | giảng viên chính cần điều kiện gì? | chucdanh | 0.976 | 5 | 34.3 | 12.91 | 42.1 | GOOD |
| 5 | today | 08:39 | **giàng** viên ngạch khởi đầu cần điều kiện gì? | chucdanh | 0.260 | 5 | 32.0 | 12.34 | 39.1 | **WRONG** |
| 6 | yest. | 16:02 | bao nhiêu điểm thì kết quả học tập là khá? | quychedaotao | 0.950 | 3 | 21.2 | 10.81 | 29.7 | PARTIAL |
| 7 | yest. | 16:23 | kết quả học tập khá thì thang điểm thế nào? | quychedaotao | 0.947 | 3 | 2.6 | 17.14 | 10.4 | GOOD (cached) |
| 8 | yest. | 17:25 | khi nào phải thi lại, học lại? | quychedaotao | 0.870 | 4 | 30.1 | 12.81 | 38.0 | GOOD |
| 9 | yest. | 17:38 | Trưởng Phòng Đào tạo có trách nhiệm gì? | quychedaotao | 0.995 | 3 | 14.3 | 12.83 | 20.3 | GOOD |
| 10 | yest. | 17:40 | giảng viên có trách nhiệm gì? | quychedaotao | 0.833 | 4 | 25.5 | 15.08 | 31.3 | GOOD |
| 11 | yest. | 17:42 | khi nào thì học viên được xét tốt nghiệp? | quychedaotao | 0.948 | 4 | 20.7 | 14.92 | 28.1 | GOOD |
| 12 | yest. | 17:50 | khi nào được miễn điều kiện ngoại ngữ? | chucdanh | 0.968 | 3 | 12.1 | 11.46 | 17.2 | GOOD |
| 13 | old | 09:53 | kết quả học tập khá thì thang điểm thế nào? | quychedaotao | 0.947 | 3 | 9.1 | 9.42 | 16.8 | **WRONG** |
| 14 | old | ~09:56 | bao nhiêu điểm thì kết quả học tập là khá? | quychedaotao | 0.950 | 3 | 12.3 | 12.96 | 20.1 | **WRONG** |
| 15 | old | ? | khi nào phải thi lại? | quychedaotao | 0.672 | 3 | 21.7 | 15.96 | 29.6 | PARTIAL |
| 16 | old | ? | khi nào học viên bị lưu ban? | quychedaotao | 0.987 | 3 | 15.9 | 16.41 | 22.3 | GOOD |
| 17 | old | ? | khi nào bị buộc thôi học? | quychedaotao | 0.971 | 2 | 12.0 | 17.46 | 19.7 | GOOD |

---

## 3. Answer Quality Deep-Dive

### WRONG answers

**Sessions 13 & 14 (old, pre-fix):**
- Both had CORRECT retrieval (top rerank scores 0.947–0.950, relevant passages retrieved)
- Session 13 answered: *"Không có thông tin về điều kiện/tiêu chuẩn chức danh giảng viên chính"* — complete non-answer
- Session 14 answered with `giảng viên chính` conditions (bằng cấp, thời gian, ngoại ngữ, thành tích) when asked about `kết quả học tập khá`
- Both used old prompt (v1.0 + system_prompt_vi_v6.txt), overhead ~650 chars vs current ~130 chars
- **Root cause:** Old template had weaker hallucination guard; `vi-qwen2-1.5b-rag` model confused active context with training memory. The new `qa_vi_qwen_rag` template (commit `24c722d`) fixed this — identical questions answered correctly in sessions 6 & 7.

**Session 5 (today, 08:39):**
- Query: `giàng viên ngạch khởi đầu` (typo: `giàng` instead of `giảng`)
- Reranker retrieved: đạo diễn sân khấu (0.260), nhạc trưởng (0.108), biên tập viên (0.162) — completely irrelevant
- `filter_context_by_query_intent` did NOT filter because typo `giàng viên` ≠ exact match `giảng viên`
- `RERANKER_MIN_PASSAGES=3` guarantee forced 3 low-score passages into context
- LLM generated `giảng viên chính` conditions (likely from training memory, NOT from context)
- Correct answer should have been conditions for `giảng viên` entry rank (ngạch V.07.01.22)
- **Root cause:** Typo robustness is absent; intent filter uses exact string matching only

### PARTIAL answers

**Session 6 (yesterday, 16:02):**
- Q: `bao nhiêu điểm thì kết quả học tập là khá?`
- Answer included LaTeX formula explanation (`\[ A = \frac{...} \]`) before the actual answer
- Correct info was present but buried: "Loại khá: Từ 7,00 đến 7,99 điểm"
- Same question 21 minutes later (session 7) gave clean 2-line answer (from cache)
- **Root cause:** Template doesn't constrain when to include formulas; 16:02 session was full generation while 16:23 was a cache hit

**Session 15 (old, `khi nào phải thi lại?`):**
- Answer included conditions for attending class (học tập 80% trở lên) that are PRE-conditions, not the thi lại trigger
- Mixing prerequisites with thi-lại conditions in same answer
- **Root cause:** Context contained adjacent passages; LLM did not discriminate correctly

### GOOD answers with notes

- Session 2 (08:33, 905 tokens): Comprehensive but verbose; repeats overlapping conditions from multiple điều luật. The `qa_vi_qwen_rag` "Nếu có nhiều nguồn, tổng hợp thành 1 câu trả lời chung" rule is not fully respected here.
- Sessions 9 & 10 (trách nhiệm): Well-structured, citation-heavy, appropriate length.
- Session 12 (miễn ngoại ngữ): Concise, 3 bullet points, correct.

---

## 4. Retrieval & Reranking Analysis

### Score distribution by group

| Group | Avg top-1 score | Avg retrieved | Low-score sessions (<0.5) |
|-------|----------------|---------------|--------------------------|
| today | 0.80 | 5.2 | 1 (08:39 typo: 0.260) |
| yesterday | 0.93 | 3.4 | 0 |
| old | 0.91 | 2.8 | 1 (khi nào thi lại: 0.672) |

### Score-gap filter behavior
- Commit `24c722d` added content-aware dedup (by `article_number`) to `rerank_passages()`
- Session 2 (08:33): 12 passages input → 5 output (dedup working, high scores cluster 0.824–0.987)
- Session 4 (08:36): 12 passages input → 5 output (similar pattern)
- The score-gap CLUSTER filter described in commit message is NOT in the debug traces — appears to have been omitted from `pipeline_executor.py` or is applied inside `context.py`

### `RERANKER_MIN_PASSAGES=3` behavior
- Correct design intent: guarantee context even for niche questions
- **Failure mode:** When top score < 0.3 (typo/ambiguous query), forces irrelevant passages → LLM hallucination
- Evidence: session 5 — 3 passages with max score 0.260 all from unrelated chức danh categories

### `RERANKER_MIN_SCORE=0.05` (from .env)
- Code default is 0.2, .env overrides to 0.05
- Comment in .env: "giảm từ 0.15 → tránh lọc quá mạnh"
- At 0.05, practically all passages pass the threshold; the min_score filter is nearly disabled
- **Effective filter is `MIN_PASSAGES=3` with top-k, not the score threshold**

---

## 5. Context Formatting Analysis

| Metric | today (chucdanh) | yesterday (quychedaotao) |
|--------|-----------------|------------------------|
| Avg context chars | 6,895 | 4,352 |
| Avg passages | 4.6 | 3.4 |
| Prompt overhead | ~129 chars | ~138 chars |
| Max context | 7,431 (S1) | 6,806 (S8) |

- **chucdanh KB produces larger contexts** — each điều luật for chức danh is longer than a quy chế regulation passage
- Context compression (commit `b54bac6`) is active — passages are sent as-is with token limit enforcement
- Template overhead has shrunk dramatically: old=~650 chars, current=~130 chars (new template no base_sys)
- `context_passages_count` accurately reflects what LLM sees: 2–5 passages

---

## 6. LLM Generation Analysis

### Performance metrics

| Metric | today | yesterday | old |
|--------|-------|-----------|-----|
| Avg gen time | 39.5s | 15.5s | 14.2s |
| Avg TPS | 13.16 | 13.58 | 14.24 |
| Avg tokens | 525 | 242 | 212 |
| Avg TTFT | 6.69s | 3.95s | 4.84s |
| Avg total time | 47.2s | 25.0s | 21.7s |

### Key findings

**1. Today is 89% slower than yesterday** — NOT due to TPS degradation (13.16 vs 13.58, similar) but due to generating 2.2x more tokens (525 vs 242). The chucdanh KB has more complex multi-condition answers. Session 2 (905 tokens / 3060 chars / 71.5s) is the outlier.

**2. TTFT is high:** avg 6.69s today. TTFT correlates with `prompt_length` (longer prompt → more tokens to process before first token output). Sessions with shorter context (17:38: 2785 chars → TTFT=2.87s) confirm this.

**3. Cache effectiveness:** Session 7 (16:23) TTFT=0.23s, total=10.4s for 44 tokens — strong cache hit. Same question 21 min earlier (session 6) took 29.7s. Caching eliminates 65% of total latency.

**4. Verbosity issue:** Session 2 generated 905 tokens for "điều kiện giảng viên chính" — the answer lists conditions from multiple overlapping điều luật without synthesis. Template instruction "KHÔNG lặp nội dung giữa các nguồn" is not being followed.

**5. Formula injection (session 6):** When context contains LaTeX-like formulas, the 1.5B model includes them verbatim. Not a hallucination but reduces answer clarity for the user's simple question.

---

## 7. Performance Metrics

```
TTFT breakdown (average):
  Reranking time:    7.0s  (largest single step — BGE cross-encoder CPU)
  TTFT itself:       5.9s  (prompt prefill, proportional to prompt_length)
  Total gen time:   27.5s  (token-by-token generation at ~13 TPS)
  Total end-to-end: 37.0s  (all sessions avg, excl. old)

Reranking timing:
  Today:     7.19–7.28s  (15 candidates, batch_size=8)
  Yesterday: 4.50–7.84s  (cache warming effect visible)
  Old:       6.99–7.27s

TPS range: 9.42–17.46 (CPU-bound, single core, affected by thermal/load)
Best cached: 17.14 TPS (16:23, cache hit)
Worst: 9.42 TPS (old session 13, cold start)
```

---

## 8. Issues Found (Ranked by Priority)

### HIGH — Issue 1: Typo/Misspelling Bypasses Intent Filter

**Problem:** `filter_context_by_query_intent` in `core/context.py` uses exact string matching (`"giảng viên" in query_lower`). A single-character typo (`giàng` vs `giảng`) causes complete bypass, allowing irrelevant passages through.

**Evidence:** Session 5 (08:39) — max rerank score 0.260, passages about đạo diễn/nhạc trưởng/biên tập viên; LLM hallucinated answer.

**Root cause:** `core/context.py:38` — `query_says_giang_vien = "giảng viên" in query_lower` → exact match only. No fuzzy/phonetic normalization.

**Fix proposal:**
```python
# core/context.py, line ~38-45
# Add normalized matching alongside exact:
import unicodedata

def _normalize_vi(text: str) -> str:
    """Strip diacritics for fuzzy matching."""
    nfd = unicodedata.normalize('NFD', text)
    return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn').lower()

query_norm = _normalize_vi(query_lower)
query_says_giang_vien = "giảng viên" in query_lower or "giang vien" in query_norm
```
Additionally add a low-confidence guard in `rerank_passages()` at `core/pipeline_executor.py:352`:
```python
# After min_passages expansion, add quality gate:
MAX_ACCEPTABLE_SCORE = 0.15
if sorted_all and sorted_all[0].get('rerank_score', 0) < MAX_ACCEPTABLE_SCORE:
    # All passages are very low confidence — signal LLM to say "not found"
    # by injecting a warning passage or returning empty list with fallback
    rag_logger.warning("RERANK", f"All passages below quality threshold ({sorted_all[0].get('rerank_score',0):.3f})")
```
**Priority:** HIGH — causes hallucinated answers on typo input

---

### HIGH — Issue 2: TTFT 5–8s on chucdanh KB (Poor UX)

**Problem:** Users wait 5–8 seconds before seeing first token. Streaming is useless if TTFT is this high.

**Evidence:** Today sessions — TTFT avg 6.69s. Session 2: 6.02s TTFT + 63.6s gen = 71.5s total.

**Root cause:** Two factors:
1. Large prompt (7000+ chars) → LLM must process all tokens before generating first output
2. Reranking 7s (BGE cross-encoder on CPU, batch=8, 15 candidates) adds to retrieval phase

**Fix proposals:**
1. **Reduce context size for chucdanh:** Current passages avg 1,400–1,800 chars each. Implement passage compression (already in `b54bac6`) more aggressively — target 800–1000 chars/passage for chucdanh. This would cut context from 7000 chars → ~4000 chars, reducing TTFT by ~2s.
2. **Reduce fetch_top_k for well-ranked queries:** `routes/ask.py:104` — `fetch_top_k = min(req.top_k * 3, 15)`. When top-k=5, we're reranking 15 candidates. Use dynamic sizing: if top-1 rerank score > 0.9, skip reranking of remaining candidates.
3. **Rerank cache warmup:** First query to a KB incurs cold rerank. Pre-warm cache on startup with common questions.

**Priority:** HIGH — 40–70s total response time is unacceptable for a web assistant

---

### MEDIUM — Issue 3: Verbosity on chucdanh Conditions Questions

**Problem:** Session 2 generated 905 tokens (3060 chars) for "điều kiện giảng viên chính" — ~8 minutes of reading. The template instruction "KHÔNG lặp nội dung giữa các nguồn" is not being followed for overlapping điều luật.

**Evidence:** Sessions 2 & 4 both ask about `giảng viên chính` conditions. Session 4 (same question) gave 443 tokens / 1449 chars — 2x more concise. The difference: session 4 had 5 very high-score passages (0.994, 0.992, 0.990) that the topic dedup may have processed differently.

**Root cause:** `qa_vi_qwen_rag` template constraint on "Thành tích" section (≤1 dòng ngắn gọn) was added in `24c722d` but only covers one section. The rest of the conditions (bằng cấp, thời gian, ngoại ngữ) can still be repeated from multiple passages.

**Fix proposal:** Strengthen `qa_vi_qwen_rag` template in `prompts/templates.yaml`:
```yaml
system: |
  ...
  GIỚI HẠN ĐỘ DÀI: Tối đa 400 chữ. Nếu có nhiều nguồn nói cùng điều kiện, chỉ liệt kê MỘT LẦN.
```
Alternatively, add `max_tokens` cap to 400 for chucdanh KB in `routes/ask.py`.

**Priority:** MEDIUM — quality issue, not breaking

---

### MEDIUM — Issue 4: Formula Noise in Simple Numeric Answers

**Problem:** Session 6 (16:02) — Q: "bao nhiêu điểm thì kết quả học tập là khá?" → LLM included full LaTeX formula explanation before giving the 2-number answer (7.00–7.99).

**Evidence:** Session 6 answer: 622 chars including `\[ A = \frac{...} \]` formula. Session 7 (cached): 136 chars, direct and correct.

**Root cause:** Context passage (Điều 10) contains the formula and grading scale in the same chunk. LLM faithfully reproduces formula because it's in context and not instructed otherwise.

**Fix proposal:**
1. **Chunking fix (long-term):** Split Điều 10 into separate chunks: one for formula, one for grading scale. File: `data/quychedaotao/` — re-index after split.
2. **Template addition (short-term):** Add to `qa_vi_qwen_rag` system: `CẤM giải thích công thức tính toán khi câu hỏi chỉ hỏi kết quả số.`

**Priority:** MEDIUM — degrades UX, answer is still correct

---

### LOW — Issue 5: Old Sessions Used Weak Prompt Template

**Problem:** Sessions 13 & 14 (old, pre-fix) produced hallucinated answers despite correct retrieval.

**Evidence:** Old prompt overhead ~650 chars vs current ~130 chars; same questions answered correctly post-fix (sessions 6 & 7).

**Status:** RESOLVED by commit `24c722d` (new `qa_vi_qwen_rag` template). No action needed for production.

**Recommendation:** Archive old sessions; set Old/ as baseline for regression testing only.

**Priority:** LOW — already fixed

---

### LOW — Issue 6: RERANKER_MIN_SCORE=0.05 Too Permissive

**Problem:** `.env` sets `RERANKER_MIN_SCORE=0.05` — effectively disabling score threshold filtering. All passages with score > 0.05 pass (virtually everything).

**Evidence:** Session 5 — passages with scores 0.108, 0.162 passed (sân khấu/nhạc trưởng content).

**Root cause:** Was deliberately lowered from 0.15 to avoid over-filtering. But without score threshold, the only guard is `MIN_PASSAGES=3` quantity guarantee.

**Fix proposal:** Keep 0.05 as minimum BUT add a "relevance warning" mechanism: when max score < 0.3, inject a meta-instruction into the prompt: `[NOTE: độ tin cậy retrieval thấp - trả lời chỉ nếu thông tin rõ ràng trong ngữ cảnh]`

**Priority:** LOW — interacts with Issue 1; fixing Issue 1 (typo detection) is higher priority

---

## 9. Recommendations & Action Items

### Immediate (1–2 days)

1. **Fix typo robustness in `core/context.py:38–45`** — normalize diacritics before intent matching. Add fuzzy match for common Vietnamese homoglyphs (`à/ả/ã/á/ạ` vs `a`, etc.). ETA: 30 min.

2. **Add low-confidence guard in `rerank_passages()`** — when max rerank score < 0.2, return empty context + fallback message instead of forcing irrelevant passages. `core/pipeline_executor.py:348–358`. ETA: 1h.

3. **Reduce max_tokens for chucdanh simple queries** — detect in `routes/ask.py` if query is short/simple (< 50 chars, no "danh sách" keyword) → cap `max_tokens=500`. Currently session 2 hit 905 tokens with no cap. ETA: 30 min.

### Short-term (3–7 days)

4. **Re-chunk Điều 10 (quychedaotao)** — split formula section from grading scale section. Rebuild index for quychedaotao. Files: `data/quychedaotao/`, `index_and_run.py --build-index`.

5. **Add diacritics normalization utility to `core/`** — reusable for query preprocessing, intent detection, and search. `core/text_utils.py` (create new).

6. **Reduce fetch_top_k for high-confidence queries** — in `routes/ask.py:104`, after initial search, if top-1 score > 0.95 at hybrid stage, set `fetch_top_k = max(req.top_k, 5)` instead of `req.top_k * 3`. Saves 2–3 seconds of reranking.

### Long-term

7. **Add query spell-checking / correction layer** — before hybrid_search, normalize common typos using a Vietnamese spell checker or simple edit-distance correction against KB vocabulary. Could use BM25 index itself as vocabulary source.

8. **Strengthen cache policy** — session 7 (16:23) showed 65% latency reduction via cache. Add proactive cache warming for top-20 FAQ questions at startup. `core/cache.py`.

9. **Monitor verbosity metric** — add alert when `tokens_generated > 600` for single-answer queries. Log to `rag_logger.track_metric("answer_verbose", ...)`.

---

## 10. Performance Comparison: Old vs Yesterday vs Today

| Metric | Old (pre-fix) | Yesterday (post-fix) | Today |
|--------|--------------|---------------------|-------|
| Quality | 60% GOOD | 86% GOOD | 80% GOOD |
| Avg total time | 21.7s | 25.0s | 47.2s |
| Avg gen time | 14.2s | 15.5s | 39.5s |
| Avg TPS | 14.24 | 13.58 | 13.16 |
| Avg tokens | 212 | 242 | 525 |
| Avg TTFT | 4.84s | 3.95s | 6.69s |
| Prompt overhead | ~640 chars | ~138 chars | ~132 chars |

**Note:** Today's slower performance is purely due to chucdanh KB generating longer answers (conditions lists). Same TPS, much more tokens. Not a regression in model speed.

---

## 11. Unresolved Questions

1. **Why does session 5 (08:39) show `output_passages_count=5`** when the logic should only return 3 (min_passages=3 after expansion from 1)? The `passages` field in the debug trace captures the INPUT passages (all 15 with scores), but `output_passages_count=5` is inconsistent with the algorithm. Either `RERANKER_MIN_PASSAGES` was dynamically overridden, or there's a code path not visible in the trace.

2. **Is the score-gap CLUSTER filter (from commit `24c722d` description) actually implemented?** The commit message says "Add score-gap clustering filter in pipeline_executor.py" but `grep -rn "score_gap\|cluster"` found only 1 comment line (no implementation). Either it was merged into a different mechanism or the feature description was aspirational.

3. **What is the correct answer for "giảng viên ngạch khởi đầu"?** The KB `chucdanh` should contain conditions for entry-level giảng viên (V.07.01.22 or similar). If not indexed, this is a KB coverage gap rather than a retrieval failure.

4. **Session 16:23 (TTFT=0.23s, 44 tokens):** Which cache layer fired — LLM KV cache, canonical QA cache, or response cache? The question `kết quả học tập khá thì thang điểm thế nào?` appeared in old sessions too. Confirming the cache type matters for sizing the warmup strategy.

5. **`TOP_K_DEFAULT=7` in .env** — but all sessions show `top_k=5`. Is the default being overridden by the frontend, or is there a discrepancy between env default and request parameter default?
