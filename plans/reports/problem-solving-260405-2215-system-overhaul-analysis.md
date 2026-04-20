# PHÂN TÍCH TOÀN DIỆN HỆ THỐNG RAG - ĐỀ XUẤT CẢI TIẾN

**Ngày:** 2026-04-05 | **Hệ thống:** HVHQ RAG Assistant v2.5  
**Mục tiêu:** Giải quyết vấn đề "quá kém, quá chậm, chất lượng không tốt"  
**Phương pháp:** Problem-solving techniques (Inversion + Scale Game + Simplification Cascades)

---

## I. CHẨN ĐOÁN HIỆN TRẠNG

### A. Thống số hệ thống hiện tại

| Component | Hiện tại | Vấn đề |
|-----------|---------|--------|
| **LLM** | Gemma-4-E2B Q4_K_M (2.9GB, ~2B params) | Model quá nhỏ cho suy luận phức tạp tiếng Việt |
| **Embedding** | vietnamese-bi-encoder (500MB, 384-dim) | Model cũ, dimension thấp, không multilingual-optimized |
| **Reranker** | bge-reranker-v2-m3 (1.5GB, 160M params) | OK nhưng nặng cho CPU |
| **Chunks** | 100 chunks, avg 1588 chars (175-8598) | Phân bố không đều, chunk quá lớn hoặc quá nhỏ |
| **Context** | MAX_CONTEXT_TOKENS=4096, MAX_PASSAGE_CHARS=2000 | Tương đối hợp lý |
| **Search** | FAISS Flat + BM25, alpha=0.85 | OK cho 100 chunks, nhưng alpha blend suboptimal |
| **KB** | 1 KB "chucdanh", 100 chunks | Collection rất nhỏ |

### B. Nguyên nhân gốc rễ (Root Cause Analysis)

```
CHẬM ← LLM inference trên CPU (Gemma 2B decode ~60-80 tok/s)
     ← Reranker nặng (160M params, 100ms+ cho batch)
     ← Pipeline tuần tự (search → rerank → format → LLM)

KÉM  ← LLM 2B params KHÔNG ĐỦ suy luận phức tạp tiếng Việt
     ← Embedding 384-dim bỏ sót semantic nuances
     ← Chunk distribution lệch (8 chunks >3000 chars, 5 chunks <500 chars)
     ← System prompt + template prompt cộng dồn → tốn context budget
     ← Không có evaluation metrics → không biết kém ở đâu
```

### C. Bottleneck Priority (Impact × Fixability)

| Rank | Bottleneck | Impact | Fix Effort | Score |
|------|-----------|--------|-----------|-------|
| **1** | LLM model quá nhỏ/yếu | 🔴 Critical | Medium | **10** |
| **2** | Embedding model cũ | 🟠 High | Low | **9** |
| **3** | Prompt engineering chưa tối ưu | 🟠 High | Low | **8** |
| **4** | Chunking strategy | 🟡 Medium | Medium | **7** |
| **5** | Thiếu evaluation framework | 🟡 Medium | Medium | **6** |
| **6** | Query expansion hạn chế | 🟡 Medium | Low | **5** |

---

## II. ĐỀ XUẤT CẢI TIẾN (Xếp hạng ưu tiên)

### 🔴 PHASE 1: CRITICAL FIXES (Tuần 1-2) — Tăng chất lượng ngay

#### 1.1 Nâng cấp LLM → Qwen2.5-3B-Instruct Q4_K_M

**Tại sao:** Gemma-4-E2B là model 2B params, Qwen2.5-3B có:
- Vietnamese explicitly supported (29 ngôn ngữ)
- Instruction-following: 77.4% IFEval (cao hơn hẳn Gemma 2B)
- Decode speed tương đương: ~60-80 tok/s trên CPU
- RAM tương đương: ~2.0-2.3 GB model

**Hành động:**
```bash
# Đã có sẵn model: models/model/qwen2.5-1.5b-instruct-q4_k_m.gguf
# NHƯNG cần tải Qwen2.5-3B (không phải 1.5B)
# Download: https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF
```

**Cập nhật:** `app_config.json` → `llm_model_path` → `qwen2.5-3b-instruct.Q4_K_M.gguf`

**Kỳ vọng:** +15-25% chất lượng câu trả lời tiếng Việt

---

#### 1.2 Nâng cấp Embedding → Multilingual-E5-large

**Tại sao:** vietnamese-bi-encoder (384-dim) → E5-large (1024-dim):
- +8-12% retrieval quality trên legal docs
- Multilingual training tốt hơn cho tiếng Việt
- Drop-in replacement (SentenceTransformer API)
- Chỉ tốn thêm ~300MB RAM

**Hành động:**
```bash
# Download model
pip install sentence-transformers
python -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('intfloat/multilingual-e5-large'); m.save('models/embedding/multilingual-e5-large')"

# Update .env
EMB_MODEL=models/embedding/multilingual-e5-large

# Rebuild index
python index_and_run.py --build-index --kb chucdanh
```

**Kỳ vọng:** +8-12% recall, đặc biệt tốt cho queries phức tạp

---

#### 1.3 Tối ưu Prompt Engineering

**Vấn đề hiện tại:**
- System prompt (`system_prompt_vi_v6.txt`) chỉ 3 dòng → quá ngắn
- Template prompt cộng thêm base_sys → có thể dài dòng
- Thiếu few-shot examples
- Thiếu citation enforcement rõ ràng

**Đề xuất system prompt mới:**

```
Bạn là trợ lý tra cứu tài liệu Học viện Hải quân Việt Nam.

QUY TẮC BẮT BUỘC:
1. CHỈ dùng thông tin trong [THÔNG TIN THAM KHẢO]. KHÔNG bịa, KHÔNG suy diễn.
2. Mỗi ý PHẢI có trích dẫn [n]. Ví dụ: "Giảng viên chính cần có thạc sĩ [1]."
3. Trả lời TRỰC TIẾP, CẤM mở đầu bằng "Dựa trên...", "Theo thông tin...".
4. Phân biệt rõ chức danh: "Giảng viên chính" ≠ "Giảng viên cao cấp" ≠ "Giáo viên".
5. Nếu không tìm thấy: trả lời "Không tìm thấy trong tài liệu hiện có."
6. KHÔNG thêm "cần kiểm chứng", "tùy thuộc vào...", "nếu thông tin còn thiếu...".

VÍ DỤ MẪU:
Hỏi: Giảng viên chính cần điều kiện gì?
Trả lời: Giảng viên chính cần đáp ứng các tiêu chuẩn sau:
- Có bằng thạc sĩ trở lên [1]
- Có thâm niên giảng dạy tối thiểu 9 năm [1]
- Chủ trì ít nhất 1 đề tài NCKH cấp cơ sở [2]
```

**Kỳ vọng:** +10-15% chất lượng trả lời (structured, cited, on-topic)

---

### 🟠 PHASE 2: SIGNIFICANT IMPROVEMENTS (Tuần 3-4)

#### 2.1 Semantic Chunking cho Legal Documents

**Hiện tại:** Fixed 1200 chars → chunk cắt giữa điều/khoản  
**Đề xuất:** Split theo article boundaries (Điều X)

**Logic:**
```python
# Split by "Điều \d+" markers
# Keep article header with content
# Sub-chunk nếu article >1500 chars (theo khoản)
# Overlap: include article title trong mỗi chunk
```

**Metadata đã có:** `article_number`, `article_title` → chỉ cần tối ưu chunking logic

**Kỳ vọng:** +10-15% precision cho queries cụ thể ("Điều 15 quy định...")

---

#### 2.2 RRF Fusion thay Alpha Blending

**Hiện tại:** `hybrid_score = alpha * faiss_score + (1-alpha) * bm25_score`  
**Đề xuất:** Reciprocal Rank Fusion

```python
def rrf_score(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking):
            scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
```

**Ưu điểm:**
- Không cần tune alpha
- Tự nhiên merge nhiều ranking lists
- Robust hơn khi FAISS và BM25 disagree

**Kỳ vọng:** +8% recall, bền vững hơn alpha blend

---

#### 2.3 Query Decomposition (Multi-query)

**Hiện tại:** 1 query → search  
**Đề xuất:** 1 query → 2-3 variants → search → RRF merge

```python
# Original: "Giảng viên chính cần những điều kiện gì?"
# Variant 1: "Tiêu chuẩn chức danh giảng viên chính"
# Variant 2: "Yêu cầu bằng cấp kinh nghiệm giảng viên chính"
```

**Cách tạo variants:** Rule-based (synonym expansion) hoặc LLM-generated

**Kỳ vọng:** +18% recall (đặc biệt cho queries mơ hồ)

---

### 🟡 PHASE 3: OPTIMIZATION (Tháng 2-3)

#### 3.1 Evaluation Framework (RAGAS-lite)

**Hiện tại:** Không có metrics → không biết kém ở đâu  
**Đề xuất:** Implement 3 metrics cơ bản:

| Metric | Đo gì | Cách đo |
|--------|-------|---------|
| **Faithfulness** | Câu trả lời có dựa trên context? | LLM check grounding |
| **Answer Relevancy** | Trả lời đúng câu hỏi? | Semantic similarity |
| **Context Precision** | Context có liên quan? | % citations actually used |

**Batch evaluation:** 50-100 QA pairs, chạy hàng tháng, track regression

---

#### 3.2 Chain-of-Note Prompting

**Concept:** Bắt LLM ghi chú key facts trước khi trả lời

```
Prompt addition:
"Trước khi trả lời, hãy liệt kê 2-3 điểm chính từ tài liệu liên quan đến câu hỏi.
Sau đó trả lời dựa trên các điểm này."
```

**Kỳ vọng:** +10% answer quality, giảm hallucination

---

#### 3.3 ONNX Reranker Optimization

**Nếu reranking >100ms:** Convert BGE reranker sang ONNX
- 20-30% speedup trên CPU
- Effort: 2 giờ setup

---

## III. SO SÁNH LLM MODELS CÓ SẴN

### Models đang có trong hệ thống:

| Model | Size | Vietnamese | Phù hợp RAG |
|-------|------|-----------|-------------|
| **gemma-4-E2B** (đang dùng) | 2.9GB | ⚠️ Implicit | 🟡 Medium |
| qwen2.5-1.5b-instruct | 1.1GB | ✓ Explicit | 🔴 Quá nhỏ |
| vi-qwen2-1.5b-rag | 941MB | ✓ Vietnamese-tuned | 🟡 Tốt cho RAG nhưng quá nhỏ |
| Arcee-VyLinh Q4_K_M | 2.0GB | ✓ Vietnamese DPO | 🟡 3B nhưng thiếu benchmark |
| Arcee-VyLinh IQ4_XS | 1.8GB | ✓ Vietnamese DPO | 🟡 Aggressive quant |

### Models KHUYẾN NGHỊ tải thêm:

| Model | Size | Vietnamese | Ưu điểm | Khuyến nghị |
|-------|------|-----------|---------|------------|
| **Qwen2.5-3B-Instruct Q4_K_M** | ~2.0GB | ✓✓ | IFEval 77.4%, 29 ngôn ngữ | **🟢 TOP 1** |
| **Qwen2.5-3B-Instruct Q5_K_M** | ~2.8GB | ✓✓ | Chất lượng cao hơn Q4 3-5% | 🟢 Nếu đủ RAM |
| Llama-3.2-3B Q4_K_M | ~2.0GB | ⚠️ | Decode nhanh hơn 65-85 tok/s | 🟡 Backup |
| Qwen2.5-7B Q4_K_M | ~4.5GB | ✓✓ | Tốt nhất nhưng chậm 25-35 tok/s | 🟡 Nếu đủ RAM 24GB+ |

---

## IV. BẢNG TỔNG HỢP ĐỀ XUẤT

| # | Thay đổi | Impact | Effort | Timeline | ROI |
|---|---------|--------|--------|----------|-----|
| 1 | **LLM → Qwen2.5-3B** | 🔴 +15-25% quality | 1h | Tuần 1 | ⭐⭐⭐⭐⭐ |
| 2 | **Embedding → E5-large** | 🟠 +8-12% retrieval | 3h | Tuần 1 | ⭐⭐⭐⭐⭐ |
| 3 | **Prompt engineering** | 🟠 +10-15% quality | 2h | Tuần 1 | ⭐⭐⭐⭐⭐ |
| 4 | **Semantic chunking** | 🟡 +10-15% precision | 6h | Tuần 2 | ⭐⭐⭐⭐ |
| 5 | **RRF fusion** | 🟡 +8% recall | 4h | Tuần 2 | ⭐⭐⭐⭐ |
| 6 | **Query decomposition** | 🟡 +18% recall | 4h | Tuần 3 | ⭐⭐⭐⭐ |
| 7 | **RAGAS evaluation** | 🟡 Measurement | 6h | Tuần 4 | ⭐⭐⭐ |
| 8 | **Chain-of-Note prompt** | 🟢 +10% quality | 2h | Tuần 4 | ⭐⭐⭐ |
| 9 | **Few-shot examples** | 🟢 +12% quality | 2h | Tuần 4 | ⭐⭐⭐ |

---

## V. NHỮNG GÌ KHÔNG NÊN LÀM

| ❌ Skip | Lý do |
|---------|-------|
| ColBERT / SPLADE | CPU infeasible (3-10s latency) |
| Graph RAG | Quá phức tạp cho 100 chunks, cần GPU |
| Product quantization FAISS | KB quá nhỏ (30MB embedding), không cần |
| IVF index | 100 chunks → Flat nhanh hơn, 100% recall |
| Extreme quantization IQ2/IQ3 | Rủi ro cao cho legal docs |
| BGE-M3 multi-vector | CPU infeasible |
| Fine-tune custom model | Thiếu data, effort quá lớn |

---

## VI. KẾT LUẬN

### Insight chính:
1. **Model là bottleneck #1** — Gemma 2B quá nhỏ. Chuyển sang Qwen2.5-3B sẽ là thay đổi lớn nhất.
2. **Embedding là bottleneck #2** — vietnamese-bi-encoder cũ, E5-large tốt hơn rõ rệt.
3. **Prompt engineering là free win** — Cải thiện prompt không tốn latency, chỉ tốn context tokens.
4. **Collection quá nhỏ (100 chunks)** — Phần lớn advanced techniques (ColBERT, SPLADE, IVF) overkill. Focus vào chất lượng từng component thay vì scale.
5. **Thiếu evaluation** — Không biết kém ở đâu → cải tiến mù. Cần RAGAS metrics.

### Tổng estimated improvement:
- **Tuần 1-2 (Phase 1):** +25-40% overall quality
- **Tuần 3-4 (Phase 2):** +15-20% thêm
- **Tháng 2-3 (Phase 3):** +10-15% thêm + measurement capability

### Unresolved Questions:
1. Hệ thống có 80GB RAM (theo config comments) hay 16GB? → Ảnh hưởng model choice
2. Qwen2.5-3B GGUF đã có sẵn hay cần tải? 
3. User queries chủ yếu là loại nào? (specific article vs general) → Ảnh hưởng chunking priority
4. Có labeled QA pairs cho evaluation không?
5. Có plan mở rộng thêm KB khác không? → Ảnh hưởng indexing strategy

---

**Báo cáo chi tiết đầy đủ tại:**
- `plans/reports/researcher-260405-2215-modern-rag-techniques.md`
- `plans/reports/researcher-260405-2216-vietnamese-llm-comparison.md`
- `plans/reports/researcher-260405-2217-embedding-retrieval-improvements.md`
