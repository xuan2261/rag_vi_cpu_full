---
status: brainstorm-complete
date: 2026-05-19
topic: KB auto-routing — giải bài toán end-user không biết chọn KB
related_research: ../reports/researcher-multi-kb-routing.md
next: /ck:plan
---

# Brainstorm Summary — KB Auto-Routing cho HVHQ RAG

## 1. Problem Statement

**Vấn đề gốc:** Hệ RAG hiện đẩy gánh nặng "biết câu hỏi này thuộc KB nào" sang end-user. Khi >20 KB (dynamic), không học viên/giảng viên nào biết "Tiêu chuẩn giảng viên chính" thuộc `chucdanh` hay `daotao`. Hậu quả: chọn KB sai → retrieval miss → bot trả lời "không tìm thấy" hoặc trả lời từ KB sai → mất niềm tin.

**Trạng thái hiện tại** (scout codebase):
- KB selection thủ công qua dropdown (`static/index.html:3607`).
- `routes/ask.py:53` mặc định `kb="default"`.
- `semantic_router` route theo INTENT (legal/technical/...), KHÔNG route theo KB.
- KBs hiện: `chucdanh`, `daotao` (+ `default`). Dự kiến >20 KB.
- `KBManager` đã có `display_name` + `description` per KB nhưng không dùng cho routing.

**Constraints (đã verify):**
- Offline, CPU-only.
- Embedding `bge-m3` đã load → tái dùng cho routing, **không cần model mới**.
- LLM (Gemma 2B / Vistral 7B) trên CPU = 2-5s → **cấm** dùng LLM ở routing layer.
- Cross-KB query "hiếm khi" → **không cần** federated search ở MVP.

## 2. Requirements (Discovery output)

| # | Item | Giá trị cụ thể |
|---|---|---|
| 1 | Expected output | (a) Auto-router module mới + (b) descriptor schema mở rộng KBMetadata + (c) UI 2 tier (end-user ẩn KB, admin full) + (d) integration vào `/ask` |
| 2 | Acceptance | End-user gửi câu hỏi không kèm KB → bot tự chọn đúng KB hoặc disambiguate; admin vẫn có dropdown override |
| 3 | Scope OUT | Federated multi-KB search; LLM-based router; auto-train classifier; descriptor authoring UI nâng cao (chỉ form đơn giản trong MVP) |
| 4 | Constraints | CPU-only; reuse bge-m3; reuse rrf_fusion + reranker hiện có; integrate `core/auth.require_admin` cho role gating |
| 5 | Touchpoints | `core/kb_manager.py` (descriptor schema), `core/semantic_router.py` (kb router mới), `routes/ask.py` (route trước khi pipeline), `static/index.html` (UI tier), `core/auth.py` (role gate) |

## 3. Evaluated Approaches

### A — Embedding-only Router (đơn giản)
- ✅ Đơn giản, latency <1ms after embed
- ⚠️ Routing kém khi chủ đề chồng lấn (chucdanh ↔ daotao về tiêu chuẩn giảng viên)
- ⚠️ Phụ thuộc 100% vào chất lượng descriptor
- **Verdict:** Underpowered cho >20 KB

### B — LLM-based Router
- ✅ Chính xác semantic cao nhất
- ❌ **Killer:** 2-5s/query trên CPU = nhân đôi end-user latency
- ❌ Không scale prompt khi N KB lớn
- **Verdict:** Loại

### C — Hybrid (Embedding + 3-zone confidence) ⭐ Chosen
- Embedding shortlist + margin-based 3-zone (silent/badge/disambiguate)
- LLM tiebreaker → **đã thay** bằng cross-KB rerank (research insight)
- **Verdict:** Chosen, refined với research findings

## 4. Final Solution — Approach C v2

### 4.1 Architecture (5 stages)

```
Query
  │
  ▼
[Stage 1] Pre-router gate (chitchat bypass)
  • Keyword whitelist + chitchat-centroid distance
  • Chitchat → trả lời trực tiếp, không vào RAG
  │ non-chitchat
  ▼
[Stage 2] Session-lock check
  • Có session_kb đang lock?
  • Pronoun ref ({nó, đó, vừa rồi}) + len<15 → inherit prev KB
  • Topic-shift: cosine_dist(query, session_centroid) > 0.4 → re-route
  │ unlock or no lock
  ▼
[Stage 3] KB Router
  • Short query (<4 tokens) → BM25 over descriptor keywords
  • Else: query_emb · descriptor_vectors[N]
  • Decision rules:
    - top1_sim < 0.3 (absolute floor) → DISAMBIGUATE
    - margin > 0.15 (δ_high) → SILENT route
    - margin > 0.05 (δ_low) → BADGE route "Đang tìm: X"
    - else → CROSS-KB RERANK (top-2 KBs, RRF merge, rerank, KB của doc top-1 thắng)
  │
  ▼
[Stage 4] Existing pipeline (hybrid search + RRF + rerank + LLM)
  │
  ▼
[Stage 5] CRAG-style post-validation
  • If max_rerank_score < 0.25 AND routing_margin < δ_high:
      → retry với KB-2
      → log low-confidence event cho admin
  • Sau 2 lần liên tiếp route đúng cùng KB → lock vào session
```

### 4.2 Descriptor Schema (mở rộng `KBMetadata`)

```python
{
  "kb_name": "quy_che_dao_tao",
  "display_name": "Quy chế đào tạo",
  "description": "Quy định tuyển sinh, học phần, thi cử, xét tốt nghiệp tại HVHQ",
  "sample_queries": [...8-12 câu, LLM-assisted offline + admin duyệt...],
  "tags": ["đào tạo", "học phần", "thi cử"],
  "descriptor_vector": [...1024 dim, cached, recompute khi sample_queries thay đổi...],
  "centroid_vector": [...1024 dim, mean của top-K chunk embeddings, recompute khi rebuild index...],
  "embedding_model_hash": "<hash of bge-m3 model file>",  # detect stale
  "go_live": false,  # KB chưa đủ ≥8 sample_queries → không đưa vào routing pool
  "last_descriptor_update": "..."
}
```

### 4.3 Sample Query Generation Workflow (LLM-assisted, offline)

1. Admin tạo KB + upload tài liệu.
2. Trigger button "Generate sample queries" → script offline:
   - Sample 5-10 chunks đại diện từ KB
   - LLM (chạy 1 lần, không trong critical path) sinh 15 candidate queries
3. Admin duyệt/sửa/loại candidate → ≥8 queries.
4. Khi đạt ≥8, set `go_live=true` → KB vào routing pool.

### 4.4 Threshold Calibration (auto)

1. Ở mỗi KB: lấy `sample_queries` làm positive labels.
2. Calibration script:
   - Run routing trên toàn bộ sample_queries từ tất cả KBs
   - Plot margin distribution của correct routings
   - δ_high = 80th percentile; δ_low = 20th percentile; abs_floor = mean - 2σ của top1_sim
3. Lưu thresholds vào `app_config.json` → admin chỉnh tay được.
4. Auto re-calibrate khi: thêm KB mới hoặc sample_queries thay đổi >20%.

### 4.5 UI — Two-Tier (role-gated qua `require_admin`)

**End-user view** (default):
- KHÔNG có dropdown KB.
- Sau khi route: badge nhỏ "🔍 Đang tìm trong: Quy chế đào tạo" (clickable → "tìm trong nguồn khác").
- Disambiguation prompt conversational: "Câu hỏi của bạn có thể liên quan đến (1) Quy chế đào tạo hoặc (2) Chương trình đào tạo. Bạn muốn tìm hiểu cái nào?"
- Cap 1 disambiguation/session → fallback cross-KB rerank.

**Admin view** (role: admin):
- Full dropdown override.
- Hiển thị routing confidence + top-3 candidates + raw scores.
- Toggle "Force KB" override toàn session.
- Routing analytics dashboard (KB distribution, low-confidence rate, override rate, top route-mismatched queries).

## 5. Implementation Considerations

### 5.1 Module placement
- **New:** `core/kb_router.py` — KB selection logic (Stages 1-3, 5)
- **New:** `core/kb_descriptor.py` — schema + descriptor builder + LLM-assisted sample generator
- **New:** `scripts/calibrate_kb_router.py` — offline calibration
- **Extend:** `core/kb_manager.py` — descriptor CRUD
- **Extend:** `routes/ask.py` — invoke kb_router trước pipeline
- **Extend:** `routes/knowledge_base.py` — endpoints cho descriptor + go_live + sample generation
- **Extend:** `static/index.html` — role detection + 2 view + badge + disambiguation modal
- **Extend:** `routes/analytics.py` — routing metrics

### 5.2 Reuse existing
- `bge-m3` embedding (already loaded)
- `core/rrf_fusion.py` cho cross-KB rerank
- `core/rerank` cho cross-KB tiebreaker
- `core/conversation_memory.py` cho session_id scoping
- `core/auth.py:require_admin` cho role gating
- `core/embedding_migration_routes.py` hook cho descriptor re-embed khi thay model
- `core/semantic_router.py` (intent) — chạy SAU kb_router trong cùng /ask flow

### 5.3 Migration strategy
- Existing 2 KBs (`chucdanh`, `daotao`) tạo descriptor manually + LLM-assisted samples.
- Backward-compat: nếu request chứa explicit `kb` field, **bypass router** (admin behavior).
- Default behavior change từ "kb=default" → "kb=auto" (auto-detect).

## 6. Risks & Mitigations

| # | Risk | Severity | Mitigation MVP |
|---|---|---|---|
| 1 | Descriptor authoring quality | 🔴 High | Force min 8 sample_queries; KB không đạt → `go_live=false`; LLM-assisted sinh candidate → giảm ma sát |
| 2 | Cold-start KB mới | 🟡 Medium | Same as #1 + admin shadow-test page (defer Phase 2) |
| 3 | Reranker latency cho disambiguation | 🟡 Medium | Path rare → P95 +200-400ms acceptable. Monitor qua analytics. |
| 4 | Embedding model migration → descriptor stale | 🟡 Medium | `embedding_model_hash` trong descriptor; hook `embedding_migration_routes.py` auto re-embed |
| 5 | Session lock + multi-user | 🟢 Low | Verified: `conversation_memory` scope theo session_id |
| 6 | Vietnamese tokenizer cho BM25 fallback | 🟢 Low | Tái dùng BM25 tokenizer của search hiện có |
| 7 | Disambiguation loop | 🟡 Medium | Cap 1/session → fallback federated cross-KB rerank |
| 8 | Calibration không có labeled data | 🟡 Medium | Sample_queries chính là labeled set → đủ cho first calibration |
| 9 | KB proliferation làm routing degrade | 🔴 High (long-term) | Defer Phase 2: 2-level taxonomy (5 domain → KBs trong domain) |

## 7. Success Metrics

**Routing accuracy** (calibration set):
- Top-1 accuracy ≥ 85% trên held-out sample_queries
- Top-2 accuracy ≥ 95%

**End-user UX**:
- % disambiguation prompts < 15% (cao hơn → descriptor kém)
- % user override (admin tier) < 10%

**Latency**:
- Routing overhead vs baseline /ask: P95 < 50ms (silent route)
- Disambiguation path P95 < 1s

**Operational**:
- 100% KB có ≥8 sample_queries trước go_live
- 0 production query route tới KB có `go_live=false`

## 8. Validation Plan

1. **Unit tests:** descriptor schema, threshold logic, 3-zone decision, session-lock heuristics.
2. **Integration tests:** /ask end-to-end với auto-route trên 2 KBs hiện tại.
3. **Calibration test:** chạy calibration script, verify thresholds in expected range.
4. **Manual QA:** 30 query thực tế (admin chuẩn bị) → đo top-1/top-2 accuracy.
5. **A/B regression:** so sánh /ask sync output trước/sau khi bật auto-route trên 100 baseline queries (đảm bảo không regression khi user truyền explicit kb).

## 9. Phases (high-level — chi tiết do /ck:plan tạo)

| Phase | Scope | Dep |
|---|---|---|
| 01 | Descriptor schema + KBManager extension + migration cho 2 KBs hiện có | — |
| 02 | LLM-assisted sample generator (offline script) + admin endpoint trigger | 01 |
| 03 | Core kb_router (Stage 3 — embedding + 3-zone + cross-KB rerank fallback) | 01 |
| 04 | Pre-router intent gate (Stage 1 — chitchat bypass) | 03 |
| 05 | Session-lock + topic-shift detection (Stage 2) | 03 |
| 06 | CRAG-style post-validation (Stage 5) | 03 |
| 07 | Calibration script + threshold persistence | 03 |
| 08 | Integration vào routes/ask.py + backward-compat | 03-06 |
| 09 | UI 2-tier (end-user view + admin view) | 08 |
| 10 | Routing analytics dashboard | 08 |
| 11 | Tests (unit + integration + manual QA) | 01-10 |
| 12 | Docs update (`./docs`) | 01-11 |

## 10. Next Steps

1. Run `/ck:plan` với file này làm input → tạo phase-by-phase implementation plan.
2. Phase 1 chạy trước → unblock các phase khác.
3. Sau Phase 1 → có thể làm Phase 2 + 3 song song (script offline vs router core).

## 11. Out of Scope (Phase 2+)

- Federated multi-KB search (cho cross-KB query)
- 2-level KB taxonomy (khi >50 KB)
- Admin shadow-test page (paste 10 query, xem routing top-3 trước go-live)
- Dynamic per-KB threshold
- BM25 + embedding hybrid routing (RRF cross-signal)
- Hard negative mining cho descriptors

## 12. Unresolved Questions

1. **Reranker latency budget:** P95 acceptable cho disambiguation path là bao nhiêu? Cần đo thực tế trên hệ hiện tại trước khi lock số.
2. **Sub-KB split decision:** KB "đào tạo" có nên split (quy_che / chuong_trinh / hoc_vu) trước khi build router? Cần domain expert (HVHQ admin) quyết.
3. **LLM nào cho sample-query generation:** dùng LLM đang load (Gemma/Vistral) chạy offline 1 lần, hay export ra LLM cloud-side (chỉ admin chạy 1 lần)?
4. **Migration UI cho 2 KBs hiện có:** auto-migrate (gen samples + admin duyệt sau) hay block đến khi admin manual nhập?

---

**Status:** brainstorm-complete, ready for `/ck:plan`
