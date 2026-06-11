---
name: project-safety-modules-gaps
description: Known trust-boundary gaps in the Phase 01/02 safety modules (upload/path/output/prompt) and the missing requirements.txt
metadata:
  type: project
---

Safety-module review findings (2026-06-08) for `core/{upload,path,output,prompt}_safety.py`.

**Fact (RESOLVED 2026-06-10):** Top-level pinned `requirements.txt` now exists (pip-chill output, top-level pins only — transitive deps like numpy/uvicorn omitted but resolve via faiss-cpu/fastapi). `bleach==6.1.0` declared, so `output_safety.sanitize_answer` now takes the bleach allowlist path. Note: project code imports numpy DIRECTLY (kb_router, pipeline_executor) but numpy is only a transitive pin — latent fragility, not a build breaker.
**Why:** Deps consolidated into a primary manifest in P02 of the 36-findings remediation.
**How to apply:** Docker build now viable. P04 also fixed the entity-encoding XSS bypass: `sanitize_answer` now `html.unescape`-loops (cap 5) BEFORE stripping, so `jav&#x61;script:` collapses to the literal the denylist catches. Verified by tests/test_output_safety_entity_encoded_xss_neutralized.py.

**Fact:** `output_safety.sanitize_answer` regex fallback is NOT an allowlist — it strips only enumerated block tags + `on*=` handlers + literal `javascript:/data:/vbscript:`. HTML-entity-encoded protocols (e.g. `jav&#x61;script:`) and arbitrary non-block tags survive. Authors declare the regex authoritative (test file comment) but `static/libs/purify.min.js` is the real backstop.
**Why:** Offline-CPU tool deliberately avoided a hard bleach dep.
**How to apply:** Any output-safety change must verify the entity-encoding bypass, not just the standard vectors the existing tests cover.

**Fact:** `prompt_safety._ROLE_PREFIX_RE` strips `AI:`/`Human:`/`System:` after `.!?` or 2+ spaces, which corrupts legitimate Vietnamese ("Học máy. AI: ..."). The "does not corrupt Vietnamese" test only checks first-two-words survival, so it cannot catch this. The role-prefix strip is also NOT logged (delimiter strip IS logged at `:85`).
**How to apply:** When touching prompt_safety, the corpus-corruption guarantee is overstated — verify against real `AI:`/`Human:`-after-sentence prose. See [[feedback-recurring-rag-bugs]] (dead-validation pattern also recurs: `upload_safety.py:177` validates `.xlsx/.pptx` never in ALLOWED_EXTENSIONS).
