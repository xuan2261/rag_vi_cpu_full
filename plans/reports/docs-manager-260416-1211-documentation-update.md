# Docs Manager Report - Documentation Update

**Date:** 2026-04-16
**Agent:** docs-manager
**Task:** Update all project documentation based on latest codebase state

---

## Summary

Updated 8 documentation files to reflect current codebase state.

## Changes Made

### High Priority (Completed)

#### 1. `docs/INSTALLATION.md`
| Change | Old | New |
|--------|-----|-----|
| Version header | 2.3.0 / Tháng 01/2026 | 2.5.1 / Tháng 02/2025 |
| Footer version | 2.3.0 | 2.5.1 |
| LLM models section | Outdated (Gemma 2B) | Updated (Qwen2.5-3B, Gemma-4-E2B) |
| Embedding model | bge-m3 only | bge-m3 with alternatives |
| Reranker model | bge-reranker-base | bge-reranker-v2-m3 |

#### 2. `docs/API_DOCS.md`
| Change | Old | New |
|--------|-----|-----|
| Base URL | localhost:8008 | localhost:8686 |
| All curl examples | port 8008 | port 8686 |
| All Python examples | port 8008 | port 8686 |

#### 3. `docs/project-overview-pdr.md`
| Change | Old | New |
|--------|-----|-----|
| Version | 2.5.0 / 2025-02-10 | 2.5.1 / 2025-02-13 |
| LOC table | ~31,000 total | ~20,000+ total |
| Entry point | ~1,612 LOC | ~491 LOC (refactored) |
| Core modules | 27 modules | 30 modules |
| Routes | 10 modules | 14 modules, ~80 endpoints |
| Tests | 18 files | 19 files, ~5,019 LOC |
| Model paths | qwen2.5-3b-instruct.Q4_K_M.gguf | Qwen2.5-3B-Instruct-Q5_K_M.gguf |
| PORT | 8000 | 8686 |
| HYBRID_ALPHA | 0.85 | 0.75 |
| BM25_BOOST | 0.5 | 1.0 |

### Medium Priority (Completed)

#### 4. `docs/system-architecture.md`
| Change | Old | New |
|--------|-----|-----|
| PORT in config group | 8000 | 8686 |
| Docker compose port | 8000:8000 | 8686:8686 |

#### 5. `docs/codebase-summary.md`
| Change | Old | New |
|--------|-----|-----|
| Total LOC | ~28,000 | ~20,000+ |
| Unit Tests | ~311+ | ~311+ (19 files, ~5,019 LOC) |
| API Endpoints | 66 | ~80 |
| PORT | 8000 | 8686 |
| HYBRID_ALPHA | 0.85 | 0.75 |

### Low Priority (Completed)

#### 6. `docs/API_REFERENCE.md`
| Change | Old | New |
|--------|-----|-----|
| Version footer | 2.5.0 | 2.5.1 |
| Last Updated | January 2025 | April 2026 |

#### 7. `docs/DEVELOPER_GUIDE.md`
| Change | Old | New |
|--------|-----|-----|
| API docs reference | API_DOCS.md | API_REFERENCE.md |

#### 8. `docs/code-standards.md`
| Change | Old | New |
|--------|-----|-----|
| Version | 2.5.0 / 2025-02-10 | 2.5.1 / 2025-02-13 |

#### 9. `docs/project-roadmap.md`
| Change | Old | New |
|--------|-----|-----|
| v2.5.0 date | 2025-01-14 | 2025-02-14 |

### Skipped (Not Found / Already Updated)

| File | Reason |
|------|--------|
| docs/MODULES.md | No reference to API_DOCS.md found - already correct |
| docs/CHANGELOG.md | Stats already accurate |

---

## Key Stats Updated

| Metric | Before | After |
|--------|--------|-------|
| Total LOC | ~28,000 | ~20,000+ |
| API Endpoints | 66 | ~80 |
| Test Files | 18 | 19 |
| Test LOC | ~3,100 | ~5,019 |
| Default Port | 8000/8008 | 8686 |
| HYBRID_ALPHA | 0.85 | 0.75 |

---

## Unresolved Questions

None.

---

## Next Steps

- Consider splitting large docs if they exceed 800 LOC limit
- Add missing sections to INSTALLATION.md: Semantic Router config, Intent config, Pipelines, LangChain adapter, Response Validator
- Update CHANGELOG.md with latest changes if any after Feb 2025
