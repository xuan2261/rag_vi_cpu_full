# Scout Report: Static/Frontend & Configuration Analysis

**ID:** a339a62 | **Date:** 2026-01-14 13:42

---

## Static/Frontend Analysis

### HTML Pages (5 files)

| File | Purpose |
|------|---------|
| `static/index.html` | Main chat UI - HQHQ AI Assistant (dark/light theme, markdown render, streaming) |
| `static/analytics.html` | Analytics dashboard - charts, stats, queries history |
| `static/enhanced_debug_dashboard.html` | Debug session viewer with metrics cards |
| `static/logging_dashboard.html` | Log viewer dashboard |
| `static/rag_debug_dashboard.html` | RAG pipeline debug dashboard |

### JS Libraries (offline support)

| File | Purpose |
|------|---------|
| `static/libs/chart.min.js` | Chart.js - data visualization |
| `static/libs/marked.min.js` | Markdown parser |
| `static/libs/purify.min.js` | DOMPurify - XSS prevention |

### Frontend Architecture

- **Single-page apps** - Each HTML is self-contained with inline CSS/JS
- **Dark theme default** - CSS variables for theming (`--bg-primary`, `--accent`, etc.)
- **Vietnamese UI** - All labels in Vietnamese
- **API integration** - Fetches from `/api/analytics/*`, `/ask/stream`, etc.
- **Security** - DOMPurify sanitization for user content
- **Responsive** - Media queries for mobile/tablet

---

## Configuration Analysis

### Root Config Files

#### `app_config.json` (Runtime State)
```json
{
  "version": "2.0",
  "model_settings": {
    "llm_model_path": "models/model/Arcee-VyLinh.Q4_K_M.gguf",
    "embedding_model_path": "models/embedding/vietnamese-bi-encoder",
    "reranker_model_path": "models/bge-reranker-v2-m3",
    "context_length": 8192,
    "gpu_layers": 0,
    "threads": 8,
    "hybrid_alpha": 0.7,
    "bm25_boost": 1.0,
    "top_k_default": 3
  },
  "ui_settings": {
    "theme": "dark",
    "force_vietnamese": true,
    "use_hybrid_search": true,
    "use_reranker": true
  }
}
```

#### `app_config.py` (Config Manager - 358 lines)
- **Dataclasses:** `ModelSettings`, `UISettings`, `AppConfig`
- **Features:** Thread-safe (RLock), JSON persistence, hot-reload
- **Singleton:** `get_app_config()` returns global instance
- **Settings lookup:** Cascades through custom → main → model → UI settings

#### `config/intents.yaml` (Semantic Router - Phase 4)
```yaml
intents:
  legal:      # Phap luat - alpha: 0.7, top_k: 8
  technical:  # Ky thuat - alpha: 0.8, top_k: 6  
  comparison: # So sanh - alpha: 0.75, top_k: 10
  definition: # Dinh nghia - alpha: 0.85, top_k: 4
  general:    # Default fallback
routing:
  confidence_threshold: 0.2
```

### Docker Setup

#### `docker-compose.yml`
```yaml
services:
  rag-app:
    ports: ["8000:8000"]
    volumes: [data, index, models, logs]
    healthcheck: /api/v1/health/live
  
  prometheus:  # Optional monitoring profile
    ports: ["9090:9090"]
  
  grafana:     # Optional monitoring profile
    ports: ["3000:3000"]
```

---

## Key Findings

### Frontend Architecture
- 5 HTML dashboards, all self-contained
- Offline-capable with bundled libs (Chart.js, Marked, DOMPurify)
- Consistent dark theme design system
- XSS-safe content rendering

### Configuration Patterns
- **Layered config:** JSON file + Python dataclass manager
- **Intent routing:** YAML-based semantic router for query classification
- **Model paths:** Local GGUF/HuggingFace models (CPU-optimized)

### Deployment Setup
- Docker Compose with optional Prometheus/Grafana monitoring
- Volume mounts for data persistence
- Health check endpoint configured

---

## File Summary

```
static/
├── index.html                    # Main chat UI
├── analytics.html                # Usage analytics
├── enhanced_debug_dashboard.html # Debug viewer
├── logging_dashboard.html        # Log dashboard
├── rag_debug_dashboard.html      # RAG debug
└── libs/
    ├── chart.min.js
    ├── marked.min.js
    └── purify.min.js

config/
└── intents.yaml                  # Semantic router config

Root:
├── app_config.json               # Runtime settings
├── app_config.py                 # Config manager
└── docker-compose.yml            # Container orchestration
```

---

## Unresolved Questions

None - analysis complete.
