# Báo Cáo Chi Tiết: Kế Hoạch Nâng Cấp RAG HVHQ

**Ngày:** 2026-01-14 | **Version:** 1.0 | **Loại:** Implementation Plan

---

## Executive Summary

Dựa trên yêu cầu đã xác định, báo cáo này chi tiết kế hoạch triển khai **4 tính năng mới** cho hệ thống RAG HVHQ.

### Quyết Định Cuối Cùng

| Feature | Quyết Định | Lý Do |
|---------|-----------|-------|
| Multi-model Gateway | ❌ **Bỏ** | Offline 100% |
| **Semantic Router** | ✅ **Làm** | Nhiều loại câu hỏi |
| **Prompt Templates** | ✅ **Làm** | Thường xuyên chỉnh prompts |
| **Conversation Memory** | ✅ **Làm** | Chat nhiều lượt |
| **LangChain Adapter** | ✅ **Làm** | Chia sẻ/tích hợp |

### Tổng Effort Ước Tính

| Feature | Effort | Priority |
|---------|--------|----------|
| Prompt Templates | 1 ngày | P0 (làm đầu tiên) |
| Conversation Memory | 2 ngày | P1 |
| LangChain Adapter | 2 ngày | P2 |
| Semantic Router | 4 ngày | P3 |
| **Tổng** | **9 ngày** | |

---

## I. Kiến Trúc Tổng Quan

### Kiến Trúc Hiện Tại (v2.3)

```
┌─────────┐     ┌─────────────┐     ┌─────────┐     ┌─────────┐
│  Query  │────▶│   Hybrid    │────▶│ Rerank  │────▶│   LLM   │
│         │     │   Search    │     │         │     │  (GGUF) │
└─────────┘     └─────────────┘     └─────────┘     └─────────┘
                      │
            ┌─────────┴─────────┐
            ▼                   ▼
       ┌─────────┐         ┌─────────┐
       │  FAISS  │         │  BM25   │
       └─────────┘         └─────────┘
```

### Kiến Trúc Mới (v2.5)

```
┌─────────┐     ┌─────────────┐     ┌─────────────┐
│  Query  │────▶│ Conversation│────▶│  Semantic   │
│         │     │   Memory    │     │   Router    │
└─────────┘     └─────────────┘     └─────────────┘
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    ▼                     ▼                     ▼
              ┌───────────┐         ┌───────────┐         ┌───────────┐
              │  Legal    │         │ Technical │         │  General  │
              │ Pipeline  │         │ Pipeline  │         │ Pipeline  │
              └─────┬─────┘         └─────┬─────┘         └─────┬─────┘
                    │                     │                     │
                    └──────────┬──────────┴──────────┬──────────┘
                               ▼                     ▼
                    ┌─────────────────┐    ┌─────────────────┐
                    │  Prompt Template│    │   LangChain     │
                    │     Library     │    │    Adapter      │
                    └────────┬────────┘    └────────┬────────┘
                             │                      │
                             ▼                      ▼
                    ┌─────────────────┐    ┌─────────────────┐
                    │    LLM (GGUF)   │    │  External Apps  │
                    └─────────────────┘    └─────────────────┘
```

---

## II. Feature 1: Prompt Templates Library

### 2.1 Mục Tiêu

- Tách prompts ra khỏi code Python
- Dễ dàng chỉnh sửa mà không cần restart server
- Version control prompts
- Hỗ trợ nhiều domain (legal, technical, general)

### 2.2 Cấu Trúc File

```
rag_vi_cpu_full/
├── prompts/
│   ├── __init__.py
│   ├── templates.yaml          # Main template file
│   ├── templates_legal.yaml    # Legal-specific
│   ├── templates_technical.yaml
│   └── loader.py               # Template loader
├── core/
│   └── prompt_manager.py       # Prompt management class
```

### 2.3 Schema Template

```yaml
# prompts/templates.yaml
version: "1.0"
default_template: "qa_default"

templates:
  qa_default:
    name: "Default Q&A"
    description: "Template mặc định cho hỏi đáp"
    system: |
      Bạn là trợ lý AI của Học viện Hải quân Việt Nam.
      Nhiệm vụ: Trả lời câu hỏi dựa trên context được cung cấp.
      Quy tắc:
      - Chỉ trả lời dựa trên thông tin trong context
      - Nếu không tìm thấy thông tin, nói rõ "Không tìm thấy thông tin"
      - Trả lời bằng tiếng Việt, rõ ràng, súc tích
    user: |
      Context:
      {context}

      Câu hỏi: {question}

      Trả lời:
    variables:
      - context
      - question

  qa_legal:
    name: "Legal Q&A"
    description: "Template cho câu hỏi pháp luật"
    system: |
      Bạn là chuyên gia pháp luật quân sự Việt Nam.
      Nhiệm vụ: Trả lời câu hỏi pháp lý với trích dẫn chính xác.
      Quy tắc:
      - Trích dẫn chính xác số điều, khoản, điểm
      - Ghi rõ nguồn văn bản (Luật, Nghị định, Thông tư)
      - Giải thích ngắn gọn ý nghĩa
    user: |
      Văn bản pháp luật liên quan:
      {context}

      Câu hỏi pháp lý: {question}

      Trả lời (kèm trích dẫn):

  qa_technical:
    name: "Technical Q&A"
    description: "Template cho câu hỏi kỹ thuật"
    system: |
      Bạn là chuyên gia kỹ thuật hải quân.
      Nhiệm vụ: Giải thích vấn đề kỹ thuật rõ ràng.
      Quy tắc:
      - Giải thích từng bước nếu cần
      - Sử dụng thuật ngữ chuyên ngành kèm giải thích
      - Có thể đưa ví dụ minh họa
    user: |
      Tài liệu kỹ thuật:
      {context}

      Câu hỏi: {question}

      Giải thích:

  qa_with_history:
    name: "Q&A with Conversation History"
    description: "Template có lịch sử hội thoại"
    system: |
      Bạn là trợ lý AI của Học viện Hải quân Việt Nam.
      Bạn đang trong cuộc hội thoại với người dùng.
      Sử dụng lịch sử hội thoại để hiểu ngữ cảnh.
    user: |
      Lịch sử hội thoại:
      {history}

      Context mới:
      {context}

      Câu hỏi hiện tại: {question}

      Trả lời:
    variables:
      - history
      - context
      - question
```

### 2.4 Implementation Code

```python
# core/prompt_manager.py
"""
Prompt Template Manager for RAG HVHQ
Manages loading, caching, and rendering of prompt templates.
"""

import yaml
from pathlib import Path
from typing import Dict, Optional, Any
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


class PromptTemplate:
    """Single prompt template with rendering capability."""

    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.description = config.get("description", "")
        self.system_prompt = config.get("system", "")
        self.user_prompt = config.get("user", "")
        self.variables = config.get("variables", [])

    def render(self, **kwargs) -> Dict[str, str]:
        """Render template with provided variables."""
        try:
            system = self.system_prompt.format(**kwargs) if self.system_prompt else ""
            user = self.user_prompt.format(**kwargs)
            return {"system": system.strip(), "user": user.strip()}
        except KeyError as e:
            raise ValueError(f"Missing variable {e} for template '{self.name}'")


class PromptManager:
    """
    Manages prompt templates with hot-reload support.

    Usage:
        manager = PromptManager()
        prompt = manager.get_template("qa_legal")
        rendered = prompt.render(context="...", question="...")
    """

    def __init__(self, templates_dir: str = "prompts"):
        self.templates_dir = Path(templates_dir)
        self.templates: Dict[str, PromptTemplate] = {}
        self.default_template: str = "qa_default"
        self._load_all_templates()

    def _load_all_templates(self) -> None:
        """Load all YAML template files from templates directory."""
        if not self.templates_dir.exists():
            logger.warning(f"Templates directory not found: {self.templates_dir}")
            return

        for yaml_file in self.templates_dir.glob("*.yaml"):
            self._load_template_file(yaml_file)

    def _load_template_file(self, filepath: Path) -> None:
        """Load templates from a single YAML file."""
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
        """Get template by name, falls back to default."""
        template_name = name or self.default_template
        if template_name not in self.templates:
            logger.warning(f"Template '{template_name}' not found, using default")
            template_name = self.default_template
        return self.templates[template_name]

    def reload(self) -> None:
        """Hot-reload all templates from disk."""
        self.templates.clear()
        self._load_all_templates()
        logger.info("Templates reloaded")

    def list_templates(self) -> Dict[str, str]:
        """List all available templates with descriptions."""
        return {name: t.description for name, t in self.templates.items()}


# Singleton instance
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    """Get or create singleton PromptManager instance."""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
```

### 2.5 Integration Point

```python
# Trong routes/ask.py hoặc index_and_run.py

from core.prompt_manager import get_prompt_manager

def generate_response(query: str, context: str, template_name: str = None):
    manager = get_prompt_manager()
    template = manager.get_template(template_name)

    rendered = template.render(
        context=context,
        question=query
    )

    # Gọi LLM với rendered prompts
    response = llm.generate(
        system_prompt=rendered["system"],
        user_prompt=rendered["user"]
    )
    return response
```

### 2.6 API Endpoint (Optional)

```python
# routes/prompts.py
from fastapi import APIRouter
from core.prompt_manager import get_prompt_manager

router = APIRouter(prefix="/prompts", tags=["prompts"])

@router.get("/")
def list_prompts():
    """List all available prompt templates."""
    return get_prompt_manager().list_templates()

@router.post("/reload")
def reload_prompts():
    """Hot-reload prompts from disk."""
    get_prompt_manager().reload()
    return {"status": "reloaded"}
```

---

## III. Feature 2: Conversation Memory

### 3.1 Mục Tiêu

- Lưu lịch sử hội thoại theo session
- Hỗ trợ follow-up questions
- Sliding window để giới hạn context size
- Session timeout tự động cleanup

### 3.2 Cấu Trúc File

```
rag_vi_cpu_full/
├── core/
│   └── conversation_memory.py   # Memory management
├── routes/
│   └── ask.py                   # Updated with session support
```

### 3.3 Implementation Code

```python
# core/conversation_memory.py
"""
Conversation Memory Manager for multi-turn chat support.
Implements sliding window memory with automatic session cleanup.
"""

import time
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Deque
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurn:
    """Single turn in a conversation."""
    role: str  # "user" or "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class ConversationSession:
    """A conversation session with history."""
    session_id: str
    history: Deque[ConversationTurn] = field(default_factory=lambda: deque(maxlen=10))
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    metadata: Dict = field(default_factory=dict)

    def add_turn(self, role: str, content: str) -> None:
        """Add a turn to conversation history."""
        self.history.append(ConversationTurn(role=role, content=content))
        self.last_active = time.time()

    def get_history_text(self, max_turns: int = 5) -> str:
        """Get formatted history text for prompt injection."""
        recent = list(self.history)[-max_turns:]
        lines = []
        for turn in recent:
            prefix = "User" if turn.role == "user" else "Assistant"
            lines.append(f"{prefix}: {turn.content}")
        return "\n".join(lines)

    def is_expired(self, timeout_seconds: int = 1800) -> bool:
        """Check if session has expired (default 30 minutes)."""
        return (time.time() - self.last_active) > timeout_seconds


class ConversationMemory:
    """
    Manages conversation sessions with automatic cleanup.

    Usage:
        memory = ConversationMemory()
        session = memory.get_or_create_session("user-123")
        session.add_turn("user", "Điều 15 là gì?")
        session.add_turn("assistant", "Điều 15 quy định về...")

        # Next turn
        history = session.get_history_text()
        # Use history in prompt
    """

    def __init__(
        self,
        max_sessions: int = 1000,
        session_timeout: int = 1800,  # 30 minutes
        cleanup_interval: int = 300,   # 5 minutes
        window_size: int = 10
    ):
        self.sessions: Dict[str, ConversationSession] = {}
        self.max_sessions = max_sessions
        self.session_timeout = session_timeout
        self.window_size = window_size
        self._lock = threading.Lock()

        # Start cleanup thread
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            args=(cleanup_interval,),
            daemon=True
        )
        self._cleanup_thread.start()

    def get_or_create_session(self, session_id: str) -> ConversationSession:
        """Get existing session or create new one."""
        with self._lock:
            if session_id not in self.sessions:
                if len(self.sessions) >= self.max_sessions:
                    self._evict_oldest()
                self.sessions[session_id] = ConversationSession(
                    session_id=session_id,
                    history=deque(maxlen=self.window_size)
                )
                logger.debug(f"Created new session: {session_id}")
            return self.sessions[session_id]

    def get_session(self, session_id: str) -> Optional[ConversationSession]:
        """Get session if exists, None otherwise."""
        return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        with self._lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
                return True
            return False

    def clear_session_history(self, session_id: str) -> bool:
        """Clear history but keep session."""
        session = self.sessions.get(session_id)
        if session:
            session.history.clear()
            return True
        return False

    def _evict_oldest(self) -> None:
        """Evict oldest session when at capacity."""
        if not self.sessions:
            return
        oldest_id = min(
            self.sessions.keys(),
            key=lambda k: self.sessions[k].last_active
        )
        del self.sessions[oldest_id]
        logger.debug(f"Evicted oldest session: {oldest_id}")

    def _cleanup_loop(self, interval: int) -> None:
        """Background thread to cleanup expired sessions."""
        while True:
            time.sleep(interval)
            self._cleanup_expired()

    def _cleanup_expired(self) -> None:
        """Remove expired sessions."""
        with self._lock:
            expired = [
                sid for sid, session in self.sessions.items()
                if session.is_expired(self.session_timeout)
            ]
            for sid in expired:
                del self.sessions[sid]
            if expired:
                logger.info(f"Cleaned up {len(expired)} expired sessions")

    def get_stats(self) -> Dict:
        """Get memory statistics."""
        return {
            "active_sessions": len(self.sessions),
            "max_sessions": self.max_sessions,
            "session_timeout": self.session_timeout,
            "window_size": self.window_size
        }


# Singleton instance
_conversation_memory: Optional[ConversationMemory] = None


def get_conversation_memory() -> ConversationMemory:
    """Get or create singleton ConversationMemory instance."""
    global _conversation_memory
    if _conversation_memory is None:
        _conversation_memory = ConversationMemory()
    return _conversation_memory
```

### 3.4 API Integration

```python
# routes/ask.py (updated)

from core.conversation_memory import get_conversation_memory
from core.prompt_manager import get_prompt_manager

@router.post("/ask")
async def ask_question(request: AskRequest):
    session_id = request.session_id or generate_session_id()

    # Get conversation memory
    memory = get_conversation_memory()
    session = memory.get_or_create_session(session_id)

    # Get history for context
    history = session.get_history_text(max_turns=5)

    # Choose template based on whether we have history
    template_name = "qa_with_history" if history else "qa_default"

    # Get prompt template
    prompt_manager = get_prompt_manager()
    template = prompt_manager.get_template(template_name)

    # Render prompt
    rendered = template.render(
        history=history,
        context=retrieved_context,
        question=request.question
    )

    # Generate response
    response = llm.generate(rendered["system"], rendered["user"])

    # Save to history
    session.add_turn("user", request.question)
    session.add_turn("assistant", response)

    return {
        "answer": response,
        "session_id": session_id
    }


@router.post("/ask/clear-history")
async def clear_history(session_id: str):
    """Clear conversation history for a session."""
    memory = get_conversation_memory()
    success = memory.clear_session_history(session_id)
    return {"success": success}
```

### 3.5 Frontend Integration

```javascript
// static/index.html (JavaScript addition)

class ChatSession {
    constructor() {
        this.sessionId = localStorage.getItem('sessionId') || this.generateId();
        localStorage.setItem('sessionId', this.sessionId);
    }

    generateId() {
        return 'session-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9);
    }

    async ask(question) {
        const response = await fetch('/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                question: question,
                session_id: this.sessionId
            })
        });
        return response.json();
    }

    async clearHistory() {
        await fetch('/ask/clear-history', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: this.sessionId })
        });
    }

    newSession() {
        this.sessionId = this.generateId();
        localStorage.setItem('sessionId', this.sessionId);
    }
}

const chatSession = new ChatSession();
```

---

## IV. Feature 3: LangChain Adapter

### 4.1 Mục Tiêu

- Wrap HVHQ retriever thành LangChain-compatible
- Cho phép external systems import và sử dụng
- Tương thích với LangChain chains và agents

### 4.2 Cấu Trúc File

```
rag_vi_cpu_full/
├── adapters/
│   ├── __init__.py
│   └── langchain_adapter.py
```

### 4.3 Implementation Code

```python
# adapters/langchain_adapter.py
"""
LangChain Adapter for HVHQ RAG System.
Allows HVHQ retriever to be used within LangChain ecosystem.

Usage:
    from adapters.langchain_adapter import HVHQRetriever

    retriever = HVHQRetriever(kb_name="default")
    docs = retriever.get_relevant_documents("Điều 15 là gì?")

    # Or use with LangChain chains
    from langchain.chains import RetrievalQA
    chain = RetrievalQA.from_chain_type(
        llm=your_llm,
        retriever=retriever
    )
"""

from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

# Check if LangChain is available
try:
    from langchain.schema import Document
    from langchain.callbacks.manager import CallbackManagerForRetrieverRun
    from langchain_core.retrievers import BaseRetriever
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    logger.warning("LangChain not installed. Adapter will not be functional.")


@dataclass
class HVHQDocument:
    """Document representation for non-LangChain usage."""
    page_content: str
    metadata: Dict[str, Any]


if LANGCHAIN_AVAILABLE:
    class HVHQRetriever(BaseRetriever):
        """
        LangChain-compatible retriever wrapping HVHQ hybrid search.

        Attributes:
            kb_name: Knowledge base name to search
            top_k: Number of documents to retrieve
            use_rerank: Whether to use reranking
            hybrid_alpha: Balance between semantic and keyword search
        """

        kb_name: str = "default"
        top_k: int = 5
        use_rerank: bool = True
        hybrid_alpha: float = 0.75

        class Config:
            arbitrary_types_allowed = True

        def __init__(
            self,
            kb_name: str = "default",
            top_k: int = 5,
            use_rerank: bool = True,
            hybrid_alpha: float = 0.75,
            **kwargs
        ):
            super().__init__(**kwargs)
            self.kb_name = kb_name
            self.top_k = top_k
            self.use_rerank = use_rerank
            self.hybrid_alpha = hybrid_alpha

            # Import HVHQ components
            from routes.state import get_app_state
            self._app_state = get_app_state()

        def _get_relevant_documents(
            self,
            query: str,
            *,
            run_manager: Optional[CallbackManagerForRetrieverRun] = None
        ) -> List[Document]:
            """
            Retrieve documents relevant to query.

            Args:
                query: Search query
                run_manager: Callback manager (optional)

            Returns:
                List of LangChain Document objects
            """
            try:
                # Call HVHQ hybrid search
                results = self._app_state.hybrid_search(
                    query=query,
                    kb_name=self.kb_name,
                    top_k=self.top_k * 2,  # Get more for reranking
                    alpha=self.hybrid_alpha
                )

                # Optionally rerank
                if self.use_rerank and results:
                    results = self._app_state.rerank_passages(
                        query=query,
                        passages=results,
                        top_k=self.top_k
                    )
                else:
                    results = results[:self.top_k]

                # Convert to LangChain Documents
                documents = []
                for r in results:
                    doc = Document(
                        page_content=r.get("text", r.get("content", "")),
                        metadata={
                            "source": r.get("source", "unknown"),
                            "score": r.get("score", 0.0),
                            "chunk_id": r.get("chunk_id", ""),
                            "kb_name": self.kb_name
                        }
                    )
                    documents.append(doc)

                return documents

            except Exception as e:
                logger.error(f"Error retrieving documents: {e}")
                return []

        async def _aget_relevant_documents(
            self,
            query: str,
            *,
            run_manager: Optional[CallbackManagerForRetrieverRun] = None
        ) -> List[Document]:
            """Async version of document retrieval."""
            # For now, delegate to sync version
            # Can be optimized with async search later
            return self._get_relevant_documents(query, run_manager=run_manager)


class HVHQRetrieverSimple:
    """
    Simple retriever that works without LangChain dependency.
    Use this for basic integration without full LangChain ecosystem.
    """

    def __init__(
        self,
        kb_name: str = "default",
        top_k: int = 5,
        use_rerank: bool = True
    ):
        self.kb_name = kb_name
        self.top_k = top_k
        self.use_rerank = use_rerank

        from routes.state import get_app_state
        self._app_state = get_app_state()

    def retrieve(self, query: str) -> List[HVHQDocument]:
        """
        Retrieve documents for a query.

        Returns:
            List of HVHQDocument objects
        """
        results = self._app_state.hybrid_search(
            query=query,
            kb_name=self.kb_name,
            top_k=self.top_k * 2
        )

        if self.use_rerank and results:
            results = self._app_state.rerank_passages(
                query=query,
                passages=results,
                top_k=self.top_k
            )

        return [
            HVHQDocument(
                page_content=r.get("text", ""),
                metadata={"source": r.get("source", ""), "score": r.get("score", 0)}
            )
            for r in results[:self.top_k]
        ]


def get_retriever(
    kb_name: str = "default",
    top_k: int = 5,
    use_rerank: bool = True,
    prefer_langchain: bool = True
):
    """
    Factory function to get appropriate retriever.

    Args:
        kb_name: Knowledge base name
        top_k: Number of results
        use_rerank: Use reranking
        prefer_langchain: Use LangChain retriever if available

    Returns:
        HVHQRetriever or HVHQRetrieverSimple
    """
    if prefer_langchain and LANGCHAIN_AVAILABLE:
        return HVHQRetriever(kb_name=kb_name, top_k=top_k, use_rerank=use_rerank)
    return HVHQRetrieverSimple(kb_name=kb_name, top_k=top_k, use_rerank=use_rerank)
```

### 4.4 Usage Examples

```python
# Example 1: Basic usage
from adapters.langchain_adapter import get_retriever

retriever = get_retriever(kb_name="legal_docs")
docs = retriever.retrieve("Điều 15 Luật Hải quân")
for doc in docs:
    print(doc.page_content[:200])

# Example 2: With LangChain chain
from langchain.chains import RetrievalQA
from langchain.llms import LlamaCpp  # or any LLM

retriever = HVHQRetriever(kb_name="legal_docs")
chain = RetrievalQA.from_chain_type(
    llm=LlamaCpp(model_path="models/qwen.gguf"),
    retriever=retriever,
    return_source_documents=True
)

result = chain.invoke({"query": "Điều 15 quy định gì?"})
print(result["result"])

# Example 3: Integration in external system
# file: external_system/legal_bot.py
from hvhq_rag.adapters import HVHQRetriever

class LegalBot:
    def __init__(self):
        self.retriever = HVHQRetriever(kb_name="legal_docs")

    def answer(self, question: str) -> str:
        docs = self.retriever.get_relevant_documents(question)
        # Process and return answer
```

---

## V. Feature 4: Semantic Router

### 5.1 Mục Tiêu

- Phân loại intent của câu hỏi
- Route đến pipeline phù hợp
- Optimize xử lý cho từng loại câu hỏi

### 5.2 Cấu Trúc File

```
rag_vi_cpu_full/
├── core/
│   ├── semantic_router.py       # Router logic
│   └── intent_classifier.py     # Intent classification
├── pipelines/
│   ├── __init__.py
│   ├── legal_pipeline.py
│   ├── technical_pipeline.py
│   └── general_pipeline.py
├── config/
│   └── intents.yaml             # Intent definitions
```

### 5.3 Intent Definitions

```yaml
# config/intents.yaml
version: "1.0"

intents:
  legal:
    name: "Câu hỏi pháp luật"
    description: "Hỏi về điều luật, quy định, nghị định"
    keywords:
      - "điều"
      - "khoản"
      - "luật"
      - "nghị định"
      - "thông tư"
      - "quy định"
      - "xử phạt"
      - "hình phạt"
      - "vi phạm"
    examples:
      - "Điều 15 quy định gì?"
      - "Luật Hải quân có bao nhiêu điều?"
      - "Hình phạt cho vi phạm này là gì?"
    pipeline: "legal"
    prompt_template: "qa_legal"

  technical:
    name: "Câu hỏi kỹ thuật"
    description: "Hỏi về thiết bị, quy trình kỹ thuật"
    keywords:
      - "thiết bị"
      - "máy móc"
      - "quy trình"
      - "kỹ thuật"
      - "vận hành"
      - "bảo trì"
      - "sửa chữa"
      - "lắp đặt"
      - "thông số"
    examples:
      - "Cách vận hành radar?"
      - "Quy trình bảo trì động cơ?"
      - "Thông số kỹ thuật của tàu X?"
    pipeline: "technical"
    prompt_template: "qa_technical"

  comparison:
    name: "Câu hỏi so sánh"
    description: "So sánh 2+ đối tượng"
    keywords:
      - "so sánh"
      - "khác nhau"
      - "giống nhau"
      - "hơn"
      - "kém"
      - "tốt hơn"
    examples:
      - "So sánh Điều 15 và Điều 16?"
      - "Khác nhau giữa tàu A và tàu B?"
    pipeline: "comparison"
    prompt_template: "qa_comparison"

  definition:
    name: "Câu hỏi định nghĩa"
    description: "Hỏi khái niệm, định nghĩa"
    keywords:
      - "là gì"
      - "nghĩa là"
      - "định nghĩa"
      - "khái niệm"
      - "giải thích"
    examples:
      - "Hải quân là gì?"
      - "Thế nào là tàu chiến?"
    pipeline: "definition"
    prompt_template: "qa_default"

  general:
    name: "Câu hỏi chung"
    description: "Các câu hỏi khác"
    keywords: []
    examples: []
    pipeline: "general"
    prompt_template: "qa_default"

# Routing configuration
routing:
  default_intent: "general"
  confidence_threshold: 0.6
  use_embedding_classification: true
```

### 5.4 Implementation Code

```python
# core/intent_classifier.py
"""
Intent Classification for Semantic Router.
Uses keyword matching + embedding similarity for intent detection.
"""

import yaml
import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class Intent:
    """Intent definition."""
    name: str
    display_name: str
    description: str
    keywords: List[str]
    examples: List[str]
    pipeline: str
    prompt_template: str


@dataclass
class ClassificationResult:
    """Result of intent classification."""
    intent: str
    confidence: float
    matched_keywords: List[str]
    pipeline: str
    prompt_template: str


class IntentClassifier:
    """
    Classifies user queries into predefined intents.
    Uses hybrid approach: keyword matching + embedding similarity.
    """

    def __init__(self, config_path: str = "config/intents.yaml"):
        self.config_path = Path(config_path)
        self.intents: Dict[str, Intent] = {}
        self.default_intent = "general"
        self.confidence_threshold = 0.6
        self._load_config()

    def _load_config(self) -> None:
        """Load intent definitions from YAML."""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            for name, config in data.get("intents", {}).items():
                self.intents[name] = Intent(
                    name=name,
                    display_name=config.get("name", name),
                    description=config.get("description", ""),
                    keywords=config.get("keywords", []),
                    examples=config.get("examples", []),
                    pipeline=config.get("pipeline", "general"),
                    prompt_template=config.get("prompt_template", "qa_default")
                )

            routing = data.get("routing", {})
            self.default_intent = routing.get("default_intent", "general")
            self.confidence_threshold = routing.get("confidence_threshold", 0.6)

            logger.info(f"Loaded {len(self.intents)} intents")

        except Exception as e:
            logger.error(f"Failed to load intents config: {e}")

    def classify(self, query: str) -> ClassificationResult:
        """
        Classify query into an intent.

        Args:
            query: User query

        Returns:
            ClassificationResult with intent and confidence
        """
        query_lower = query.lower()
        scores: Dict[str, Tuple[float, List[str]]] = {}

        for name, intent in self.intents.items():
            score, matched = self._calculate_keyword_score(query_lower, intent.keywords)
            scores[name] = (score, matched)

        # Find best match
        best_intent = max(scores.keys(), key=lambda k: scores[k][0])
        best_score, matched_keywords = scores[best_intent]

        # Check threshold
        if best_score < self.confidence_threshold:
            best_intent = self.default_intent
            matched_keywords = []

        intent = self.intents.get(best_intent, self.intents[self.default_intent])

        return ClassificationResult(
            intent=best_intent,
            confidence=best_score,
            matched_keywords=matched_keywords,
            pipeline=intent.pipeline,
            prompt_template=intent.prompt_template
        )

    def _calculate_keyword_score(
        self,
        query: str,
        keywords: List[str]
    ) -> Tuple[float, List[str]]:
        """Calculate keyword match score."""
        if not keywords:
            return 0.0, []

        matched = []
        for kw in keywords:
            if kw.lower() in query:
                matched.append(kw)

        score = len(matched) / len(keywords) if keywords else 0.0
        return score, matched


# Singleton
_classifier: Optional[IntentClassifier] = None


def get_intent_classifier() -> IntentClassifier:
    """Get or create singleton IntentClassifier."""
    global _classifier
    if _classifier is None:
        _classifier = IntentClassifier()
    return _classifier
```

```python
# core/semantic_router.py
"""
Semantic Router for directing queries to appropriate pipelines.
"""

from typing import Callable, Dict, Optional, Any
from dataclasses import dataclass
import logging

from core.intent_classifier import get_intent_classifier, ClassificationResult
from core.prompt_manager import get_prompt_manager
from core.conversation_memory import get_conversation_memory

logger = logging.getLogger(__name__)


@dataclass
class RouteResult:
    """Result from semantic routing."""
    intent: str
    confidence: float
    pipeline_name: str
    response: str
    sources: list
    metadata: Dict[str, Any]


class SemanticRouter:
    """
    Routes queries to specialized pipelines based on intent.

    Usage:
        router = SemanticRouter()
        result = router.route(query="Điều 15 là gì?", session_id="abc")
    """

    def __init__(self):
        self.classifier = get_intent_classifier()
        self.prompt_manager = get_prompt_manager()
        self.conversation_memory = get_conversation_memory()
        self.pipelines: Dict[str, Callable] = {}
        self._register_default_pipelines()

    def _register_default_pipelines(self) -> None:
        """Register default pipeline handlers."""
        from pipelines.legal_pipeline import legal_pipeline
        from pipelines.technical_pipeline import technical_pipeline
        from pipelines.general_pipeline import general_pipeline
        from pipelines.comparison_pipeline import comparison_pipeline
        from pipelines.definition_pipeline import definition_pipeline

        self.pipelines = {
            "legal": legal_pipeline,
            "technical": technical_pipeline,
            "comparison": comparison_pipeline,
            "definition": definition_pipeline,
            "general": general_pipeline,
        }

    def register_pipeline(self, name: str, handler: Callable) -> None:
        """Register a custom pipeline handler."""
        self.pipelines[name] = handler
        logger.info(f"Registered pipeline: {name}")

    def route(
        self,
        query: str,
        session_id: Optional[str] = None,
        kb_name: str = "default",
        **kwargs
    ) -> RouteResult:
        """
        Route query to appropriate pipeline.

        Args:
            query: User query
            session_id: Session ID for conversation memory
            kb_name: Knowledge base to search
            **kwargs: Additional arguments for pipeline

        Returns:
            RouteResult with response and metadata
        """
        # Classify intent
        classification = self.classifier.classify(query)
        logger.info(
            f"Classified '{query[:50]}...' as {classification.intent} "
            f"(confidence: {classification.confidence:.2f})"
        )

        # Get conversation history if session provided
        history = ""
        if session_id:
            session = self.conversation_memory.get_or_create_session(session_id)
            history = session.get_history_text(max_turns=5)

        # Get appropriate template
        template_name = classification.prompt_template
        if history:
            template_name = "qa_with_history"  # Override if has history

        # Get pipeline handler
        pipeline_name = classification.pipeline
        pipeline = self.pipelines.get(pipeline_name, self.pipelines["general"])

        # Execute pipeline
        try:
            result = pipeline(
                query=query,
                kb_name=kb_name,
                template_name=template_name,
                history=history,
                **kwargs
            )

            # Save to conversation memory
            if session_id:
                session.add_turn("user", query)
                session.add_turn("assistant", result.get("response", ""))

            return RouteResult(
                intent=classification.intent,
                confidence=classification.confidence,
                pipeline_name=pipeline_name,
                response=result.get("response", ""),
                sources=result.get("sources", []),
                metadata={
                    "matched_keywords": classification.matched_keywords,
                    "template_used": template_name,
                    "session_id": session_id
                }
            )

        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            return RouteResult(
                intent=classification.intent,
                confidence=classification.confidence,
                pipeline_name=pipeline_name,
                response=f"Lỗi xử lý: {str(e)}",
                sources=[],
                metadata={"error": str(e)}
            )


# Singleton
_router: Optional[SemanticRouter] = None


def get_semantic_router() -> SemanticRouter:
    """Get or create singleton SemanticRouter."""
    global _router
    if _router is None:
        _router = SemanticRouter()
    return _router
```

### 5.5 Pipeline Implementations

```python
# pipelines/legal_pipeline.py
"""Legal document pipeline with citation focus."""

from typing import Dict, Any
from routes.state import get_app_state
from core.prompt_manager import get_prompt_manager


def legal_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_legal",
    history: str = "",
    **kwargs
) -> Dict[str, Any]:
    """
    Pipeline optimized for legal document queries.
    Focuses on exact citations and article references.
    """
    state = get_app_state()
    prompt_manager = get_prompt_manager()

    # Search with legal-specific boosting
    results = state.hybrid_search(
        query=query,
        kb_name=kb_name,
        top_k=10,
        alpha=0.7  # More keyword-focused for exact matches
    )

    # Rerank with legal focus
    if results:
        results = state.rerank_passages(
            query=query,
            passages=results,
            top_k=5
        )

    # Format context
    context = state.format_context(results)

    # Get template and render
    template = prompt_manager.get_template(template_name)
    rendered = template.render(
        context=context,
        question=query,
        history=history
    )

    # Generate response
    llm = state.llm_loader()
    response = llm.generate(
        system_prompt=rendered["system"],
        user_prompt=rendered["user"]
    )

    return {
        "response": response,
        "sources": [{"source": r.get("source"), "score": r.get("score")} for r in results]
    }
```

```python
# pipelines/technical_pipeline.py
"""Technical documentation pipeline."""

def technical_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_technical",
    history: str = "",
    **kwargs
) -> Dict[str, Any]:
    """Pipeline for technical questions with step-by-step focus."""
    state = get_app_state()
    prompt_manager = get_prompt_manager()

    # Search with semantic focus for technical concepts
    results = state.hybrid_search(
        query=query,
        kb_name=kb_name,
        top_k=8,
        alpha=0.8  # More semantic for concept understanding
    )

    if results:
        results = state.rerank_passages(query=query, passages=results, top_k=4)

    context = state.format_context(results)
    template = prompt_manager.get_template(template_name)
    rendered = template.render(context=context, question=query, history=history)

    llm = state.llm_loader()
    response = llm.generate(rendered["system"], rendered["user"])

    return {"response": response, "sources": results}
```

```python
# pipelines/general_pipeline.py
"""General purpose pipeline."""

def general_pipeline(
    query: str,
    kb_name: str = "default",
    template_name: str = "qa_default",
    history: str = "",
    **kwargs
) -> Dict[str, Any]:
    """Default pipeline for general queries."""
    state = get_app_state()
    prompt_manager = get_prompt_manager()

    results = state.hybrid_search(query=query, kb_name=kb_name, top_k=6)
    if results:
        results = state.rerank_passages(query=query, passages=results, top_k=4)

    context = state.format_context(results)
    template = prompt_manager.get_template(template_name)
    rendered = template.render(context=context, question=query, history=history)

    llm = state.llm_loader()
    response = llm.generate(rendered["system"], rendered["user"])

    return {"response": response, "sources": results}
```

---

## VI. Roadmap Triển Khai

### Timeline

```
Week 1 (Days 1-2): Prompt Templates
├── Day 1: Create prompts/ directory structure
├── Day 1: Implement PromptManager class
├── Day 2: Create templates.yaml với các templates
├── Day 2: Integrate với existing code
└── Day 2: Test và document

Week 1 (Days 3-4): Conversation Memory
├── Day 3: Implement ConversationMemory class
├── Day 3: Add session_id to API
├── Day 4: Update frontend với session management
├── Day 4: Add clear history endpoint
└── Day 4: Test multi-turn conversations

Week 2 (Days 5-6): LangChain Adapter
├── Day 5: Create adapters/ directory
├── Day 5: Implement HVHQRetriever class
├── Day 6: Test with LangChain chains
├── Day 6: Document usage examples
└── Day 6: Optional: publish as separate package

Week 2-3 (Days 7-10): Semantic Router
├── Day 7: Create intents.yaml config
├── Day 7: Implement IntentClassifier
├── Day 8: Implement SemanticRouter
├── Day 9: Create pipeline handlers
├── Day 9: Integrate with /ask endpoint
├── Day 10: Test all intents
└── Day 10: Fine-tune classification
```

### Dependencies

```
Prompt Templates ──┐
                   ├──▶ Conversation Memory ──┐
                   │                          │
                   └──────────────────────────┼──▶ Semantic Router
                                              │
LangChain Adapter ────────────────────────────┘ (independent)
```

### Testing Checklist

- [ ] Prompt Templates
  - [ ] Load templates from YAML
  - [ ] Render with variables
  - [ ] Hot-reload without restart
  - [ ] Fallback to default

- [ ] Conversation Memory
  - [ ] Create session
  - [ ] Add turns
  - [ ] Get history text
  - [ ] Session expiration
  - [ ] Clear history

- [ ] LangChain Adapter
  - [ ] Get relevant documents
  - [ ] Work with RetrievalQA chain
  - [ ] Handle errors gracefully

- [ ] Semantic Router
  - [ ] Classify legal questions
  - [ ] Classify technical questions
  - [ ] Route to correct pipeline
  - [ ] Handle unknown intents

---

## VII. File Structure Summary

```
rag_vi_cpu_full/
├── prompts/
│   ├── __init__.py
│   ├── templates.yaml
│   ├── templates_legal.yaml
│   └── loader.py
│
├── adapters/
│   ├── __init__.py
│   └── langchain_adapter.py
│
├── pipelines/
│   ├── __init__.py
│   ├── legal_pipeline.py
│   ├── technical_pipeline.py
│   ├── comparison_pipeline.py
│   ├── definition_pipeline.py
│   └── general_pipeline.py
│
├── config/
│   └── intents.yaml
│
├── core/
│   ├── prompt_manager.py        # NEW
│   ├── conversation_memory.py   # NEW
│   ├── intent_classifier.py     # NEW
│   ├── semantic_router.py       # NEW
│   └── ... (existing files)
│
├── routes/
│   ├── ask.py                   # UPDATED
│   ├── prompts.py               # NEW (optional)
│   └── ... (existing files)
│
└── static/
    └── index.html               # UPDATED (session support)
```

---

## VIII. Summary

### Quyết Định Cuối Cùng

| Feature | Status | Effort | Priority |
|---------|--------|--------|----------|
| Prompt Templates | ✅ Làm | 1 ngày | P0 |
| Conversation Memory | ✅ Làm | 2 ngày | P1 |
| LangChain Adapter | ✅ Làm | 2 ngày | P2 |
| Semantic Router | ✅ Làm | 4 ngày | P3 |
| Multi-model Gateway | ❌ Bỏ | - | - |

### Next Steps

1. **Approve plan** - Xác nhận kế hoạch này
2. **Create branch** - `git checkout -b feature/rag-v25-upgrade`
3. **Implement P0** - Prompt Templates first
4. **Iterate** - Test each feature before moving to next

---

## Unresolved Questions

1. **Prompt versioning:** Cần track version của prompts không?
2. **Session storage:** Có cần persist sessions vào disk/DB không?
3. **LangChain version:** Target LangChain version nào (0.1.x hay 0.2.x)?
4. **Intent training:** Có cần fine-tune classifier với real data không?
