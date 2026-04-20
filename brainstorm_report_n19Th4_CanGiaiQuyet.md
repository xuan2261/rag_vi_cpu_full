# Brainstorm: Cải Tiến Toàn Diện Qwen3 RAG Pipeline

> **Dự án:** HVHQ RAG Assistant — Chatbot RAG tiếng Việt chạy CPU-only  
> **Model hiện tại:** Qwen3-1.7B-Q4_K_M + vietnamese-bi-encoder + bge-reranker-v2-m3  
> **Ngày:** 2026-04-19  

---

## I. Phân Tích Hiện Trạng (từ Debug Session)

### 1.1 Performance Baseline

| Metric | Short Query | Long Query | Target |
|---|---|---|---|
| **TTFT** | 4.5s ✅ | **18.1s** 🔴 | < 6s |
| **Total time** | 21.8s | 64.0s | < 25s |
| **tok/s** | 10.2 | 7.6 | > 10 |
| **Context chars** | 2,908 | 12,976 | < 6,000 |
| **Context passages** | 3 | 5 | 3-4 max |
| **Debug file size** | 116KB | 182KB | < 30KB |

### 1.2 Root Cause Map

```mermaid
flowchart TD
    A[TTFT 18s] --> B[Context quá dài: 13K chars]
    B --> C1[5 passages × 2.6K chars/ea]
    B --> C2[Không có adaptive budget]
    
    D[tok/s giảm 25%] --> E[KV cache lớn → attend chậm]
    E --> F[Không có KV cache quantization]
    
    G[Debug 180KB] --> H[Dump full chunk text]
    H --> I[Serialize 108 chunks/query]
    
    J[Answer quality OK] --> K[/no_think hoạt động]
    J --> L[Reranker precision 0.977-0.991]
    J --> M[Citation chính xác]
```

---

## II. Phân Tích Chi Tiết Từng Vấn Đề

### 2.1 🔴 VẤN ĐỀ #1: TTFT Prefill Bottleneck (18.1s)

#### Bản chất
TTFT phụ thuộc **tuyến tính** vào prompt length trên CPU inference. Với Qwen3-1.7B:
- Prefill rate ≈ ~180 tokens/s trên CPU
- 13K chars ≈ 3,250 tokens → `3,250 / 180 ≈ 18s` → **đúng observing**
- Session 1: 2,908 chars ≈ 727 tokens → `727 / 180 ≈ 4s` → **đúng**

#### Nguyên nhân sâu
1. **`MAX_CONTEXT_TOKENS = 4096`** quá cao cho CPU inference — cho phép 5 passages dài
2. **`MAX_PASSAGE_CHARS = 3000`** — mỗi passage lên tới 3K chars trước compression
3. **Compression chỉ cắt từng passage** nhưng không có **total budget enforcement** thực sự

#### Giải pháp đề xuất (3 phương án)

##### Phương án A: Adaptive Context Budget (⭐ Khuyến nghị)
Thêm `max_context_chars_per_model` vào MODEL_PROFILES, enforcement trong `format_context_with_token_limit()`:

```python
# Trong MODEL_PROFILES["qwen3"]:
"max_context_tokens": 1500,  # ~6K chars, TTFT target < 6s
"max_passages": 4,           # Hard cap passages
```

**Ưu điểm:** Simple, predictable, model-specific  
**Nhược điểm:** Static — không adaptive theo query complexity  
**Effort:** 1-2 giờ

##### Phương án B: Query-Complexity Adaptive Budget
Dùng intent classifier hiện có để route context budget:

| Intent | Context Budget | Max Passages |
|---|---|---|
| definition (simple) | 800 tokens | 2 |
| legal (structured) | 1500 tokens | 4 |
| comparison (complex) | 2000 tokens | 5 |

**Ưu điểm:** Tối ưu TTFT cho simple queries, preserve quality cho complex  
**Nhược điểm:** Phụ thuộc intent classification accuracy  
**Effort:** 3-4 giờ

##### Phương án C: Streaming Prefill với Progressive Context
Gửi context theo chunks, bắt đầu generate sớm hơn:
1. Gửi 2 top passages trước → model bắt đầu prefill
2. Append thêm passages nếu cần

**Ưu điểm:** TTFT giảm mạnh (chỉ phụ thuộc 2 passages đầu)  
**Nhược điểm:** `llama-cpp-python` hiện không hỗ trợ incremental prefill natively — cần hack phức tạp  
**Effort:** 1-2 ngày, rủi ro cao

> [!IMPORTANT]
> **Khuyến nghị: Phương án A** cho immediate fix, sau đó **Phương án B** cho long-term optimization.

---

### 2.2 🟡 VẤN ĐỀ #2: Token Throughput Giảm 25% Khi Context Dài

#### Bản chất
Decode phase: mỗi token mới phải attend toàn bộ KV cache → O(n) per token. KV cache lớn hơn 4.5x → throughput giảm ~25%.

#### Giải pháp đề xuất

##### A. KV Cache Quantization (Q8_0)
Thêm vào `llama_kwargs` trong `model_initializer.py`:

```python
# Q8_0 KV cache — giảm memory bandwidth ~50%, quality loss minimal
llama_kwargs["type_k"] = "q8_0"
llama_kwargs["type_v"] = "q8_0"
```

**Expected:** throughput tăng 15-20%, memory giảm 50%  
**Risk:** Minimal — Q8_0 gần như lossless cho 1.7B model  
**Effort:** 15 phút

##### B. Giảm Context (đã cover ở 2.1)
Nếu context giảm từ 13K → 6K, KV cache nhỏ hơn → throughput tự phục hồi

##### C. Speculative Decoding
Dùng draft model nhỏ hơn (Qwen3-0.6B) để predict tokens, verify bằng 1.7B:

**Ưu điểm:** Throughput tăng 40-80% với acceptance rate cao  
**Nhược điểm:**
- Cần tải thêm 1 model → tăng RAM usage
- `llama-cpp-python` hỗ trợ speculative decoding nhưng config phức tạp
- RAG output có structured format → acceptance rate có thể thấp  
**Effort:** 1 ngày  
**Verdict:** ❌ Chưa nên — ROI thấp cho use case hiện tại

##### D. Tối ưu n_batch (đã set 8192)
Hiện `LLM_N_BATCH = 8192` — tốt cho prefill speed. Tuy nhiên trên CPU đơn, giá trị quá cao có thể gây cache thrashing. Thử benchmark với `n_batch = 2048` hoặc `4096`.

> [!TIP]
> **Quick win: KV Cache Q8_0** — 15 phút implementation, 15-20% throughput gain.

---

### 2.3 🟡 VẤN ĐỀ #3: Debug File Size Quá Lớn

#### Bản chất
`_serialize_value()` trong `rag_debugger.py` (line 582-598) có limit:
- List: cap 10 items
- Dict: cap 10 items  
- String: cap 1000 chars

Nhưng **`hybrid_search` trace** dump `chunks` qua `@rag_debugger.trace_function()` decorator → serialize tất cả `args` và `result` bao gồm **full chunk list** (108 entries × text + meta).

#### Giải pháp đề xuất

##### A. Truncate Chunks Trong Debug Trace (⭐ Khuyến nghị)
Override `_serialize_value()` cho list items > 50 chars:

```python
def _serialize_value(self, value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [
            self._serialize_value(item) for item in value[:10]  # Giữ cap 10
        ]
    elif isinstance(value, dict):
        serialized = {}
        for k, v in list(value.items())[:10]:
            if isinstance(v, str) and len(v) > 200:
                serialized[k] = v[:200] + "..."  # Truncate long strings
            else:
                serialized[k] = self._serialize_value(v)
        return serialized
    elif isinstance(value, str) and len(value) > 200:  # Giảm từ 1000 → 200
        return value[:200] + "..."
    ...
```

**Expected:** File size giảm 70-80%  
**Effort:** 30 phút

##### B. Debug Verbosity Levels
Thêm config `debug_verbosity` (compact/standard/verbose):
- **compact:** Chỉ log scores, timing, metadata keys — không log text
- **standard:** Log text truncated (200 chars max)
- **verbose:** Full dump (debug development)

**Effort:** 2 giờ

> [!TIP]
> **Quick win: Phương án A** — giảm string cap từ 1000→200 chars trong `_serialize_value()`.

---

### 2.4 🟢 VẤN ĐỀ #4: Reranker Output Thừa

#### Bản chất
Session 2: reranker output 12 passages → pipeline chỉ dùng 5. Wasted computation:
- `RERANKER_MAX_CANDIDATES = 15` → reranker score 15 pairs
- Output sort + filter → trả 12 (min_score 0.2 filter)
- `top_k=5` trong `rerank_passages()` mới cắt

#### Giải pháp
Thêm **score gap threshold** vào reranker output:

```python
# Sau khi sort, detect score drop-off
if len(sorted_all) > 3:
    for i in range(2, len(sorted_all)):
        gap = sorted_all[i-1]["rerank_score"] - sorted_all[i]["rerank_score"]
        if gap > 0.3:  # Significant score drop
            out = sorted_all[:i]
            break
```

**Expected:** Tự động cắt ở "cliff" thay vì fixed top_k  
**Risk:** Low — fallback vẫn là top_k  
**Effort:** 1 giờ

---

## III. Đề Xuất Cải Tiến Nâng Cao (Nghiên Cứu Mới)

### 3.1 📊 Prompt Engineering Cho Small LLM

#### Hiện trạng
`system_prompt_qwen3.txt` có 6 rules + `/no_think` — đang hoạt động tốt. Nhưng research chỉ ra rằng small models (1.7B) benefit mạnh từ:

#### Cải tiến đề xuất

##### A. Few-Shot Prompting
Thêm 1-2 ví dụ Q&A mẫu vào system prompt:

```
VÍ DỤ:
Hỏi: Giảng viên cần bằng cấp gì?
Trả lời: Giảng viên cần có bằng đại học trở lên phù hợp chuyên ngành giảng dạy [1].
```

**Research basis:** Small models (< 3B) cải thiện 20-30% format compliance với 1-shot example.

**Trade-off:** Tăng system prompt ~100 tokens → tăng prefill thêm ~0.5s. Chấp nhận được.

##### B. XML-Tagged Structure
Thay vì plain text context, dùng XML tags:

```xml
<context>
<passage id="1" source="Điều 26">
Giảng viên chính cần có bằng thạc sĩ...
</passage>
</context>
```

**Research basis:** Small models parse XML tags tốt hơn free-form text → citation accuracy tăng.

##### C. Explicit Output Template
Thêm output format trong system prompt:

```
FORMAT TRẢ LỜI:
[Nội dung trả lời với [n] cuối mỗi ý]
```

**Effort tổng:** 2-3 giờ cho cả 3 cải tiến prompt

---

### 3.2 🔬 Adaptive-K Retrieval (Nghiên cứu mới 2025)

#### Ý tưởng
Thay vì fixed `top_k=5`, dùng **score-based adaptive selection**:

```python
def adaptive_top_k(scored_items, min_score=0.5, max_k=5, score_ratio=0.3):
    """Chọn passages dựa trên score distribution, không phải fixed k."""
    if not scored_items:
        return []
    
    top_score = scored_items[0]["rerank_score"]
    selected = []
    for item in scored_items[:max_k]:
        score = item["rerank_score"]
        # Chỉ giữ passage nếu score > min_score VÀ > 30% top score
        if score >= min_score and score >= top_score * score_ratio:
            selected.append(item)
        else:
            break  # Stop khi gap quá lớn
    
    return selected if len(selected) >= 2 else scored_items[:2]  # Min 2
```

**Benefit:**
- Session 1: top_score 0.977, #2 score 0.002 → adaptive chọn **1 passage** → TTFT ≈ 2s
- Session 2: 5 passages đều > 0.9 → adaptive giữ **4-5 passages** → chất lượng giữ nguyên

**Research:** AdaGReS (2025) và Adaptive-k frameworks cho thấy dynamic selection tăng efficiency 30-50% mà không mất quality.

**Effort:** 3-4 giờ

---

### 3.3 🧠 Context Compression Nâng Cao

#### Hiện trạng
`compress_passage()` trong `context.py` dùng 2 strategy:
1. Smart: Header + structured section
2. Fallback: 60% start + 30% end

#### Cải tiến đề xuất

##### A. Query-Aware Extraction
Chỉ giữ sentences trong passage **liên quan trực tiếp** đến query:

```python
def query_aware_compress(text: str, query: str, max_chars: int) -> str:
    """Giữ lại sentences overlap keyword với query."""
    query_keywords = set(tokenize_vi(query))
    sentences = re.split(r'[.。\n]', text)
    
    scored = []
    for sent in sentences:
        sent_words = set(tokenize_vi(sent))
        overlap = len(query_keywords & sent_words)
        scored.append((overlap, sent))
    
    scored.sort(reverse=True)
    result = []
    total = 0
    for _, sent in scored:
        if total + len(sent) > max_chars:
            break
        result.append(sent)
        total += len(sent)
    
    return '\n'.join(result)
```

**Benefit:** Giảm context 40-60% mà giữ answer-relevant content  
**Risk:** Có thể mất structured context (a/b/c/d) → cần whitelist structured patterns  
**Effort:** 3-4 giờ

##### B. LLM-Based Compression (Off-path)
Dùng model nhỏ hơn (hoặc chính Qwen3) để summarize passages trước khi gửi vào context. Tuy nhiên trên CPU, overhead quá lớn. **Không khuyến nghị cho production.**

---

### 3.4 ⚡ Inference Infrastructure

#### A. KV Cache Quantization (đã đề cập ở 2.2)
- `type_k="q8_0"`, `type_v="q8_0"` → giảm memory bandwidth 50%
- **Effort:** 15 phút

#### B. Thread Tuning
Hiện dùng `N_THREADS = os.cpu_count()` → có thể include hyperthreads.  
**Best practice:** Dùng physical cores only:

```python
import psutil
N_THREADS = psutil.cpu_count(logical=False) or os.cpu_count() or 4
```

**Effort:** 5 phút

#### C. n_batch Benchmark
`LLM_N_BATCH = 8192` có thể gây CPU cache thrashing. Benchmark:

| n_batch | Expected TTFT (3K tokens) |
|---|---|
| 1024 | Baseline |
| 2048 | Có thể tốt hơn |
| 4096 | Sweet spot? |
| 8192 | Hiện tại — có thể quá cao |

**Effort:** 30 phút benchmark

#### D. Prompt Caching (llama.cpp feature)
`llama.cpp` hỗ trợ **prompt caching** — nếu system prompt + context prefix giống nhau giữa các request, KV cache có thể reuse → TTFT giảm mạnh cho repeated system prompts.

Hiện tại system prompt Qwen3 = 606 bytes (~150 tokens). Nếu enable prompt caching, mỗi request tiết kiệm ~0.8s prefill.

**Effort:** 2 giờ research + implementation

---

### 3.5 📈 Monitoring & Telemetry

#### Hiện trạng
- `rag_logger` track metrics nhưng không persistent cross-session
- `model_performance_tracker` track per-model metrics
- Không có dashboard cho TTFT distribution

#### Đề xuất

##### A. TTFT Histogram
Track TTFT distribution để detect regression:

```python
# Trong streaming handler, sau khi có time_to_first_token:
rag_logger.track_metric("ttft_bucket", categorize_ttft(ttft), "performance")
# < 3s: "fast", 3-8s: "normal", 8-15s: "slow", > 15s: "critical"
```

##### B. Context Length vs TTFT Correlation Dashboard
Expose metric pair cho frontend analytics dashboard:
- X-axis: context_length
- Y-axis: TTFT
- Color: model profile

**Effort:** 3-4 giờ

---

### 3.6 🧪 Cải Thiện Quality Pipeline

#### A. Streaming Think-Block Filter
Hiện `<think>` block chỉ strip sau khi generation xong (trong `clean_response_text()`). Trong streaming mode, user có thể thấy `<think>` content flash lên trước khi bị clean.

**Fix:** Filter `<think>` block **ngay trong streaming loop**:

```python
# Trong ask_streaming_handler.py, streaming loop:
# Buffer until </think> detected, then start yielding
if gen_params.get("_strip_thinking"):
    if "<think>" in full_answer and "</think>" not in full_answer:
        continue  # Buffer, don't yield
    elif "</think>" in full_answer:
        # Strip thinking block and yield remaining
        full_answer = re.sub(r'<think>.*?</think>\s*', '', full_answer, flags=re.DOTALL)
```

**Effort:** 1-2 giờ

#### B. Citation Accuracy Audit
Session 2 có 5 citations `[1]`-`[5]` — nhưng cần verify:
- `[1]` map đến passage 1 (Điều 20)?
- Hay model tự bịa citation number?

**Đề xuất:** Thêm citation cross-validation trong `validate_and_retry_response()`:
- Check `[n]` references match actual passage content
- Warning nếu citation number > passages count

**Effort:** 2 giờ

---

## IV. Roadmap Ưu Tiên

### Phase 1: Quick Wins (< 1 ngày)

| # | Task | Impact | Effort |
|---|---|---|---|
| 1 | KV Cache Q8_0 quantization | +15-20% tok/s | 15 min |
| 2 | `max_context_tokens=1500` trong Qwen3 profile | TTFT 18s→6s | 1 hr |
| 3 | Debug string cap 1000→200 chars | Debug file -70% | 30 min |
| 4 | Thread count = physical cores only | Possible +5-10% | 5 min |

### Phase 2: Medium-Term (1-3 ngày)

| # | Task | Impact | Effort |
|---|---|---|---|
| 5 | Score-gap adaptive top_k | Smarter passage selection | 3 hr |
| 6 | Streaming think-block buffer | UX polish | 2 hr |
| 7 | Few-shot prompt template | +20-30% format compliance | 2 hr |
| 8 | n_batch benchmark (2048/4096/8192) | Optimize prefill speed | 30 min |

### Phase 3: Research Initiatives (1-2 tuần)

| # | Task | Impact | Effort |
|---|---|---|---|
| 9 | Query-aware context compression | TTFT -40%, quality neutral | 4 hr |
| 10 | Intent-based adaptive context budget | Smart resource allocation | 4 hr |
| 11 | TTFT histogram + correlation dashboard | Monitoring | 4 hr |
| 12 | Prompt caching (llama.cpp) | TTFT -0.8s per request | 2 hr |
| 13 | Citation cross-validation | Quality assurance | 2 hr |

---

## V. Trade-off Analysis

| Approach | TTFT Reduction | Quality Impact | Complexity | Risk |
|---|---|---|---|---|
| Static context cap | ⬇️ 60-70% | ⚠️ May lose info | Low | Low |
| Adaptive-K retrieval | ⬇️ 30-50% | ✅ Quality-aware | Medium | Low |
| KV cache Q8_0 | ⬇️ 15-20% | ✅ Neutral | Low | Very Low |
| Speculative decoding | ⬇️ 0% (helps gen, not TTFT) | ✅ Neutral | High | Medium |
| Query-aware compression | ⬇️ 40-60% | ⚠️ Need testing | Medium | Medium |
| Few-shot prompt | ⬆️ +5% (longer prompt) | ✅ Better formatting | Low | Very Low |

---

## VI. Kết Luận

Hệ thống RAG hiện tại **hoạt động đúng chức năng** — Qwen3 profile, `/no_think`, retrieval quality đều xuất sắc. Bottleneck chính là **TTFT do context quá dài trên CPU inference**.

> [!IMPORTANT]
> **Top 3 actions có ROI cao nhất:**
> 1. **`max_context_tokens=1500`** trong Qwen3 profile → TTFT giảm ~67%
> 2. **KV Cache Q8_0** → throughput tăng 15-20%, effort 15 phút
> 3. **Adaptive-K retrieval** → giảm passages cho simple queries, giữ quality cho complex

Bạn muốn tôi implement phương án nào? Hoặc có câu hỏi gì thêm về bất kỳ đề xuất nào?
