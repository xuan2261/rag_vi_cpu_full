---
type: red-team-review
date: 2026-04-29
plan: plans/260429-2115-answer-quality-render-polish-hardening
---

# Red-Team Review

## Executive Summary

The plan is directionally correct but must avoid turning polish into a second RAG rewrite. Main risk: fixing presentation with broad regex that silently corrupts legal text. Keep all normalization line-start-only and artifact-backed.

## Findings

| Severity | Finding | Recommendation |
|----------|---------|----------------|
| High | Legal reference stripping can regress hallucination protection if relaxed too much. | Enrich valid evidence; keep stripping when valid set is reliable. Add paired positive/negative tests. |
| High | Frontend regex may alter inline `a)` legal text if too broad. | Only match `^\s*[a-h]\)\s+...` per line. Never run across paragraphs. |
| Medium | `stream_final_changed` may be a misleading metric. | Rename/split metric instead of trying to force exact stream/final equality. |
| Medium | Query expansion may increase false positives. | Add exact short expansions and verify existing skip filters still remove noise. |
| Medium | MHTML parser can produce false confidence if it checks only generic tags. | Add structure-specific assertions for query 1 and query 3. |
| Low | Single-file `static/index.html` keeps growing. | Accept for now; do not introduce build tooling just for this polish. |

## Required Plan Adjustments

- Each phase must have a failing test target before implementation.
- Live E2E must remain final acceptance, not the first feedback loop.
- Do not make low-confidence retrieval user-visible unless product explicitly asks.
- Do not add dependencies for JS testing unless existing tooling already supports it.

## Verdict

Proceed with the plan. Keep scope narrow. Frontend presentation fixes first, backend retrieval/legal hardening second.

## Unresolved Questions

- None.
