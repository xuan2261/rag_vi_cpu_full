# RAG Debug Session Analysis Report
**Date:** 2026-03-30
**Analyst:** debugger
**Queries:**
1. Q1 — `"điều kiện giảng viên chính là gì?"` (session `debug_1774833017262`)
2. Q2 — `"khi nào được miễn ngoại ngữ?"` (session `debug_1774833306579`)

---

## 1. Executive Summary

| Metric | Q1 (giảng viên chính) | Q2 (miễn ngoại ngữ) |
|---|---|---|
| Total duration | **59.75 s** | 16.29 s |
| Context length | **12,655 chars** | 2,855 chars |
| Context passages | **5 passages** | 3 passages |
| Tokens used | 554 | 141 |
| Answer length | **1,832 chars** | 443 chars |
| Retrieval time | 7.69 s | 4.45 s |
| LLM gen time | **50.89 s** | 10.82 s |
| TPS | 10.9 | 13.0 |
| Max tokens config | 1,024 | 1,024 |
| Template used | `qa_vi_qwen_rag` | `qa_vi_qwen_rag` |

**Core Problem (Q1):** Answer section "Thành tích hoạt động chuyên môn" verbatim-copies 4 long bullet points from the source document (~900 chars). The model did NOT summarize — it just reproduced raw text. Root cause is **too much context (12,655 chars from 5 similar articles) + no hard per-bullet length constraint in prompt.**

---

## 2. Pipeline Trace — Query 1: "điều kiện giảng viên chính là gì?"

### 2.1 Search Quality

**Query augmentation:**
```
điều kiện giảng viên chính là gì?
→ + điều kiện yêu cầu tối thiểu tiêu chuẩn cần có yêu cầu tiêu chuẩn cần có
    giảng viên giáo viên nhà giáo giảng dạy đứng lớp giảng viên chính
```

**FAISS top-5 scores:**
```
chunk 24: 0.562, chunk 30: 0.538, chunk 21: 0.495, chunk 23: 0.489, chunk 19: 0.538
```
→ Reasonable semantic scores, all concentrated in 0.49–0.56 range (no strong winner).

**BM25 top-5 scores:**
```
chunk 21: 41.81, chunk 24: 42.72, chunk 22: 41.32, chunk 23: 40.61
```
→ BM25 very homogeneous — all "giảng viên chính" articles score similarly.

**Hybrid fusion (alpha=0.85, bm25_boost=0.5):** Top-10 candidates selected from 90 total.

### 2.2 Reranking

| # | Passage | Reranker score |
|---|---|---|
| 1 | Điều 23. Giảng viên chính trường sĩ quan/ĐH | **0.9724** |
| 2 | Điều 17. Giảng viên chính Học viện QP | **0.9676** |
| 3 | Điều 26. Giảng viên chính trường cao đẳng | **0.9666** |
| 4 | Điều 32. Giáo viên chính trường TCCN | **0.9408** |
| 5 | Điều 29. Giáo viên chính trường QS quân khu | **0.9200** |
| 6 | Điều 22. Giảng viên trường sĩ quan/ĐH | 0.7402 |
| 7 | Điều 19. Giảng viên học viện chuyên ngành | 0.7258 |
| 8 | Điều 25. Giảng viên trường cao đẳng | 0.6826 |
| 9 | Điều 31. Giáo viên trường TCCN | 0.4789 |
| 10 | Điều 28. Giáo viên trường QS | 0.4133 |

**🔴 Critical Observation:** 5 passages were passed to LLM — ALL with very high reranker scores (0.92–0.97). The reranker correctly identifies all as relevant (they ARE about "giảng viên chính") but **cannot distinguish that only ONE is needed** for a concise answer. Context deduplication (`deduplicate_by_article_topic`) was **supposed to collapse** these but only removes chunks with *identical* article numbers — these are Điều 17, 23, 26, 29, 32 (all different numbers).

### 2.3 Context Passed to LLM

- **5 full passages** (each 2,000–4,000 chars raw)
- After `compress_passage(max_chars=3,000)`: each passage still up to 3,000 chars
- **Total context: 12,655 chars ≈ ~3,200 tokens**
- This is near `MAX_CONTEXT_TOKENS=4,096` limit but still below it → all 5 passed

**Each passage** contains its own complete version of "Thành tích hoạt động chuyên môn" with 4 nearly identical sub-bullets. The LLM then sees 4–5 versions of the same section and "averages" or copies one version fully.

### 2.4 LLM Response Analysis

```
Answer length: 1,832 chars | 554 tokens | 4 sections
```

Sections 1-3 (Bằng cấp, Thời gian, Ngoại ngữ): Concise, summarized ✅
Section 4 (Thành tích hoạt động chuyên môn): **VERBOSE** ❌

**Section 4 text (verbatim from answer):**
```
- Chủ trì tối thiểu 01 đề tài, công trình nghiên cứu khoa học hoặc tham gia tối thiểu
  02 đề tài, công trình nghiên cứu khoa học cấp cơ sở trở lên được nghiệm thu kết quả
  đạt yêu cầu và được ứng dụng trong thực tiễn đào tạo...  (~200 chars)

- Chủ trì biên soạn tối thiểu 01 hoặc tham gia tối thiểu 02 tài liệu, giáo trình,
  sách phục vụ đào tạo được in ấn, xuất bản và được đưa vào sử dụng...  (~180 chars)

- Có tối thiểu 02 bài báo khoa học hoặc các bài tham luận trong các hội thảo khoa học,
  kỷ yếu được công bố trên tạp chí...  (~250 chars)

- Hướng dẫn 02 học viên viết chuyên đề tiểu luận môn học, đề tài nghiên cứu khoa học...
  (~300 chars)
```

The last bullet (280+ chars) contains multiple OR-conditions in one long sentence — directly copied from source.

**Why is section 4 verbose?** The 4 sub-bullets of "Thành tích" are **already compact in the source** (each is one long sentence with specific counts). The LLM correctly includes all 4 but cannot simplify them further without losing legally-significant specifics (numbers, "tối thiểu", or-conditions). However, the problem is the **4th bullet specifically** which has multiple OR-clauses jammed into one sentence.

### 2.5 Prompt Template Used

Template: `qa_vi_qwen_rag`

**System prompt:**
```
Trợ lí tra cứu tài liệu Học viện Hải quân.
CHỈ dùng ngữ cảnh. KHÔNG bịa. CÔ ĐỌNG. Có [n] cuối mỗi ý.
CẤM mở đầu "Dựa trên...", CẤM câu kết thừa.
Nếu có nhiều nguồn, tổng hợp thành 1 câu trả lời chung. KHÔNG lặp nội dung giữa các nguồn.
```

**User prompt instruction:**
```
Nếu câu hỏi về điều kiện hoặc tiêu chuẩn chức danh, liệt kê đầy đủ các mục:
Bằng cấp, Thời gian giữ ngạch, Ngoại ngữ, Thành tích hoạt động chuyên môn. KHÔNG bỏ mục nào.
```

**Problem:** The instruction says "liệt kê đầy đủ" (list completely) for "Thành tích" but gives no instruction to **condense** or **limit** the number of sub-items. The model then lists all 4 sub-bullets verbatim.

---

## 3. Pipeline Trace — Query 2: "khi nào được miễn ngoại ngữ?"

### 3.1 Search Quality

**Query augmentation:**
```
khi nào được miễn ngoại ngữ?
→ + ngoại ngữ bậc khung 6 bậc tiếng anh bậc khung năng lực
```
→ Much shorter expansion → less noise in search.

**FAISS:** chunk 6 dominates with 0.525 (clear winner vs. 0.19–0.24 for next).
**BM25:** Spread across different chunks (8.18–8.25), none strongly relevant.

**Hybrid result:** chunk 6 (Điều 7) gets 0.906 — clearly dominant, 2.5× next best.

### 3.2 Reranking

| # | Passage | Reranker score |
|---|---|---|
| 1 | Điều 7. Miễn ngoại ngữ & CNTT | **0.8794** |
| 2 | Điều 76. Phương pháp viên văn hóa | 0.0011 |
| 3 | Điều 63. Quay phim cao cấp | 0.0008 |
| ... | other chunks | < 0.001 |

**✅ Excellent reranking:** Only 1 relevant passage (score 0.879 vs. 0.001 for others). Reranker correctly filtered down to 3 passages (min_passages=2 safety), LLM context = 2,855 chars only.

### 3.3 LLM Response Analysis

```
Answer length: 443 chars | 141 tokens | concise ✅
```

Answer correctly lists all 5 exemption cases from Điều 7. Clean, complete, concise. No verbosity issues. **This is the target quality level.**

---

## 4. Root Cause Analysis — Verbosity in Q1

### 4.1 Primary Cause: Structural Ambiguity at Chunk Level

Query "điều kiện giảng viên chính" matches **5 different articles** (Điều 17, 23, 26, 29, 32) — each for a different institution type (Học viện QP, trường sĩ quan/ĐH, cao đẳng, quân khu, TCCN). They all have near-identical structure:
- Same sections: Bằng cấp, Thời gian, Ngoại ngữ, Thành tích
- "Thành tích" section: Nearly identical 4 bullets across all articles (same legal requirements)

`deduplicate_by_article_topic` cannot deduplicate these because they have **different article numbers** (23, 26, 29...). It only deduplicates *same* article number.

### 4.2 Secondary Cause: "Thành tích" Section Not Compressible

Each bullet in "Thành tích hoạt động chuyên môn" already IS a compressed legal requirement. The model cannot reasonably abbreviate "Chủ trì tối thiểu 01 đề tài... hoặc tham gia tối thiểu 02 đề tài... cấp cơ sở trở lên được nghiệm thu..." without losing legal meaning. The problem isn't that the model is being lazy — it's that **the 4th bullet contains too many OR-clauses** which the 1.5B model strings into one long sentence.

### 4.3 Tertiary Cause: Context Too Large (12,655 chars)

With 5 passages × ~2,500 chars each, the model processes a very large context (12,655 chars → ~3,100 Vietnamese tokens). For a 1.5B model with `max_tokens=1,024`:
- This pushes TTFT to **20.4 seconds** (precomputing 12,655-char prompt)
- With large context, the model tends to **copy-paste** rather than synthesize
- Only 554 tokens output from 1,024 available, but 50.9 seconds generation time

### 4.4 Tertiary Cause: Prompt Doesn't Limit "Thành tích" Section Length

The prompt instructs "liệt kê đầy đủ ... Thành tích" but provides no guidance that the 4th bullet (which is already long with OR-clauses) should be further condensed.

---

## 5. Key Metrics Comparison

| | Q1 (verbose) | Q2 (concise) |
|---|---|---|
| FAISS top score | 0.562 | **0.525** |
| Reranker #1 score | 0.972 | **0.879** |
| Reranker gap (top vs 2nd) | 0.97 vs 0.94 → **small** | 0.88 vs 0.001 → **huge** |
| Passages after rerank | **5** | 3 (2 irrelevant) |
| Context chars | **12,655** | 2,855 |
| Context / answer ratio | 6.9x | **6.4x** |
| TTFT | **20.4 s** | 4.2 s |
| Answer verbosity issue | **Section 4 too long** | None |

**Key insight:** Q2 has a clear "winner" in retrieval (0.879 vs 0.001 gap). Q1 has multiple equally-relevant articles (0.92–0.97 reranker) with no clear single winner. This is the fundamental difference.

---

## 6. Specific Code Locations & Recommendations

### 6.1 [HIGH PRIORITY] Semantic Deduplication for Similar Articles

**File:** `core/context.py` → `deduplicate_by_article_topic()`

**Current behavior:** Only deduplicates chunks with the *same* article number.
**Problem:** Điều 17, 23, 26, 29, 32 all define "giảng viên chính" for different institution types — they have different numbers but almost identical content.

**Recommendation:** Add a "semantic topic" deduplication based on metadata labels:

```python
# In deduplicate_by_article_topic(), add topic-level dedup:
# If multiple articles share the same (role, rank, topic_section) signature,
# keep only the BEST one (highest rerank_score) per topic cluster.

def _get_topic_key(item: Dict) -> Optional[str]:
    """Generate topic key from role+rank metadata for cross-article dedup."""
    meta = item.get("meta", {})
    role = meta.get("role", "")
    rank = meta.get("rank", "")
    if role and rank and rank != "khac":
        return f"{role}_{rank}"  # e.g., "giang_vien_chinh"
    return None  # Don't dedup if no clear topic key
```

Then in `deduplicate_by_article_topic()`:
```python
# After article-number dedup, do role+rank topic dedup
topic_groups: Dict[str, List[int]] = {}
for idx, item in enumerate(ctx_items_after_article_dedup):
    tkey = _get_topic_key(item)
    if tkey:
        topic_groups.setdefault(tkey, []).append(idx)

for tkey, indices in topic_groups.items():
    if len(indices) > 1:
        # Keep best scoring + the one with lowest article number for variety
        best = max(indices, key=lambda i: ctx_items[i].get("rerank_score", 0.0))
        for idx in indices:
            if idx != best:
                # Mark for removal
                ...
```

**Expected effect:** Q1 would go from 5 passages → 1–2 passages → context 2,500–5,000 chars instead of 12,655 → faster, more concise.

### 6.2 [HIGH PRIORITY] Add Reranker Score Threshold Gap Filter

**File:** `core/pipeline_executor.py` → `rerank_passages()`

**Current behavior:** Returns top-k passages regardless of score spread.
**Recommendation:** When top-1 score >> top-2 score, be aggressive with filtering. When top scores are clustered (like Q1: 0.92–0.97), limit output to reduce redundancy:

```python
# After computing scores, check score clustering
if len(sorted_all) >= 2:
    top_score = sorted_all[0].get("rerank_score", 0)
    score_gap = top_score - sorted_all[1].get("rerank_score", 0)

    # If gap is small (clustered similar articles), reduce output to avoid redundancy
    # E.g., gap < 0.1 means all passages are equally "good" — pick fewer
    if score_gap < 0.05 and top_score > 0.85:
        # High-confidence clustered: reduce to 1-2 instead of 5
        effective_top_k = min(top_k, 2)
        out = sorted_all[:effective_top_k]
    else:
        out = sorted(filtered_passages, ...)[:top_k]
```

**Note:** This is aggressive — test carefully. Alternative: reduce default `top_k` from 5→3 for this case via config.

### 6.3 [MEDIUM] Prompt: Limit "Thành tích" Section Verbosity

**File:** `prompts/templates.yaml` → `qa_vi_qwen_rag.user`

**Current instruction:**
```
Nếu câu hỏi về điều kiện hoặc tiêu chuẩn chức danh, liệt kê đầy đủ các mục:
Bằng cấp, Thời gian giữ ngạch, Ngoại ngữ, Thành tích hoạt động chuyên môn. KHÔNG bỏ mục nào.
```

**Recommended change:**
```yaml
user: |
  ### Ngữ cảnh :
  {context}

  ### Câu hỏi :
  {question}

  ### Yêu cầu :
  Trả lời chính xác câu hỏi dựa trên ngữ cảnh, có [n] trích dẫn cuối mỗi ý.
  Nếu câu hỏi về điều kiện hoặc tiêu chuẩn chức danh, liệt kê đầy đủ các mục:
  Bằng cấp, Thời gian giữ ngạch, Ngoại ngữ, Thành tích hoạt động chuyên môn. KHÔNG bỏ mục nào.
  Trong mục Thành tích: tóm tắt mỗi yêu cầu thành 1 dòng ngắn (≤80 từ). Giữ số liệu cụ thể.
  Nếu có nhiều nguồn về cùng chức danh, chỉ tổng hợp 1 câu trả lời, KHÔNG lặp.

  ### Trả lời :
```

### 6.4 [MEDIUM] Reduce MAX_PASSAGE_CHARS for Role-Deduplicated Context

**File:** `core/config_values.py`

Current: `MAX_PASSAGE_CHARS = 3000` (3,000 chars per passage).
With 5 passages at 3,000 chars each = 15,000 chars → context is too large for 1.5B model.

**Recommendation:** Reduce to 2,000 chars per passage, or implement dynamic sizing:
```python
# In config_values.py or search.py format_context_with_token_limit():
# Scale max_passage_chars inversely with number of passages
max_per_passage = min(3000, 12000 // max(len(items), 1))
```
For 5 passages: 12000/5 = 2,400 chars each → total context ~12,000 chars max.
For 1 passage: 12000/1 = 3,000 chars → full detail for single-passage queries.

### 6.5 [LOW] Reduce top_k for "vi-qwen2" Model

**File:** `core/config_values.py` → `MODEL_PROFILES`

The 1.5B model struggles with large contexts. Consider:
```python
"vi-qwen2": {
    "temperature": 0.1,
    "max_tokens": 1024,
    "repeat_penalty": 1.15,
    "max_context_tokens": 3000,  # Override global 4096 for small model
    "top_k_override": 3,         # Fetch fewer passages for small models
},
```

---

## 7. Performance Bottlenecks

### Q1: 59.75 seconds total
- **Reranking: 7.56 s** (15 passages × cross-encoder, batch=8) — expected
- **LLM generation: 50.89 s** — dominated by large 12,655-char context prefilling
  - TTFT = 20.4 s (prefill phase for ~3,100-token context)
  - Generation = 30.5 s for 554 tokens (10.9 TPS — normal for CPU)
- **If context reduced to 3,000 chars:** TTFT would drop from 20.4 s → ~5 s → total ~35 s

### Q2: 16.29 seconds total
- **Reranking: 4.40 s** (15 passages) — same cost as Q1 despite fewer relevant docs
- **LLM generation: 10.82 s** — small context (2,855 chars), TTFT = 4.2 s ✅
- **This is the target performance model**

---

## 8. Summary of Findings

| Issue | Severity | Location | Fix |
|---|---|---|---|
| 5 similar-article passages passed to LLM | 🔴 HIGH | `core/context.py` | Semantic/topic deduplication by role+rank |
| "Thành tích" section not bounded in prompt | 🔴 HIGH | `prompts/templates.yaml` | Add "≤80 từ per bullet" instruction |
| No reranker score clustering filter | 🟡 MED | `core/pipeline_executor.py` | Gap-based top_k reduction |
| MAX_PASSAGE_CHARS=3000 too large for 5 passages | 🟡 MED | `core/config_values.py` | Dynamic sizing or reduce to 2000 |
| TTFT 20.4 s due to large context | 🟡 MED | context formatting pipeline | Fix above reduces this automatically |
| No model-specific context token limit | 🟢 LOW | `core/config_values.py` | Add per-model context override |

---

## 9. Recommended Fix Priority

1. **`core/context.py`**: Add topic-level dedup by `(role, rank)` metadata key → reduces context from 12,655 → ~3,000 chars → fixes TTFT and verbosity simultaneously
2. **`prompts/templates.yaml`**: Add per-bullet length constraint for "Thành tích" section
3. **`core/config_values.py`**: Lower `MAX_PASSAGE_CHARS` from 3000 → 2000 as safety net
4. **`core/pipeline_executor.py`**: Add clustering-aware top_k reduction in `rerank_passages()`

---

## Unresolved Questions

1. Does chunk metadata actually contain `role` and `rank` fields for Điều 17/23/26/29/32? (Needed for recommendation 6.1 — seen in hybrid_search scoring logic but not verified in chunk metadata at context stage)
2. Is `deduplicate_by_article_topic()` actually being called before context passes to LLM in streaming path? (Code shows it runs in `_do_retrieval()` but debug trace doesn't confirm dedup ran — none of the 5 passages share article numbers so it would be a no-op anyway)
3. What is the `institution` label extracted by `_extract_institution_label()` for each of the 5 passages? This label could be used to collapse same-institution articles.
4. Was the `system_prompt_vi_v6.txt` (base system prompt) also prepended to `qa_vi_qwen_rag` template? Code in `ask.py` line 201 shows: `if use_vi_qwen: sys_prompt = rendered["system"]` (base_sys skipped) — but needs confirmation the `system_prompt_vi_v6.txt` content about "LỌC NGUỒN" rules is NOT being used for these queries.
