# Code Review Report: Phase 4 - Semantic Router

**Date:** 2026-01-14 11:24
**Reviewer:** code-reviewer
**Scope:** Phase 4 Semantic Router implementation for RAG v2.5 upgrade

---

## Code Review Summary

### Scope
- Files reviewed: 12 new files, 3 modified files
- Lines of code analyzed: ~1,500 LOC
- Review focus: Security, performance, architecture, YAGNI/KISS/DRY, error handling, backward compatibility
- Test results: 292 passed, 2 skipped (25 Phase 4 tests passed)

### Overall Assessment

**Score: 8.5/10**

Phase 4 implementation is well-structured, follows KISS/DRY principles, and integrates cleanly with existing codebase. The keyword-based intent classification is lightweight and efficient. Code is readable with proper error handling and fallback mechanisms.

---

## Critical Issues

**None found.**

---

## High Priority Findings

### H1: Thread Safety - Double-Check Locking Pattern Incomplete

**File:** `core/intent_classifier.py` (lines 245-252)

```python
def get_intent_classifier(config_path: str = "config/intents.yaml") -> IntentClassifier:
    global _classifier
    if _classifier is None:  # First check without lock
        with _classifier_lock:
            if _classifier is None:  # Second check with lock
                _classifier = IntentClassifier(config_path)
    return _classifier
```

**Issue:** Pattern is correct but `config_path` parameter is ignored after first initialization. If called with different paths, singleton returns wrong instance.

**Impact:** Medium - Could cause confusion in testing or multi-KB scenarios.

**Recommendation:** Either remove `config_path` param or document singleton behavior clearly.

---

### H2: Regex Injection Protection - Good but Verify

**File:** `core/intent_classifier.py` (line 210)

```python
if re.search(rf"\b{re.escape(kw_lower)}\b", query) or kw_lower in query:
```

**Status:** GOOD - `re.escape()` properly used to prevent regex injection from keywords in config.

---

## Medium Priority Improvements

### M1: Plan File Status Not Updated

**File:** `plans/260114-0746-rag-v25-upgrade/phase-04-semantic-router.md`

**Issue:** Plan status still shows `pending` (line 14) but implementation is complete.

**Recommendation:** Update status to `completed` and check all TODO items.

---

### M2: Scoring Algorithm Could Be Clearer

**File:** `core/intent_classifier.py` (lines 216-221)

```python
# Score: 0.25 per match, capped at 1.0
score = min(1.0, len(matched) * 0.25)
# Small bonus for having more matches (up to 0.15)
bonus = min(0.15, (len(matched) - 1) * 0.05) if len(matched) >= 2 else 0
```

**Observation:** Different from plan (which used ratio-based scoring). Current approach gives significant score even with 1 match, which is good for recall.

**Status:** Acceptable - documented in code comments.

---

### M3: Missing Input Length Validation in /ask/classify

**File:** `routes/ask.py` (lines 1156-1158)

```python
class ClassifyRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=10000, description="Query to classify")
```

**Status:** GOOD - Pydantic validation present, matches AskReq constraints.

---

### M4: Conversation Memory Error Handling

**File:** `core/semantic_router.py` (lines 108-115)

```python
if session_id:
    try:
        from core.conversation_memory import get_conversation_manager
        conv_manager = get_conversation_manager()
        session = conv_manager.get_or_create_session(session_id)
        history = session.get_context(max_turns=5)
    except Exception as e:
        logger.warning(f"Could not get conversation history: {e}")
```

**Status:** GOOD - Graceful fallback when conversation memory fails.

---

### M5: Lazy Import Could Be Optimized

**File:** `core/semantic_router.py` (lines 132-138)

```python
# Fallback: lazy import general pipeline
try:
    from pipelines.general_pipeline import general_pipeline
    pipeline = general_pipeline
    self.pipelines["general"] = general_pipeline
except ImportError:
    logger.error("Could not import general_pipeline")
```

**Observation:** Import happens inside route() which is called frequently. Should be in __init__.

**Status:** Minor - only triggered on error path.

---

## Low Priority Suggestions

### L1: Confidence Threshold Mismatch

**Config:** `config/intents.yaml` line 122: `confidence_threshold: 0.2`
**Code:** `core/intent_classifier.py` line 58: `self.confidence_threshold = 0.3`

**Observation:** Default in code (0.3) differs from config (0.2). Config value overrides, so this is fine, but could cause confusion.

---

### L2: Add Metrics Logging for Classification Time

**File:** `core/intent_classifier.py`

**Suggestion:** Track classification time for NFR-1 (< 50ms) monitoring.

```python
import time
start = time.perf_counter()
# ... classification logic ...
classification_time = time.perf_counter() - start
logger.debug(f"Classification took {classification_time*1000:.1f}ms")
```

---

### L3: Pipeline Module Docstrings Could Be More Detailed

**Files:** `pipelines/legal_pipeline.py`, `pipelines/technical_pipeline.py`, etc.

**Observation:** Docstrings are brief. Consider adding parameter descriptions for maintainability.

---

## Positive Observations

1. **Clean Architecture:** Clear separation between intent classification, routing, and pipeline execution
2. **DRY Principle:** `base_pipeline.py` consolidates common RAG logic - all specialized pipelines reuse it
3. **KISS Principle:** Keyword matching is simple and effective for Vietnamese domain
4. **Thread Safety:** Proper double-check locking with threading.Lock
5. **Graceful Fallback:** Multiple fallback layers (unknown pipeline -> general, error -> error response)
6. **Backward Compatibility:** `/ask` response maintains existing schema, adds `intent` field non-breaking
7. **Hot Reload:** `reload()` method allows updating intents without restart
8. **Vietnamese Support:** Diacritics removal enables ASCII keyword matching with Vietnamese queries
9. **Test Coverage:** 25 comprehensive tests covering all major paths
10. **Security:** `yaml.safe_load()` used, `re.escape()` for keywords, path validation in AskReq

---

## Recommended Actions

| Priority | Action | File |
|----------|--------|------|
| 1 | Update plan status to `completed` | phase-04-semantic-router.md |
| 2 | Mark all TODO items as done | phase-04-semantic-router.md |
| 3 | Consider removing unused `config_path` param in singleton | intent_classifier.py |
| 4 | Add classification time logging | intent_classifier.py |

---

## Metrics

| Metric | Value |
|--------|-------|
| Test Coverage | 25/25 tests passed (100%) |
| All Tests | 292 passed, 2 skipped |
| Syntax Check | All files compile successfully |
| Security Issues | 0 critical, 0 high |
| Backward Compatibility | Maintained |

---

## Task Completion Verification

### Files Created (Plan vs Actual)
| Planned File | Created | Status |
|--------------|---------|--------|
| config/intents.yaml | Yes | Complete |
| core/intent_classifier.py | Yes | Complete |
| core/semantic_router.py | Yes | Complete |
| pipelines/__init__.py | Yes | Complete |
| pipelines/base_pipeline.py | Yes | Complete |
| pipelines/general_pipeline.py | Yes | Complete |
| pipelines/legal_pipeline.py | Yes | Complete |
| pipelines/technical_pipeline.py | Yes | Complete |
| pipelines/comparison_pipeline.py | Yes | Complete |
| pipelines/definition_pipeline.py | Yes | Complete |
| tests/test_intent_classifier.py | Yes | Complete |
| tests/test_semantic_router.py | Yes | Complete |

### Files Modified (Plan vs Actual)
| Planned Modification | Done | Status |
|---------------------|------|--------|
| routes/ask.py - Add intent to response | Yes | Complete |
| routes/ask.py - Add /ask/classify endpoint | Yes | Complete |
| routes/state.py - Add semantic_router getters | Yes | Complete |
| prompts/templates.yaml - Add qa_legal, qa_technical, qa_comparison | Yes | Complete |

### Success Criteria
| Criteria | Met |
|----------|-----|
| Intent classification works | Yes |
| Routing to correct pipeline | Yes |
| Pipeline optimization (alpha, top_k) | Yes |
| Response includes intent | Yes |
| Fallback to general | Yes |
| All tests pass | Yes |
| Performance < 50ms | Likely (needs runtime verification) |

---

## Unresolved Questions

1. **Performance Benchmark:** Runtime classification time not measured - should verify NFR-1 (< 50ms) in production
2. **A/B Testing:** No mechanism to compare pipeline effectiveness yet (mentioned as future work)

---

**Conclusion:** Phase 4 implementation is complete and production-ready. Minor improvements suggested but no blocking issues. Recommend updating plan file status and proceeding to next phase.
