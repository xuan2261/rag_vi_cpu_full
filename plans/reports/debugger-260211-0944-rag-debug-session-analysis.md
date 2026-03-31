# RAG Debug Session Analysis

**Session:** `debug_1770777670255`
**Date:** 2026-02-11 09:41:10 - 09:41:32
**Analyst:** debugger agent

---

## 1. Session Overview

| Field | Value |
|---|---|
| **Question** | "khi nao thi duoc mien dieu kien ngoai ngu?" |
| **Knowledge Base** | `chucdanh` |
| **Total Duration** | **21.77s** |
| **Mode** | RAG Streaming |
| **LLM Model** | Arcee-VyLinh.Q4_K_M.gguf |
| **Embedding Model** | vietnamese-bi-encoder (RoBERTa, 768d) |
| **Hybrid Search** | Enabled (alpha=0.85) |
| **Reranker** | FlagEmbedding (enabled) |
| **Multi-hop** | Disabled |
| **Errors** | 0 |

---

## 2. Pipeline Trace (7 Steps)

### Step 1: `request_start` (0.6ms)
- Function: `api_ask_stream` (line 466)
- top_k=5, use_hybrid=true, use_reranker=true, force_vietnamese=true, streaming=true

### Step 2: `query_preprocessing` (398ms)
- Function: `hybrid_search` (line 824)
- Query normalized (unchanged)
- **Query augmented** with expansion terms: "dieu kien yeu cau toi thieu tieu chuan can co ngoai ngu bac khung 6 bac yeu cau tieu chuan can co tieng anh bac khung nang luc"
- Pool: 80/100 chunks, parallel search enabled

### Step 3: `hybrid_fusion` (45ms)
- Function: `hybrid_search` (line 1048)
- Fusion alpha=0.85 (semantic-heavy), BM25 boost=0.5
- Total candidates: 89

**FAISS (semantic) top-5:**

| Chunk ID | Score |
|---|---|
| 6 (Dieu 7 - Mien ngoai ngu) | **0.644** |
| 74 | 0.336 |
| 77 | 0.313 |
| 58 | 0.313 |
| 79 | 0.304 |

**BM25 (keyword) top-5:**

| Chunk ID | Score |
|---|---|
| 23 | 24.17 |
| 14 | 24.05 |
| 15 | 23.67 |
| 21 | 23.33 |
| 94 | 23.14 |

**Nhan xet:** FAISS da xac dinh dung chunk #6 (Dieu 7 - mien ngoai ngu) voi score vuot troi (0.644 vs 0.336). BM25 khong tim duoc chunk nay trong top-5 -- cho thay semantic search hieu qua hon keyword search cho cau hoi nay.

**Final fused scores top-5:**

| Chunk ID | Final Score |
|---|---|
| **6** (Dieu 7) | **0.876** |
| 74 | 0.339 |
| 58 | 0.319 |
| 77 | 0.299 |
| 79 | 0.298 |

Chunk #6 chiem uu the tuyet doi (0.876) nho fusion alpha=0.85 uu tien semantic.

### Step 4: `function_hybrid_search` (46ms)
- Top-10 results returned to reranker
- Chunk #6 (Dieu 7) dung dau, cac chunk con lai la cac dieu khoan khac (Dieu 76, 60, 79, 81, 43, 52, 55, 40, 61) -- chua "ngoai ngu" nhu dieu kien chuc danh nhung khong lien quan den "mien".

### Step 5: `reranking` (3.06s) -- **BOTTLENECK #2**
- Function: `rerank_passages` (line 1252)
- Model: FlagEmbedding, batch_size=8
- Input: 10 passages -> Output: **1 passage** (filtered by threshold)

**Reranker scores:**

| Chunk | Rerank Score | Verdict |
|---|---|---|
| **Dieu 7 (Mien ngoai ngu)** | **0.9701** | PASS |
| Dieu 61 (Quay phim) | 0.0021 | REJECT |
| Dieu 60 (Chu nhiem phim) | 0.0020 | REJECT |
| Dieu 79 (Phong vien) | 0.0019 | REJECT |
| Dieu 81 (Phong vien cao cap) | 0.0017 | REJECT |
| Dieu 76 (PP vien VH) | 0.0017 | REJECT |
| Dieu 52 (Dao dien dien anh) | 0.0017 | REJECT |
| Dieu 40 (Huan luyen mua) | 0.0012 | REJECT |
| Dieu 43 (Dao dien san khau) | 0.0011 | REJECT |
| Dieu 55 (Bien kich) | 0.0010 | REJECT |

**Nhan xet:** Reranker hoat dong **rat hieu qua**. Score improvement = 0.969 (gap giua #1 va #2). Chi 1 passage vuot threshold, loai bo 9 passages nhieu/khong lien quan. Day la ket qua ly tuong.

### Step 6: `llm_generation` (18.26s) -- **BOTTLENECK #1 (84% tong thoi gian)**
- Function: `create_streaming_response_generator` (line 337)
- Prompt length: 990 chars, Context length: 691 chars
- Temperature: 0.1, Max tokens: 1500
- **Generation time: 4.25s** (actual token generation)
- **Total LLM step: 18.26s** (includes model loading/warmup overhead?)
- Tokens used: 24
- **TPS: 5.65 tokens/second**
- Answer length: 462 chars

### Step 7: `response_complete` (~0ms)
- Citations: 1
- Context passages: 1
- Total time: 21.36s
- Breakdown: retrieval=3.11s, generation=4.25s, overhead=~14s

---

## 3. Final Answer

```
- Duoc mien dieu kien ve ngoai ngu neu co bang tot nghiep dai hoc, sau dai hoc ve ngoai ngu.
- Hoac co bang tot nghiep dai hoc, sau dai hoc o nuoc ngoai.
- Hoac co bang tot nghiep dai hoc, sau dai hoc tai co so dao tao bang tieng nuoc ngoai tai Viet Nam.

Dieu kien cu the:
1. Tu du 52 tuoi doi voi nam va tu du 47 tuoi doi voi nu tinh den ngay 31/12 cua nam xet duyet nang ngach chuc danh.
- Dieu nay ap dung cho cac truong hop duoc mien dieu kien ve ngoai ngu.
```

**Danh gia chat luong:** Cau tra loi **thieu 2 truong hop** so voi nguon (Dieu 7):
- Thieu: "Duoc nha nuoc cong nhan Giao su, Pho Giao su"
- Dieu kien tuoi (52 nam/47 nu) bi dat sai vi tri (xuat hien nhu "dieu kien cu the" thay vi la mot truong hop mien)
- Nhin chung: **~70% chinh xac**, co cau truc hop ly nhung khong day du.

---

## 4. Performance Breakdown

| Phase | Time (s) | % Total | Status |
|---|---|---|---|
| Request start | 0.001 | 0.0% | OK |
| Query preprocessing | 0.398 | 1.8% | OK |
| Hybrid fusion | 0.045 | 0.2% | OK |
| Hybrid search total | 0.046 | 0.2% | OK |
| **Reranking** | **3.063** | **14.1%** | Acceptable |
| **LLM generation** | **18.260** | **83.9%** | BOTTLENECK |
| Response complete | 0.000 | 0.0% | OK |
| **Total** | **21.77** | **100%** | |

---

## 5. Performance Bottlenecks

### Bottleneck #1: LLM Generation (18.26s / 84%)
- **Root cause:** Massive gap giua generation_time (4.25s) va total step time (18.26s) => ~14s overhead
- 14s unaccounted -- co the la: model loading, KV cache warmup, prompt processing, hoac streaming overhead
- TPS = 5.65 -- thap nhung chap nhan cho CPU inference voi Q4_K_M quantization
- Chi 24 tokens reported -- co the la tokens_used chi dem prompt tokens hoac co van de voi token counting

### Bottleneck #2: Reranking (3.06s / 14%)
- 3s cho 10 passages la hop ly voi CPU cross-encoder
- Co the giam neu giam so passages dau vao (hien tai top_k=10 cho reranker)

---

## 6. Key Findings

### Positive
1. **0 errors** - pipeline chay on dinh
2. **Retrieval cuc ky chinh xac** - chunk Dieu 7 duoc xac dinh dung tu buoc FAISS (0.644) va duoc reranker xac nhan (0.970)
3. **Reranker loc hieu qua** - loai 9/10 passages nhieu, chi giu 1 passage dung
4. **Query augmentation** hoat dong tot - bo sung keywords lien quan
5. **Hybrid fusion** voi alpha=0.85 phu hop -- semantic dominates dung muc dich

### Issues
1. **LLM answer thieu thong tin** - Thieu truong hop "Giao su, Pho Giao su" va sap xep dieu kien tuoi khong ro rang
2. **14s overhead** trong LLM step chua duoc giai thich -- can profile ky hon
3. **Token count bat thuong** - 24 tokens cho 462 chars la qua thap, co the bug trong token counting
4. **Memory usage = 0** cho tat ca steps -- metric nay co ve khong duoc implement

---

## 7. Recommendations

| Priority | Action | Impact |
|---|---|---|
| HIGH | Profile LLM step de xac dinh 14s overhead (model load vs prompt processing vs streaming) | Giam 50%+ tong thoi gian |
| HIGH | Fix token counting -- 24 tokens cho 462 chars la sai | Metrics chinh xac |
| MEDIUM | Implement memory_usage tracking (hien tai luon = 0) | Monitoring |
| MEDIUM | Review prompt template -- LLM bo sot thong tin tu context | Chat luong tra loi |
| LOW | Giam reranker input tu 10 xuong 5 passages | Giam ~1.5s reranking |

---

## Unresolved Questions

1. Tai sao LLM step mat 18.26s nhung generation_time chi 4.25s? 14s overhead la gi cu the?
2. Token count = 24 la dem gi? Prompt tokens hay output tokens? Neu output thi 462 chars / 24 tokens = ~19 chars/token -- bat thuong.
3. Memory usage = 0 cho moi step -- do chua implement hay loi do?
4. Tai sao LLM bo sot truong hop "Giao su/Pho Giao su" du co trong context?
