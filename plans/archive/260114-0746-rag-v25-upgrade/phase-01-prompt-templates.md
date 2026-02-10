# Phase 1: Prompt Templates Library

## Context Links
- [Brainstorm Report](../reports/brainstorm-260114-0654-rag-upgrade-implementation-plan.md)
- [routes/ask.py](../../routes/ask.py) - Lines 529-530, 805-826 (hardcoded prompts)
- [routes/state.py](../../routes/state.py) - Lines 125-126 (system_prompt setter)

## Overview

| Field | Value |
|-------|-------|
| Priority | P0 (lam dau tien) |
| Status | **DONE** |
| Effort | 1 day |
| Completed | 2026-01-14 |
| Description | Tach prompts ra khoi code Python, luu trong YAML, ho tro hot-reload |

## Key Insights

1. **Hardcoded prompts trong ask.py:**
   - Line 529: `sys = state.system_prompt`
   - Line 530: `user_prompt = f"Cau hoi: {q}\n\nThong tin tham khao:\n{context}\n\nTra loi:"`
   - Lines 815-826: Complex user prompt with formatting rules

2. **System prompt set in state.py:** Line 125-126 via `set_system_prompt()`

3. **Multiple domains needed:** Legal, Technical, General, With-History

## Requirements

### Functional
- FR-1: Load prompt templates from YAML files
- FR-2: Support variable substitution ({context}, {question}, {history})
- FR-3: Hot-reload templates without server restart
- FR-4: Fallback to default template if requested not found
- FR-5: List all available templates via API

### Non-Functional
- NFR-1: Template loading < 100ms
- NFR-2: No breaking changes to existing /ask API

## Architecture

```
prompts/
├── __init__.py
├── templates.yaml         # Main templates (qa_default, qa_with_history)
├── templates_legal.yaml   # Legal-specific templates
└── templates_technical.yaml

core/
└── prompt_manager.py      # PromptManager singleton class
```

```
PromptManager (Singleton)
├── _load_all_templates()  # Load from YAML dir
├── get_template(name)     # Get by name, fallback to default
├── reload()               # Hot-reload from disk
└── list_templates()       # Return {name: description}

PromptTemplate
├── name, description
├── system_prompt, user_prompt
├── variables: List[str]
└── render(**kwargs) -> {system, user}
```

## Related Code Files

### Files to Create
| File | LOC | Purpose |
|------|-----|---------|
| `prompts/__init__.py` | 5 | Package init |
| `prompts/templates.yaml` | 80 | Main template definitions |
| `core/prompt_manager.py` | 120 | PromptManager singleton |
| `routes/prompts.py` | 30 | Optional API endpoints |

### Files to Modify
| File | Changes |
|------|---------|
| `routes/ask.py` | Import PromptManager, use templates in Lines 529-530, 815-826 |
| `routes/state.py` | Add prompt_manager getter (optional) |
| `index_and_run.py` | Import routers (if adding /prompts API) |

## Implementation Steps

### Step 1: Create prompts directory (5 min)
```bash
mkdir -p prompts
touch prompts/__init__.py
```

### Step 2: Create templates.yaml (30 min)
```yaml
# prompts/templates.yaml
version: "1.0"
default_template: "qa_default"

templates:
  qa_default:
    name: "Default Q&A"
    description: "Template mac dinh cho hoi dap"
    system: |
      Ban la tro ly AI cua Hoc vien Hai quan Viet Nam.
      Nhiem vu: Tra loi cau hoi dua tren context duoc cung cap.
      Quy tac:
      - Chi tra loi dua tren thong tin trong context
      - Neu khong tim thay thong tin, noi ro "Khong tim thay thong tin"
      - Tra loi bang tieng Viet, ro rang, suc tich
    user: |
      [THONG TIN THAM KHAO]
      {context}

      [CAU HOI]
      {question}

      [YEU CAU BAT BUOC]
      1. CHI tra loi thong tin ve doi tuong duoc hoi
      2. KHONG dung markdown CODE BLOCK
      3. Xuong dong cho moi y
      4. Luon co trich dan [n]
    variables:
      - context
      - question

  qa_with_history:
    name: "Q&A with History"
    description: "Template co lich su hoi thoai"
    system: |
      Ban la tro ly AI cua Hoc vien Hai quan Viet Nam.
      Ban dang trong cuoc hoi thoai voi nguoi dung.
      Su dung lich su hoi thoai de hieu ngu canh.
    user: |
      [LICH SU HOI THOAI]
      {history}

      [THONG TIN THAM KHAO]
      {context}

      [CAU HOI HIEN TAI]
      {question}

      [TRA LOI]
    variables:
      - history
      - context
      - question
```

### Step 3: Create prompt_manager.py (45 min)
```python
# core/prompt_manager.py
"""Prompt Template Manager - Singleton pattern"""

import yaml
from pathlib import Path
from typing import Dict, Optional, Any
import logging

logger = logging.getLogger(__name__)

class PromptTemplate:
    """Single prompt template."""
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.description = config.get("description", "")
        self.system_prompt = config.get("system", "")
        self.user_prompt = config.get("user", "")
        self.variables = config.get("variables", [])

    def render(self, **kwargs) -> Dict[str, str]:
        """Render template with variables."""
        try:
            system = self.system_prompt.format(**kwargs) if self.system_prompt else ""
            user = self.user_prompt.format(**kwargs)
            return {"system": system.strip(), "user": user.strip()}
        except KeyError as e:
            raise ValueError(f"Missing variable {e} for template '{self.name}'")

class PromptManager:
    """Manages prompt templates with hot-reload."""
    def __init__(self, templates_dir: str = "prompts"):
        self.templates_dir = Path(templates_dir)
        self.templates: Dict[str, PromptTemplate] = {}
        self.default_template = "qa_default"
        self._load_all_templates()

    def _load_all_templates(self) -> None:
        if not self.templates_dir.exists():
            logger.warning(f"Templates dir not found: {self.templates_dir}")
            return
        for yaml_file in self.templates_dir.glob("*.yaml"):
            self._load_template_file(yaml_file)

    def _load_template_file(self, filepath: Path) -> None:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if "default_template" in data:
                self.default_template = data["default_template"]
            for name, config in data.get("templates", {}).items():
                self.templates[name] = PromptTemplate(name, config)
                logger.info(f"Loaded template: {name}")
        except Exception as e:
            logger.error(f"Failed to load {filepath}: {e}")

    def get_template(self, name: Optional[str] = None) -> PromptTemplate:
        template_name = name or self.default_template
        if template_name not in self.templates:
            logger.warning(f"Template '{template_name}' not found")
            template_name = self.default_template
        return self.templates[template_name]

    def reload(self) -> None:
        self.templates.clear()
        self._load_all_templates()
        logger.info("Templates reloaded")

    def list_templates(self) -> Dict[str, str]:
        return {name: t.description for name, t in self.templates.items()}

# Singleton
_prompt_manager: Optional[PromptManager] = None

def get_prompt_manager() -> PromptManager:
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
```

### Step 4: Integrate with ask.py (30 min)
```python
# In routes/ask.py, replace hardcoded prompts:

from core.prompt_manager import get_prompt_manager

# Before LLM call (around line 529):
prompt_manager = get_prompt_manager()
template = prompt_manager.get_template("qa_default")
rendered = template.render(context=context, question=q)

# Use rendered prompts:
out = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": rendered["system"]},
        {"role": "user", "content": rendered["user"]},
    ],
    ...
)
```

### Step 5: Add optional /prompts API (15 min)
```python
# routes/prompts.py
from fastapi import APIRouter
from core.prompt_manager import get_prompt_manager

router = APIRouter(prefix="/prompts", tags=["prompts"])

@router.get("/")
def list_prompts():
    return get_prompt_manager().list_templates()

@router.post("/reload")
def reload_prompts():
    get_prompt_manager().reload()
    return {"status": "reloaded"}
```

### Step 6: Write tests (30 min)
```python
# tests/test_prompt_manager.py
def test_load_templates():
    manager = PromptManager()
    assert "qa_default" in manager.templates

def test_render_template():
    manager = PromptManager()
    template = manager.get_template("qa_default")
    result = template.render(context="test context", question="test?")
    assert "test context" in result["user"]
    assert "test?" in result["user"]

def test_fallback_to_default():
    manager = PromptManager()
    template = manager.get_template("nonexistent")
    assert template.name == "qa_default"
```

## Todo List

- [x] Create `prompts/` directory
- [x] Create `prompts/__init__.py`
- [x] Create `prompts/templates.yaml` with qa_default, qa_with_history
- [x] Create `core/prompt_manager.py` with PromptManager singleton
- [x] Update `routes/ask.py` to use PromptManager
- [x] Create `routes/prompts.py` for API endpoints (optional)
- [x] Include router in `index_and_run.py` (optional)
- [x] Write unit tests for PromptManager
- [x] Test hot-reload functionality
- [x] Verify no regression in /ask endpoint

## Success Criteria

1. **Templates load from YAML:** `PromptManager().list_templates()` returns templates
2. **Render works:** `template.render(context="...", question="...")` returns valid prompts
3. **Hot-reload works:** Modify YAML -> call `/prompts/reload` -> new values used
4. **Backward compatible:** Existing /ask requests work unchanged
5. **Tests pass:** All new and existing tests pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| YAML syntax errors | Medium | Low | Validate on load, log errors |
| Missing variables | Medium | Medium | Clear error messages, validation |
| Performance impact | Low | Low | Cache templates after load |

## Security Considerations

- YAML files are read-only from disk, no user input
- No arbitrary code execution in templates
- Template variables are sanitized by LLM input handling

## Completion Summary

**Status:** DONE
**Completed:** 2026-01-14
**Review Score:** 9/10

### Files Created (5)
| File | LOC | Purpose |
|------|-----|---------|
| `prompts/__init__.py` | 5 | Package init |
| `prompts/templates.yaml` | 80 | Main template definitions |
| `core/prompt_manager.py` | 120 | PromptManager singleton |
| `routes/prompts.py` | 30 | API endpoints |
| `tests/test_prompt_manager.py` | ~100 | Unit tests |

### Files Modified (2)
| File | Changes |
|------|---------|
| `routes/ask.py` | Integrated PromptManager for prompt rendering |
| `index_and_run.py` | Added prompts router |

### Test Results
- **20/20 tests passed**
- Hot-reload functionality verified
- Backward compatibility confirmed

### Implementation Highlights
- Prompt templates externalized to YAML with hot-reload
- PromptManager singleton with thread-safe access
- /prompts API endpoints with localhost-only reload
- Backward compatible with existing /ask API

---

## Next Steps

After completing Phase 1:
1. Proceed to Phase 2: Conversation Memory Integration
2. Create additional domain-specific templates (legal, technical)
3. Consider adding template versioning
