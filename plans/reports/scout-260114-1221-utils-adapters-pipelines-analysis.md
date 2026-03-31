# Scout Report: Utils, Adapters, Pipelines Analysis

**Scout ID:** a532696  
**Date:** 2026-01-14 12:21  
**Project:** HVHQ RAG Vietnamese Legal QA System v2.5

---

## 1. Utils Package Overview

**Location:** d:\NCKH_2025\rag_vi_cpu_full\utils\

### 1.1 error_messages.py (~143 lines)
**Purpose:** Centralized Vietnamese error/success/warning messages

**Key Components:**
- ERROR_MESSAGES_VI - Dict of 20+ error templates
- SUCCESS_MESSAGES_VI - Success message templates
- WARNING_MESSAGES_VI - Warning templates
- INFO_MESSAGES_VI - Info templates

**Functions:**
- get_error_message(key, **kwargs)
- get_success_message(key, **kwargs)
- format_kb_list(list), format_file_size(bytes)

**Dependencies:** None (pure Python)

---

### 1.2 legal_utils.py (~276 lines)
**Purpose:** Vietnamese legal document patterns

**Key Constants:**
- RE_ARTICLE, RE_ANNEX, RE_SECTION - Regex patterns
- NEONODES - Legal structure keywords
- ROLE_HINTS, ROLE_KEYWORDS - Role detection
- EXACT_ROLE_RANK_PATTERNS - Role+rank regex
- INTENT_KWS - Intent keywords

**Functions:**
- normalize_legal_terms(text)
- detect_intents(query)
- detect_role_from_chunk(text)
- detect_role_rank_from_chunk(text) -> (role, rank)

---

### 1.3 text_utils.py (~222 lines)
**Purpose:** Vietnamese text processing

**Constants:**
- EDU_EXPANSIONS - Education query expansions
- ROLE_EXPANSIONS - Role-based expansion terms

**Functions:**
- normalize_text(t), tokenize_vi(s)
- detect_role_from_query(q)
- expand_query(q) - Enhanced with intent detection
- decompose_query_simple(q)
- cached_expand_query(q) - LRU cached (1000)

---

### 1.4 config_manager.py (~382 lines)
**Purpose:** Centralized configuration

**Config Classes:**
- ModelConfig - GGUF_PATH, EMB_MODEL_NAME, CTX_LEN
- ServerConfig - HOST, PORT, CORS_ORIGINS
- RetrievalConfig - HYBRID_ALPHA, BM25_BOOST, TOP_K
- GenerationConfig - TEMPERATURE, MAX_TOKENS
- SystemConfig - STRICT_MODE, CACHE settings

**Functions:**
- get_config(), reload_config(), validate_config()

---

## 2. Adapters Package

**Location:** d:\NCKH_2025\rag_vi_cpu_full\adapters\

### 2.1 langchain_adapter.py (~359 lines)
**Purpose:** LangChain integration

**Security:**
- KB_NAME_PATTERN regex validation
- Path traversal prevention

**Classes:**
| Class | LangChain Required |
|-------|-------------------|
| HVHQDocument | No |
| HVHQRetriever | Yes (BaseRetriever) |
| HVHQRetrieverSimple | No |

**Factory:**
- get_retriever(kb_name, top_k, use_rerank, prefer_langchain)

---

## 3. Pipelines Package

**Location:** d:\NCKH_2025\rag_vi_cpu_full\pipelines\

### 3.1 base_pipeline.py (~129 lines)
**Purpose:** Common RAG pipeline execution

**Flow:**
1. Get index, chunks, BM25
2. Hybrid search (FAISS + BM25)
3. Rerank if enabled
4. Format context
5. Render prompt template
6. LLM chat completion
7. Return {response, citations, metrics}

### 3.2 Specialized Pipelines

| Pipeline | Template | Alpha | Top-K |
|----------|----------|-------|-------|
| general_pipeline | qa_default | 0.75 | 5 |
| legal_pipeline | qa_legal | 0.70 | 8 |
| technical_pipeline | qa_technical | 0.80 | 6 |
| comparison_pipeline | qa_comparison | 0.75 | 10 |
| definition_pipeline | qa_default | 0.85 | 4 |

---

## 4. Prompt Template System

### 4.1 PromptManager (core/prompt_manager.py)
**Purpose:** Hot-reloadable prompt templates

**Key Methods:**
- get_template(name), reload(), list_templates()

### 4.2 templates.yaml - 8 Templates

| Name | Variables |
|------|-----------|
| qa_default | context, question, tail |
| qa_with_history | history, context, question |
| qa_strict | context, question |
| qa_legal | context, question |
| qa_technical | context, question |
| qa_comparison | context, question |

---

## 5. Configuration Management

### 5.1 core/config_values.py - RAGConfig Singleton

**Key Settings:**
- HYBRID_ALPHA: 0.75 (semantic/keyword balance)
- CTX_LEN: 8192 (context window)
- MAX_CONTEXT_TOKENS: 6144
- USE_RAG_FUSION, USE_CRAG_EVALUATION, USE_GRAPH_RAG
- Cache configs (embedding, rerank, retrieval)

### 5.2 config/intents.yaml

**Intents (5):**
- legal: alpha=0.70, top_k=8
- technical: alpha=0.80, top_k=6
- comparison: alpha=0.75, top_k=10
- definition: alpha=0.85, top_k=4
- general: alpha=0.75, top_k=5 (fallback)

---

## 6. Semantic Router and Conversation Memory

### 6.1 SemanticRouter (core/semantic_router.py)
**Flow:**
1. Classify intent
2. Get conversation history
3. Select template
4. Execute pipeline
5. Save to memory
6. Return RouteResult

### 6.2 IntentClassifier (core/intent_classifier.py)
- Keyword matching with diacritics removal
- Score: 0.25 per match, cap at 1.0
- Confidence threshold: 0.2

### 6.3 ConversationManager (core/conversation_memory.py)
- Sliding window (10 exchanges)
- Session timeout: 30 min
- Auto cleanup thread
- Optional disk persistence

---

## 7. File Summary

| Directory | Files | Lines | Purpose |
|-----------|-------|-------|---------|
| utils/ | 5 | ~1,023 | Core utilities |
| adapters/ | 2 | ~395 | LangChain integration |
| pipelines/ | 6 | ~195 | RAG pipelines |
| prompts/ | 2 | ~217 | Templates |
| config/ | 1 | ~124 | Intent config |
| core/ (related) | 4 | ~1,045 | Router, memory, prompts |

---

## 8. Unresolved Questions

1. Graph RAG status - USE_GRAPH_RAG config exists
2. RAG Fusion integration - USE_RAG_FUSION config exists
3. CRAG Evaluation - USE_CRAG_EVALUATION default?
4. Default embedding model - vietnamese-bi-encoder vs bge-m3?
5. Cache strategy - unified or separate?

---

*Generated by Scout Agent*
