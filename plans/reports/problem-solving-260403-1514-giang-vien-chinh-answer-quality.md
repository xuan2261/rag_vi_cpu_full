# Phân tích chất lượng câu trả lời "Điều kiện giảng viên chính"

**Date**: 2026-04-03 | **Type**: Problem-Solving / Root Cause Analysis

---

## 1. TỔNG QUAN VẤN ĐỀ

**Câu hỏi**: "điều kiện giảng viên chính là gì?"  
**Kết quả thực tế**: Dài dòng, thiếu mục "Thành tích hoạt động chuyên môn", trả lời dựa trên sai điều luật (Art.26 - cao đẳng thay vì Art.17/23 - học viện/đại học)  
**Kết quả mong đợi**: Ngắn gọn, đủ 4 mục (Bằng cấp, Thời gian, Ngoại ngữ, Thành tích), đúng loại trường

---

## 2. CHUỖI NGUYÊN NHÂN (Root Cause Chain)

```
Query → Hybrid Search (91 candidates) → Rerank (15 → 2 passages) → Context Format (2 → 1 passage) → LLM generates
                                              ↑ BOTTLENECK #1            ↑ BOTTLENECK #2
                                        Score-gap clustering        Token budget chỉ đủ 1 passage
                                        cắt từ 5+ → 2                → mất hết thông tin
```

### Bottleneck #1: Score-Gap Clustering (CRITICAL)

**File**: `core/pipeline_executor.py` dòng 364-375

```python
if len(out) >= 3:
    top_score = out[0].get("rerank_score", 0)
    second_score = out[1].get("rerank_score", 0)
    gap = top_score - second_score
    if gap < 0.05 and top_score > 0.85:
        effective_k = min(2, len(out))  # ← CẮT XUỐNG CHỈ CÒN 2!
        out = out[:effective_k]
```

**Dữ liệu thực tế từ debug**:
| Rank | Điều | Nội dung | Score |
|------|------|----------|-------|
| 1 | Art.26 | GV chính trường **cao đẳng** | 0.9647 |
| 2 | Art.19 | GV **học viện** chuyên ngành | 0.9566 |
| 3 | Art.17 | GV chính **Học viện QP** | 0.9542 |
| 4 | Art.23 | GV chính trường **SQ/ĐH** | 0.9474 |
| 5 | Art.32 | GV chính trường **TCCN** | 0.8394 |

- Gap = 0.9647 - 0.9566 = **0.008** < 0.05 → **triggers clustering**
- Kết quả: 10 passages → **chỉ còn 2** (Art.26 + Art.19)
- **Sai lầm**: Logic giả định "score gần nhau = nội dung trùng lặp". Nhưng đây là các điều luật **khác nhau** về cùng chức danh cho **loại trường khác nhau** → KHÔNG phải duplicate!

### Bottleneck #2: Context Format chỉ chứa 1 passage

**File**: `core/search.py` dòng 45-108

- 2 passages vào format → chỉ 1 passage ra (context_passages_count=1)
- Art.26 có 3555 ký tự → compressed to ~3000 chars → ~750 tokens
- `max_tokens=6000` nhưng debug cho thấy `context_length=2560` chars → chỉ fit 1 passage
- Passage thứ 2 bị bỏ vì vượt token budget

### Bottleneck #3: Sai thứ tự ưu tiên article

- User hỏi "giảng viên chính **trường học viện**"
- Art.26 (trường **cao đẳng**) rank #1 thay vì Art.17/23 (**học viện/đại học**)
- Reranker không phân biệt tốt loại trường dù query chứa keyword rõ ràng

---

## 3. PHÂN TÍCH TỪNG THÀNH PHẦN

### 3.1 Prompt Template — ✅ KHÔNG CẦN SỬA

Template `qa_vi_qwen_rag` đã có chỉ dẫn đúng:
```
Nếu câu hỏi về điều kiện hoặc tiêu chuẩn chức danh, liệt kê đầy đủ các mục: 
Bằng cấp, Thời gian giữ ngạch, Ngoại ngữ, Thành tích hoạt động chuyên môn. KHÔNG bỏ mục nào.
```
→ Prompt đã yêu cầu đúng, nhưng LLM không thể trả lời "Thành tích" vì **dữ liệu này không có trong context** (chỉ có 1 passage Art.26, bị truncate mất phần thành tích)

### 3.2 Hybrid Search — ✅ OK

- 91 candidates, top FAISS scores hợp lý
- Query augmentation hoạt động tốt: thêm "giảng viên giáo viên nhà giáo giảng dạy..."
- Fusion alpha = 0.85 (ưu tiên semantic) là hợp lý

### 3.3 Reranker — ⚠️ HOẠT ĐỘNG ĐÚNG nhưng bị giới hạn bởi logic clustering

- Reranker cho scores chính xác (Art.23/17/19 đều >0.94 cho query về giảng viên chính)
- Vấn đề KHÔNG phải reranker mà là **post-processing clustering** cắt kết quả

### 3.4 Context Formatting — ⚠️ CẦN CẢI THIỆN

- `compress_passage()` đang hoạt động tốt (giữ structured content)
- Nhưng MAX_PASSAGE_CHARS=3000 quá lớn → 1 passage chiếm gần hết budget
- Dynamic budget `8000 // n_items` → 4000 cho 2 items, nhưng min(3000, 4000) = 3000 → vẫn quá lớn

### 3.5 LLM Generation — ⚠️ HẬU QUẢ

- Model vi-qwen2-1.5b-rag-q4_k_m nhận context chỉ có 1 passage (Art.26 - cao đẳng)
- Trả lời đúng theo Art.26 nhưng **sai loại trường**
- Thiếu "Thành tích chuyên môn" vì passage bị truncate hoặc article không chứa đủ thông tin

---

## 4. ĐỀ XUẤT SỬA (theo thứ tự ưu tiên)

### Fix 1: XÓA/NÂNG CẤP Score-Gap Clustering (HIGH PRIORITY)

**File**: `core/pipeline_executor.py` dòng 364-375

**Phương án A** (Recommended): Xóa hoàn toàn score-gap clustering
```python
# XÓA block lines 364-375
# Lý do: Với legal documents có parallel structure, high-score + small-gap 
# KHÔNG nghĩa là duplicate. Dedup nên dựa trên content, không dựa trên score.
```

**Phương án B**: Thay bằng content-aware dedup
```python
# Chỉ giảm nếu 2 passages thực sự cùng article_number hoặc cosine similarity > 0.95
# Không cắt dựa trên rerank score gap
```

### Fix 2: BOOST article matching query keywords (MEDIUM PRIORITY)

**File**: `core/pipeline_executor.py` hoặc `core/search.py`

Khi query chứa keyword "học viện", boost articles có title match:
```python
def _boost_by_title_match(query, passages):
    """Boost passages whose article title matches query keywords."""
    query_lower = query.lower()
    keywords = ["học viện", "đại học", "cao đẳng", "trung cấp", "sĩ quan"]
    
    for p in passages:
        title = p.get("meta", {}).get("article_title", "").lower()
        for kw in keywords:
            if kw in query_lower and kw in title:
                p["rerank_score"] = min(1.0, p.get("rerank_score", 0) * 1.15)
                break
    
    return sorted(passages, key=lambda x: x.get("rerank_score", 0), reverse=True)
```

### Fix 3: GIẢM MAX_PASSAGE_CHARS cho multi-passage queries (LOW PRIORITY)

**File**: `core/config_values.py`

```python
# Giảm từ 3000 → 2000 để fit nhiều passage hơn trong context
self.MAX_PASSAGE_CHARS = safe_int("MAX_PASSAGE_CHARS", 2000)
```

Hoặc dynamic hơn trong `search.py`:
```python
# Khi có ≥3 passages, giảm max_chars mỗi passage
if n_items >= 3:
    max_passage_chars = min(max_passage_chars, 1500)
```

### Fix 4: TĂNG min_passages cho reranker (QUICK FIX)

**File**: `core/config_values.py`

```python
# Tăng từ 2 → 3 để đảm bảo luôn có ít nhất 3 passages
self.RERANKER_MIN_PASSAGES = safe_int("RERANKER_MIN_PASSAGES", 3)
```

---

## 5. TÁC ĐỘNG DỰ KIẾN

| Fix | Tác động | Effort |
|-----|----------|--------|
| Fix 1 (xóa clustering) | Tăng từ 1→3+ passages trong context → LLM có đủ dữ liệu | 5 min |
| Fix 2 (title boost) | Đúng article theo query intent | 30 min |
| Fix 3 (giảm passage chars) | Fit nhiều passage hơn | 5 min |
| Fix 4 (tăng min_passages) | Safety net cho reranker | 2 min |

**Recommended order**: Fix 1 → Fix 4 → Fix 3 → Fix 2

---

## 6. VERIFICATION

Sau khi fix, test lại với 3 queries:
1. "điều kiện giảng viên chính là gì?" → Expect: 3-5 passages, đủ 4 mục
2. "điều kiện giảng viên chính trường học viện là gì?" → Expect: Art.17/19 top rank
3. "giảng viên chính cần điều kiện gì?" → Expect: tương tự query 1

**Success criteria**:
- Answer chứa đủ: Bằng cấp + Thời gian giữ ngạch + Ngoại ngữ + Thành tích
- Answer ngắn gọn (< 1500 chars)
- Đúng loại trường (nếu query specify)

---

## 7. UNRESOLVED QUESTIONS

1. Nên xóa hoàn toàn score-gap clustering hay thay bằng content-aware dedup?
2. MAX_PASSAGE_CHARS = 2000 có đủ để giữ thông tin structured (a/b/c/d items)?
3. Có cần thêm article-title vào reranker input để improve ranking accuracy?
