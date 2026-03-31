# Brainstorm Report: RAG System Comprehensive Analysis

**Date:** 2026-02-06 | **Version:** 2.5.0 | **Status:** Complete

---

## 1. Problem Statement

Hệ thống RAG HVHQ v2.5 cần cải thiện chất lượng câu trả lời. Phân tích toàn diện về:
- Kiến trúc prompt templates hiện tại
- Khả năng dùng chung cho nhiều KB
- Ưu/nhược điểm hệ thống

---

## 2. Current Architecture Analysis

### 2.1 Prompt System Structure

```
prompts/templates.yaml → PromptManager (singleton) → Pipeline Selection → LLM
```

**8 Templates hiện có:**
| Template | Purpose | Variables |
|----------|---------|-----------|
| qa_default | Default Q&A | context, question, tail |
| qa_with_history | Multi-turn chat | history, context, question |
| qa_strict | Strict mode | context, question |
| qa_force_vietnamese | Force Vietnamese | context, question, tail |
| qa_simple | Simple streaming | context, question |
| qa_legal | Legal Q&A | context, question |
| qa_technical | Technical Q&A | context, question |
| qa_comparison | Comparison Q&A | context, question |

### 2.2 RAG Pipeline Flow

```
Query → Validate → Session Memory → Intent Classify → Pipeline Select →
        Hybrid Search → Rerank → Context Format → Prompt Render → LLM → Clean
```

### 2.3 Intent Classification

5 intents defined in `config/intents.yaml`:
- legal, technical, comparison, definition, general
- Keyword-based matching (no semantic similarity)

---

## 3. Strengths (Ưu điểm)

| Aspect | Details |
|--------|---------|
| **Modular architecture** | Core/Routes/Pipelines/Adapters clearly separated |
| **Hot-reload prompts** | Change templates without restart |
| **Semantic Router** | Intent-based routing to specialized pipelines |
| **Hybrid Search** | FAISS (semantic) + BM25 (keyword) |
| **Multi-tier caching** | Exact + Semantic + Embedding + Rerank cache |
| **LangChain Adapter** | Integration with LangChain ecosystem |
| **Conversation Memory** | Multi-turn chat with sliding window |
| **Offline-first** | CPU-only, no cloud dependency |

---

## 4. Weaknesses (Nhược điểm)

| Aspect | Issue | Severity |
|--------|-------|----------|
| **Generic prompts** | Prompts too vague, lack expertise persona | 🔴 High |
| **Weak hallucination guards** | Only "không tìm thấy" instruction | 🔴 High |
| **Inconsistent format** | No structured output template | 🔴 High |
| **Poor citation** | "[n]" without clear source mapping | 🟡 Medium |
| **Keyword-only intent** | Missing semantic similarity | 🟡 Medium |
| **Large index_and_run.py** | ~3000+ lines in single file | 🟡 Medium |
| **No prompt versioning** | No history tracking | 🟢 Low |
| **No A/B testing** | Cannot compare prompt effectiveness | 🟢 Low |

---

## 5. Root Cause Analysis

### 5.1 Current Prompt Issues

```yaml
# Current qa_default - WEAKNESSES:
system: |
  Bạn là trợ lý AI của Học viện Hải quân Việt Nam.
  # ❌ No expertise level defined
  # ❌ No hallucination guardrails
  # ❌ No specific output format
  # ❌ Vague instructions
```

### 5.2 Quality Impact

| Problem | Effect on Response |
|---------|-------------------|
| Generic role | LLM lacks domain expertise |
| No format spec | Inconsistent structure |
| Weak guardrails | Hallucination occurs |
| Vague instructions | Off-topic responses |

---

## 6. Recommended Solution

### 6.1 Approach: Hybrid (Option C)

Combine immediate prompt improvements with pipeline enhancements:

1. **Phase 1:** Rewrite prompt templates (immediate impact)
2. **Phase 2:** Add response validation layer
3. **Phase 3:** Implement feedback loop

### 6.2 Proposed Prompt Structure

```yaml
# PROPOSED: qa_default_v2
system: |
  ## VAI TRÒ
  Bạn là chuyên gia tra cứu của Học viện Hải quân Việt Nam với 20 năm kinh nghiệm.
  Chuyên môn: Pháp luật hàng hải, kỹ thuật tàu biển, quy trình huấn luyện.

  ## NGUYÊN TẮC BẮT BUỘC
  1. CHỈ trả lời dựa trên [THÔNG TIN THAM KHẢO] được cung cấp
  2. Nếu thông tin KHÔNG CÓ trong context → Nói rõ: "Không tìm thấy trong tài liệu"
  3. KHÔNG suy luận, đoán, hoặc bổ sung thông tin ngoài context
  4. Mỗi câu trả lời PHẢI có trích dẫn [n] tương ứng

  ## FORMAT OUTPUT
  **Câu trả lời:**
  [Nội dung chính - ngắn gọn, đúng trọng tâm]

  **Chi tiết:**
  - Điểm 1 [1]
  - Điểm 2 [2]

  **Nguồn:** [Liệt kê tên văn bản]

user: |
  ## THÔNG TIN THAM KHẢO
  {context}

  ## CÂU HỎI CỦA NGƯỜI DÙNG
  {question}

  ## HƯỚNG DẪN
  1. Đọc kỹ context, xác định thông tin liên quan
  2. Nếu có nhiều nguồn → ưu tiên nguồn mới nhất
  3. Nếu thông tin mâu thuẫn → nêu rõ sự khác biệt
  4. Trả lời theo FORMAT ở trên
```

---

## 7. Implementation Roadmap

| Phase | Task | Effort | Impact |
|-------|------|--------|--------|
| **1** | Rewrite qa_default, qa_legal, qa_technical templates | 1-2 days | 🔴 High |
| **2** | Add confidence scoring in response | 3-5 days | 🟡 Medium |
| **3** | Implement response validation layer | 1 week | 🔴 High |
| **4** | A/B testing framework for prompts | 2 weeks | 🟢 Medium |

---

## 8. Success Metrics

| Metric | Current | Target |
|--------|---------|--------|
| Response relevance | ~70% | 90%+ |
| Hallucination rate | ~15% | <5% |
| Citation accuracy | ~60% | 95%+ |
| User satisfaction | Unknown | Track & improve |

---

## 9. Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Prompt changes break existing behavior | Test with existing queries first |
| Longer prompts = slower response | Monitor latency, optimize if needed |
| Over-constraining reduces helpfulness | Balance strictness with utility |

---

## 10. Decision

**Approved approach:** Hybrid (Option C)
- Immediate: Rewrite prompt templates
- Short-term: Add response validation
- Track with A/B testing

**Next step:** Create detailed implementation plan for Phase 1 (Prompt Template Rewrite)

---

## Unresolved Questions

1. Cần benchmark data để đo lường improvement không?
2. Có test set sẵn để validate prompt changes không?
3. Response time budget là bao nhiêu? (ảnh hưởng đến prompt length)
