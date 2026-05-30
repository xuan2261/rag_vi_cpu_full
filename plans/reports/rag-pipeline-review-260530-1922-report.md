# RAG Pipeline Adversarial Review — 260530-1922

**Scope:** core/{search,rrf_fusion,query,context+context_pkg,semantic_router,intent_classifier,chitchat_gate,crag_evaluation,response_validator+validation/*,kb_router*,kb_resolver,qa,chunking}.py, core/pipeline_executor.py (holds hybrid_search/rerank), adapters/langchain_adapter.py, pipelines/*.

**Verdict:** Routing/fusion mostly sound but two silent correctness regressions defeat features the system claims to provide (per-pipeline alpha tuning; LLM-groundedness hallucination check). Plus a sub-chunk dedup collision that drops content, and an O(N) per-request re-encode.

**Counts:** CRITICAL 0 · HIGH 4 · MEDIUM 6 · LOW 5

---

## HIGH

### H1 — Per-pipeline `alpha` is silently discarded (whole point of 5 pipelines defeated)
`pipelines/base_pipeline.py:44` extracts `alpha = config.get("alpha", 0.75)` but **never passes it** to `state.hybrid_search(...)` (`base_pipeline.py:57-65`). legal=0.7, technical=0.8, definition=0.85, comparison=0.75 search_configs are dead — every pipeline uses `_cfg.HYBRID_ALPHA` (pipeline_executor.py:132). The semantic router differentiates pipelines but the fusion-weight differentiation is a no-op.
**Failure:** legal queries (keyword-heavy, want low alpha) get the same semantic-dominant fusion as definition queries. Tuning has no effect.
**Fix:** pass `alpha=alpha` (and honor `use_rerank`) into `hybrid_search`. Same defect in `adapters/langchain_adapter.py:104` — `hybrid_alpha` stored on retriever, never forwarded to `_perform_search`/`hybrid_search`.

### H2 — Groundedness hallucination check is dead code; only hedge-phrase counting runs
`assess_hallucination_score` (token-overlap groundedness, hallucination_check.py:72) is exported + tested but **never consulted in the validation decision**. `ResponseValidator.validate` (response_validator_core.py:69) calls only `_assess_hallucination_risk` = `assess_hallucination_risk` (hedging-phrase counter). `is_valid` (line 72) ignores groundedness entirely.
**Failure:** an LLM that fabricates content *confidently* (no "có thể", "thường thì" hedges) scores `risk="low"` → passes validation even when zero answer tokens appear in the retrieved context. The actual anti-hallucination signal is bypassed.
**Fix:** wire `assess_hallucination_score(response, context)` into `validate()` with the calibrated 0.5 threshold; add to `issues` when exceeded.

### H3 — Sub-chunks of oversized articles collide in RRF + multi-hop dedup → content dropped
Dedup key is `(meta.source, meta.order)` in `rrf_fusion.fuse_with_rrf` (rrf_fusion.py:127) and `multi_hop_context` (search.py:602). But `legal_chunk_article_based` assigns **the same `order`** to every sub-chunk of one split article (chunking.py:111 loop var `order` is per-article; sub-chunks at line 134 don't bump it — only `sub_chunk` field differs, which is not in the key).
**Failure:** any article long enough to trigger `_split_article_if_needed` (>3600 chars) produces N sub-chunks with identical dedup keys. RRF fusion merges them into one; multi_hop keeps only the first (`seen` set). Later sub-chunks (conditions, sub-sections) silently vanish from candidates.
**Fix:** include a disambiguator in the key, e.g. `(source, order, meta.get("sub_chunk", 0))` or `meta.get("span_start")`.

### H4 — Canonical-answer path re-reads CSV and re-encodes all canonical questions every request
`qa.try_canonical_answer` (qa.py:23-33) opens the CSV and calls `emb_model.encode(qs, ...)` over **all** canonical questions on **every** call. No caching of the canonical embedding matrix.
**Failure:** O(N_canonical) CPU embedding encodes per query on a CPU-only deployment; latency scales with the canonical set and blocks the request.
**Fix:** precompute + cache `emb_c` (and parsed qs/ans) keyed by file mtime; only encode the incoming `q_text` per call.

---

## MEDIUM

### M1 — Single go_live KB always routes SILENT, bypassing `abs_floor`
`KBRouter._decide` (kb_router.py:222-230): `if len(scored)==1` returns `SILENT` with `confidence=top.similarity` **without** the `top.similarity < abs_floor` check applied in the multi-candidate branch (line 232).
**Failure:** in a single-KB (or single-survivor) deployment, a totally unrelated/garbage query (similarity ~0.02) is auto-routed with high-confidence SILENT mode instead of DISAMBIGUATE. No "I'm not sure" path.
**Fix:** apply `abs_floor` gate to the single-candidate branch too.

### M2 — Invalid citations all rewritten to the *last* citation number
`citation_validator.validate_citations_against_query` (citation_check path: context_pkg/citation_validator.py:42) replaces every out-of-range `[k]` with `[max_valid_citation]`.
**Failure:** if the LLM emits `[9]` against 3 passages, it's rewritten to `[3]` — pointing the user at an unrelated source rather than flagging/removing. Silent mis-citation worse than a dangling ref.
Also two parallel validators disagree on the denominator: this one uses `len(citations)`; `validation/citation_check.validate_citation_range` uses `len(chunks)`. If citations != chunks count, one passes while the other fails.
**Fix:** strip invalid refs (or mark) rather than remap to last; unify the passage-count source.

### M3 — Intent keyword match falls back to raw substring → false routing
`intent_classifier._calculate_keyword_score` (intent_classifier.py:210): `re.search(\b kw \b) or kw_lower in query`. The substring fallback (after diacritic stripping) makes short keywords match inside larger words.
**Failure:** keyword "so" (so sánh) matches "so" inside "phương án **so**…" or diacritic-stripped collisions; mis-scores intent and routes to the wrong pipeline/template.
**Fix:** drop the bare-substring fallback, or require it only for multi-word keywords / length ≥ 4.

### M4 — `crag_lite_filter` mutates caller-shared doc dicts
crag_evaluation.py:197 does `doc["crag_score"] = score` on the input list (also `rrf_score` in fuse is copied, but crag is not).
**Failure:** the same chunk dict instances are shared across cache/other requests in-process; concurrent grading writes interleave `crag_score`. (rerank_passages already fixed this by copying — crag did not.)
**Fix:** copy dicts before annotating, as `rerank_passages` does (`[dict(p) for p in docs]`).

### M5 — `format_context_with_token_limit` can return empty context for one oversized passage
search.py:391 `break`s on the first item exceeding `max_tokens`. On the first iteration (`total_tokens==0`) a single item larger than `max_tokens` yields zero lines → empty context. Dynamic per-passage sizing (line 345) only triggers when `n_items>1`, so a lone large passage keeps the 800-char default but a caller-supplied large `max_passage_chars` (or pre-expanded text) can still exceed.
**Failure:** LLM receives empty context → "not found" answer despite a valid retrieved passage.
**Fix:** always include at least the first (compressed/truncated-to-fit) item before breaking.

### M6 — BM25 `argpartition` with `effective_pool == 0` selects the whole corpus
pipeline_executor.py:210 `np.argpartition(scores, -effective_pool)[-effective_pool:]`. If `effective_pool==0` (pool=0 or empty-chunk edge), `[-0:]` == `[0:]` → returns *all* indices, and `argpartition(scores, 0)` is a near-no-op.
**Failure:** degenerate pool config silently widens BM25 to the full corpus instead of returning nothing. Low likelihood (default pool>0) but unguarded.
**Fix:** early-return empty when `effective_pool<=0`.

---

## LOW

- **L1** `reorder_context` (search.py:427) checks only `items[0]` for `rerank_score`; if the first item lacks it but others have it, no reorder happens. Use `any(...)`.
- **L2** `pick_rerank_winner` (kb_router_tiebreak.py:142) ties on exact float equality `rerank_score == top_score`; normalize=True scores can collide spuriously or never tie. Use a small epsilon band.
- **L3** `_ensure_descriptor_vector` single-flight (kb_router.py:140-165): key popped in producer `finally` before late waiters call `fut.result`; a 3rd caller arriving in that window creates a second Future → duplicate encode. Pop after result is consumed or keep keyed by completion.
- **L4** `generate_query_variants_*` return the **escaped** query (rrf_fusion.py:50,88) as the search string; `escape_user_query` artifacts feed FAISS/BM25, slightly perturbing retrieval. Escape for prompt only, search on raw-normalized.
- **L5** `adaptive_passage_selection` (pipeline_executor.py:44) is defined but not invoked by `base_pipeline` — score-gap filtering advertised in design is not actually applied in the default path. Either wire it in or remove.

---

## Positive observations
- `rerank_passages` correctly copies passage dicts before mutating `rerank_score`/`low_confidence` (pipeline_executor.py:377) — in-worker race already handled.
- KB router fails *closed* on stale/unknown embedding hash and on zero-norm query vectors (kb_router.py:99-111, 280).
- `simple_chunk` validates `overlap < chunk_size` to prevent infinite loop (chunking.py:309-317).
- Embedding cache HIT/MISS path keyed on expanded query (pipeline_executor.py:155).
- Tiebreak RRF keys on `(kb, source, order)` — correctly avoids the cross-KB collision that H3 hits intra-KB.
- Pipeline exception in `SemanticRouter.route` is caught with a correlation id and a generic user message — no stack trace leaks (semantic_router.py:184-198).

---

## Unresolved questions
1. H1: is the alpha drop intentional (config-global alpha preferred) or a regression? If intentional, the per-pipeline `alpha` keys in `config/intents.yaml` are misleading and should be removed.
2. H3: confirm whether oversized-article splitting is actually exercised by the current corpus (any article > 3600 chars). If never triggered, H3 is latent not active — still fix the key.
3. H2: was the groundedness score deliberately demoted to advisory after FP issues, or is non-wiring an oversight? Calibration fixture exists (threshold 0.5) implying it was meant to gate.
4. M1: is the deployment single-KB today? If so M1 is active on every off-topic query.
