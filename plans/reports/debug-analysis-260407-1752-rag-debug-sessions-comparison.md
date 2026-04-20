# RAG Debug Sessions — Before vs After Prompt Fix
**Date:** 2026-04-07 | **Analyst:** debugger agent  
**Sessions analyzed:** 5 OLD (09:49–14:08) + 7 NEW (16:02–17:50)  
**Model:** vi-qwen2-1.5b-rag-q4_k_m.gguf | **Platform:** CPU-only Windows

---

## Executive Summary

- **Root cause of OLD bias confirmed**: OLD template carried ~630-char overhead vs NEW's ~130-char overhead — a delta of ~500 chars. This overhead was the few-shot "giảng viên chính" example injected into every prompt regardless of KB or question topic.
- **Bias eliminated in NEW sessions**: OLD-2 ("kết quả học tập khá") answered "không có thông tin về tiêu chuẩn chức danh giảng viên chính" — a wrong answer from wrong KB. NEW-2 (same question, same KB, same context) answered correctly: "7.00–7.99 điểm, không có học phần thi lại."
- **Retrieval pipeline is healthy**: Reranker consistently finds relevant chunks (top scores 0.87–0.99 for on-topic questions). Hybrid fusion working correctly on both KBs.
- **NEW sessions show correct answers across all 7 queries** — diverse topics (graduation, lecturer duties, head of training department, foreign language exemption) answered accurately.
- **Remaining concern**: NEW-1 ("bao nhiêu điểm thì kết quả học tập là khá?") response includes formula explanation (~229 tokens, 21s gen time) vs NEW-2 same-intent question answered in 44 tokens, 2.6s — answer quality varies with phrasing. One partial answer (OLD-1 "thi lại" answered conditions for sitting exam, not directly "khi nào thi lại").

---

## Session-by-Session Analysis

### OLD Sessions (before prompt fix)

| # | Time | Question | KB | Top Rerank | Answer Quality | Bias? |
|---|------|----------|----|-----------|----------------|-------|
| OLD-1 | 09:49 | khi nào phải thi lại? | quychedaotao | 0.672 | Partially correct — lists dự thi conditions, not thi lại trigger directly | No |
| OLD-2 | 09:53 | kết quả học tập khá thì thang điểm thế nào? | quychedaotao | 0.947 | **WRONG** — "không có thông tin về tiêu chuẩn giảng viên chính" | **YES** |
| OLD-3 | 14:03 | khi nào học viên bị lưu ban? | quychedaotao | 0.987 | Correct — 4 conditions listed with article refs | No |
| OLD-4 | 14:05 | khi nào bị buộc thôi học? | quychedaotao | 0.971 | Correct — 4 conditions, precise article citations | No |
| OLD-5 | 14:08 | bao nhiêu điểm thì kết quả học tập là khá? | quychedaotao | 0.950 | **WRONG** — answered Thạc sĩ/NCKH/bài báo (chức danh content) | **YES** |

### NEW Sessions (after prompt fix)

| # | Time | Question | KB | Top Rerank | Answer Quality | Bias? |
|---|------|----------|----|-----------|----------------|-------|
| NEW-1 | 16:02 | bao nhiêu điểm thì kết quả học tập là khá? | quychedaotao | 0.950 | Correct but verbose — includes formula + range 7.00–7.99 | No |
| NEW-2 | 16:23 | kết quả học tập khá thì thang điểm thế nào? | quychedaotao | 0.947 | Correct, concise — "7.00–7.99, không thi lại" | No |
| NEW-3 | 17:25 | khi nào phải thi lại, học lại? | quychedaotao | 0.875 | Correct — học bù/thi lại/lưu ban conditions, comprehensive | No |
| NEW-4 | 17:37 | Trưởng Phòng Đào tạo có trách nhiệm, quyền hạn gì? | quychedaotao | 0.995 | Correct — specific duties enumerated | No |
| NEW-5 | 17:40 | giảng viên có trách nhiệm gì? | quychedaotao | 0.833 | Correct — 8 distinct responsibilities listed | No |
| NEW-6 | 17:41 | khi nào học viên được xét tốt nghiệp? | quychedaotao | 0.948 | Correct — 3 conditions + edge cases (kỷ luật, ngoại ngữ) | No |
| NEW-7 | 17:50 | khi nào được miễn điều kiện ngoại ngữ? | chucdanh | 0.968 | Correct — 5 exemption conditions listed | No |

**Bias rate: OLD = 2/5 (40%) | NEW = 0/7 (0%)**

---

## Before vs After Comparison

### Template Overhead (proof of fix)

| Session | Context Length | Prompt Length | Overhead | Template |
|---------|---------------|---------------|----------|----------|
| OLD-2 | 4,289 chars | 4,940 chars | **651** | Few-shot biased |
| NEW-2 | 4,289 chars | 4,427 chars | **138** | Clean |
| OLD-5 | 4,289 chars | 4,939 chars | **650** | Few-shot biased |
| NEW-1 | 4,289 chars | 4,426 chars | **137** | Clean |

The ~513-char reduction in overhead is the removed "giảng viên chính" few-shot example. Same context, same question → different answer solely due to template change.

### Answer Quality: Critical Comparison

**Question: "kết quả học tập khá thì thang điểm thế nào?" (quychedaotao KB)**

- OLD-2: *"không có thông tin cụ thể về điều kiện/tiêu chuẩn chức danh 'giảng viên chính'"* — **completely off-topic, wrong KB domain leaked into answer**
- NEW-2: *"Điểm trung bình toàn khóa đạt từ 7,00 đến 7,99 điểm. Không có học phần nào phải thi lại."* — **accurate, direct**

**Question: "bao nhiêu điểm thì kết quả học tập là khá?" (quychedaotao KB)**

- OLD-5: *"1. Bằng cấp: Thạc sĩ trở lên / 2. Thời gian: 6 năm / 3. Ngoại ngữ: Bậc 3..."* — **chức danh answer injected by few-shot**
- NEW-1: Explains formula + "Loại khá: 7,00–7,99 điểm" — **correct, slightly verbose**

---

## Retrieval Pipeline Assessment

**Hybrid Search:**
- Fusion alpha=0.85, BM25 boost=0.5 — consistent across all sessions
- Top fusion scores: 0.88–0.93 for focused queries; 1.65 outlier for NEW-5 ("giảng viên" query on quychedaotao) — BM25 over-scored keyword match, still retrieved correct passages
- Pool: 79 chunks (quychedaotao), 88 candidates from 108 (chucdanh) — reasonable pool sizing

**Reranker (BGE cross-encoder):**
- Input: 15 candidates consistently → Output: 2–4 passages after score-gap filter
- Top scores: 0.672–0.995 — well-calibrated for topic relevance
- Score drop-off detection working: NEW-7 (chucdanh) score 0.968 vs #2 at 0.004 — filter correctly cut to 1 high-confidence chunk, saved context space
- Rerank time: 4.4–7.7s (avg OLD: 6.78s, NEW: 6.24s) — consistent, no degradation

**Score-gap filter behavior:**
- OLD-4 (buộc thôi học): output=2 passages (score 0.971, 0.204) — aggressive cutoff, answer still correct
- NEW-3 (thi lại học lại): output=4 passages (scores 0.875, 0.87, 0.64, 0.054) — broader context needed, system correctly retained more

---

## LLM Response Quality Assessment

**NEW sessions — quality assessment:**

| Session | Tokens | Quality Issues |
|---------|--------|----------------|
| NEW-1 | 229 | Over-explains formula; could be 50 tokens. Correct facts. |
| NEW-2 | 44 | Concise, accurate. Best response in dataset. |
| NEW-3 | 386 | Comprehensive — covers học bù/thi lại/học lại/lưu ban. Good for complex Q. |
| NEW-4 | 183 | Correct, structured. |
| NEW-5 | 384 | 8 responsibilities — thorough, accurate. |
| NEW-6 | 309 | Accurate with edge cases (kỷ luật, ngoại ngữ). Adds value. |
| NEW-7 | 139 | Correct 5 conditions. Concise. |

**OLD sessions — quality issues:**

| Session | Issue |
|---------|-------|
| OLD-1 | Answers điều kiện dự thi instead of điều kiện thi lại — partial answer |
| OLD-2 | **WRONG** — few-shot bias forced "giảng viên chính" framing |
| OLD-3 | Ends with "Nếu cần thông tin chi tiết hơn về chức danh..." — residual bias bleed-through in closing sentence |
| OLD-4 | Correct |
| OLD-5 | **WRONG** — listed chức danh standards |

---

## Performance Metrics Summary

| Metric | OLD avg | NEW avg | Delta |
|--------|---------|---------|-------|
| Generation time | 14.19s | 18.07s | +3.88s (+27%) |
| Tokens/sec | 14.44 | 13.58 | -0.86 (-6%) |
| Time to first token | 4.84s | 3.96s | -0.88s (-18%) |
| Rerank time | 6.78s | 6.24s | -0.54s (-8%) |
| Tokens generated | 212.2 | 239.1 | +26.9 (+13%) |
| Top rerank score | 0.91 | 0.93 | +0.02 |

**Notes:**
- Higher gen_time in NEW is explained by longer answers (239 vs 212 tokens) — rate (tps) is comparable
- TTFT improved 18% in NEW — likely coincidence of question complexity mix, not structural
- NEW-2 outlier: 2.57s gen time, 44 tokens — shows model CAN be fast when answer is short
- NEW-3 outlier: 30s gen time, 386 tokens — complex multi-part question

---

## Remaining Issues & Recommendations

### Issue 1: Answer verbosity inconsistency (NEW-1)
**Evidence:** Same question "bao nhiêu điểm khá?" → 44 tokens (NEW-2) vs 229 tokens (NEW-1). Phrasing difference triggers different generation path.  
**Recommendation:** Add `max_tokens` guidance in prompt for factual lookup questions, or tune temperature (currently 0.1 — already low). Low priority.

### Issue 2: Partial answer for "thi lại" (OLD-1 — same issue may recur in NEW)
**Evidence:** OLD-1 answer lists điều kiện dự thi (attendance, grades) instead of directly answering "khi nào thi lại" (when retake triggered). Rerank scores were low (0.672 top) — marginal retrieval.  
**Recommendation:** Verify the thi lại query against NEW-3 ("khi nào phải thi lại, học lại?") — NEW-3 answered correctly with 4 passages and score 0.875. The question phrasing matters. Consider query expansion for ambiguous short queries.

### Issue 3: Residual bias bleed in OLD-3 closing sentence
**Evidence:** OLD-3 ends with "Nếu cần thông tin chi tiết hơn về các tiêu chuẩn chức danh cụ thể..." despite correct body answer. The few-shot example influenced generation closure even when body was correct.  
**Status:** Fixed by prompt change — not seen in any NEW session.

### Issue 4: No prompt content in traces
**Evidence:** `llm_generation` trace only logs `prompt_length`, not the actual prompt text. This limits post-hoc debugging of template issues.  
**Recommendation:** Add `system_prompt_hash` or `template_name` to the `llm_generation` trace so future template regressions are immediately identifiable without measuring character overhead.

### Issue 5: chucdanh KB only tested with 1 NEW session
**Evidence:** Only NEW-7 (ngoại ngữ exemption) tested against chucdanh. Bias vulnerability for chucdanh questions was the original symptom.  
**Recommendation:** Run 3–5 more chucdanh queries post-fix, including a quychedaotao question asked against chucdanh KB to verify cross-KB bias is gone in both directions.

---

## Unresolved Questions

1. Was OLD-2/OLD-5 bias caused by the few-shot example in the system prompt, or could it also be triggered by context retrieved from chucdanh KB being mixed in? (traces show KB=quychedaotao for both, so context contamination is unlikely — but not provable from traces alone since full context text is not logged)
2. NEW-1 verbose answer: is the formula content from the actual document or hallucinated? The formula looks plausible but should be cross-verified against the quychedaotao PDF.
3. TPS dropped from 14.44 → 13.58 — negligible but worth monitoring over more sessions to rule out thermal throttling on CPU.
