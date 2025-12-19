# -*- coding: utf-8 -*-
"""
=============================================================================
                    CONVERSATION MEMORY - HỆ THỐNG NHỚ HỘI THOẠI
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module quản lý conversation memory cho RAG system.
Cho phép hệ thống nhớ context của cuộc hội thoại trước.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import json
import threading
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import deque

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Một message trong cuộc hội thoại."""
    role: str  # "user" hoặc "assistant"
    content: str
    timestamp: str
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """Create from dictionary."""
        return cls(
            role=data['role'],
            content=data['content'],
            timestamp=data.get('timestamp', datetime.now().isoformat()),
            metadata=data.get('metadata')
        )


@dataclass
class ConversationSession:
    """Một session hội thoại."""
    session_id: str
    created_at: str
    updated_at: str
    messages: List[Message]
    kb: str = "default"
    title: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'session_id': self.session_id,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'messages': [m.to_dict() for m in self.messages],
            'kb': self.kb,
            'title': self.title
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationSession':
        """Create from dictionary."""
        return cls(
            session_id=data['session_id'],
            created_at=data['created_at'],
            updated_at=data['updated_at'],
            messages=[Message.from_dict(m) for m in data.get('messages', [])],
            kb=data.get('kb', 'default'),
            title=data.get('title')
        )


class ConversationMemory:
    """
    Quản lý memory cho một cuộc hội thoại.
    Sử dụng sliding window để giới hạn số lượng messages.
    """
    
    def __init__(self, max_turns: int = 10, max_tokens: int = 4000):
        """
        Khởi tạo memory.
        
        Args:
            max_turns: Số lượt hội thoại tối đa (mỗi lượt = 1 user + 1 assistant)
            max_tokens: Số tokens tối đa ước tính (mỗi char ~0.25 token)
        """
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.messages: deque[Message] = deque(maxlen=max_turns * 2)
    
    def add_user_message(self, content: str, metadata: Optional[Dict] = None):
        """Thêm message từ user."""
        self.messages.append(Message(
            role="user",
            content=content,
            timestamp=datetime.now().isoformat(),
            metadata=metadata
        ))
    
    def add_assistant_message(self, content: str, metadata: Optional[Dict] = None):
        """Thêm message từ assistant."""
        self.messages.append(Message(
            role="assistant",
            content=content,
            timestamp=datetime.now().isoformat(),
            metadata=metadata
        ))
    
    def add_exchange(self, question: str, answer: str, 
                    question_metadata: Optional[Dict] = None,
                    answer_metadata: Optional[Dict] = None):
        """Thêm một cặp Q&A."""
        self.add_user_message(question, question_metadata)
        self.add_assistant_message(answer, answer_metadata)
    
    def get_context_string(self, include_system: bool = False) -> str:
        """
        Lấy context dưới dạng string để đưa vào prompt.
        
        Args:
            include_system: Có bao gồm hướng dẫn hệ thống không
            
        Returns:
            String context đã format
        """
        if not self.messages:
            return ""
        
        context_parts = []
        
        if include_system:
            context_parts.append("=== LỊCH SỬ HỘI THOẠI ===")
        
        for msg in self.messages:
            if msg.role == "user":
                context_parts.append(f"Người dùng: {msg.content}")
            else:
                context_parts.append(f"Trợ lý: {msg.content}")
        
        if include_system:
            context_parts.append("=== HẾT LỊCH SỬ ===\n")
        
        context = "\n".join(context_parts)
        
        # Truncate nếu quá dài (ước tính ~4 chars = 1 token)
        max_chars = self.max_tokens * 4
        if len(context) > max_chars:
            context = context[-max_chars:]
            # Cắt từ đầu dòng message đầu tiên
            first_newline = context.find('\n')
            if first_newline > 0:
                context = context[first_newline + 1:]
        
        return context
    
    def get_messages(self) -> List[Dict[str, Any]]:
        """Lấy tất cả messages dưới dạng list of dicts."""
        return [m.to_dict() for m in self.messages]
    
    def get_last_n_exchanges(self, n: int = 3) -> List[Dict[str, Any]]:
        """Lấy n exchanges gần nhất."""
        messages = list(self.messages)
        # Mỗi exchange = 2 messages
        return [m.to_dict() for m in messages[-(n * 2):]]
    
    def clear(self):
        """Xóa tất cả messages."""
        self.messages.clear()
    
    def get_summary(self) -> Dict[str, Any]:
        """Lấy summary của conversation."""
        return {
            'total_messages': len(self.messages),
            'total_exchanges': len(self.messages) // 2,
            'first_message': self.messages[0].timestamp if self.messages else None,
            'last_message': self.messages[-1].timestamp if self.messages else None
        }


class ConversationManager:
    """
    Quản lý nhiều sessions hội thoại.
    Hỗ trợ persistence và multi-user.
    """
    
    def __init__(self, 
                 storage_dir: Optional[Path] = None,
                 max_turns: int = 10,
                 max_sessions: int = 100,
                 auto_save: bool = True):
        """
        Khởi tạo manager.
        
        Args:
            storage_dir: Thư mục lưu sessions (None = không lưu)
            max_turns: Số lượt hội thoại tối đa mỗi session
            max_sessions: Số sessions tối đa
            auto_save: Tự động lưu sau mỗi thay đổi
        """
        self.storage_dir = Path(storage_dir) if storage_dir else None
        self.max_turns = max_turns
        self.max_sessions = max_sessions
        self.auto_save = auto_save
        
        self.sessions: Dict[str, ConversationSession] = {}
        self.memories: Dict[str, ConversationMemory] = {}
        self._lock = threading.Lock()
        
        if self.storage_dir:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self._load_sessions()
    
    def _get_session_file(self, session_id: str) -> Path:
        """Lấy đường dẫn file cho session."""
        return self.storage_dir / f"session_{session_id}.json"
    
    def _load_sessions(self):
        """Load tất cả sessions từ storage."""
        if not self.storage_dir:
            return
            
        try:
            for file in self.storage_dir.glob("session_*.json"):
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        session = ConversationSession.from_dict(data)
                        self.sessions[session.session_id] = session
                        
                        # Recreate memory
                        memory = ConversationMemory(max_turns=self.max_turns)
                        for msg in session.messages:
                            memory.messages.append(msg)
                        self.memories[session.session_id] = memory
                        
                except Exception as e:
                    rag_logger.warning("CONVERSATION", 
                                      f"Failed to load session from {file}: {e}")
                    
            rag_logger.info("CONVERSATION", 
                          f"Loaded {len(self.sessions)} conversation sessions")
                          
        except Exception as e:
            rag_logger.error("CONVERSATION", f"Failed to load sessions: {e}")
    
    def _save_session(self, session_id: str):
        """Lưu một session."""
        if not self.storage_dir or session_id not in self.sessions:
            return
            
        try:
            session = self.sessions[session_id]
            # Update messages từ memory
            if session_id in self.memories:
                session.messages = list(self.memories[session_id].messages)
            
            file_path = self._get_session_file(session_id)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(session.to_dict(), f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            rag_logger.error("CONVERSATION", f"Failed to save session {session_id}: {e}")
    
    def get_or_create_session(self, session_id: str, kb: str = "default") -> ConversationMemory:
        """
        Lấy hoặc tạo session mới.
        
        Args:
            session_id: ID của session
            kb: Knowledge base đang sử dụng
            
        Returns:
            ConversationMemory object
        """
        with self._lock:
            if session_id not in self.memories:
                # Tạo session mới
                now = datetime.now().isoformat()
                self.sessions[session_id] = ConversationSession(
                    session_id=session_id,
                    created_at=now,
                    updated_at=now,
                    messages=[],
                    kb=kb
                )
                self.memories[session_id] = ConversationMemory(max_turns=self.max_turns)
                
                # Cleanup nếu quá nhiều sessions
                if len(self.sessions) > self.max_sessions:
                    self._cleanup_old_sessions()
                
                rag_logger.info("CONVERSATION", f"Created new session: {session_id}")
            
            return self.memories[session_id]
    
    def add_exchange(self, session_id: str, question: str, answer: str,
                    kb: str = "default",
                    question_metadata: Optional[Dict] = None,
                    answer_metadata: Optional[Dict] = None):
        """
        Thêm một exchange vào session.
        
        Args:
            session_id: ID của session
            question: Câu hỏi của user
            answer: Câu trả lời của assistant
            kb: Knowledge base
            question_metadata: Metadata cho câu hỏi
            answer_metadata: Metadata cho câu trả lời
        """
        memory = self.get_or_create_session(session_id, kb)
        memory.add_exchange(question, answer, question_metadata, answer_metadata)
        
        # Update session
        with self._lock:
            if session_id in self.sessions:
                self.sessions[session_id].updated_at = datetime.now().isoformat()
                self.sessions[session_id].messages = list(memory.messages)
                
                # Auto-generate title từ câu hỏi đầu tiên
                if not self.sessions[session_id].title and question:
                    self.sessions[session_id].title = question[:50] + ("..." if len(question) > 50 else "")
        
        if self.auto_save:
            self._save_session(session_id)
    
    def get_context(self, session_id: str, include_system: bool = False) -> str:
        """
        Lấy context string cho session.
        
        Args:
            session_id: ID của session
            include_system: Có bao gồm hướng dẫn hệ thống không
            
        Returns:
            Context string hoặc empty string nếu không có session
        """
        if session_id not in self.memories:
            return ""
        return self.memories[session_id].get_context_string(include_system)
    
    def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Lấy thông tin session."""
        if session_id not in self.sessions:
            return None
            
        session = self.sessions[session_id]
        memory = self.memories.get(session_id)
        
        return {
            'session_id': session.session_id,
            'title': session.title,
            'kb': session.kb,
            'created_at': session.created_at,
            'updated_at': session.updated_at,
            'message_count': len(session.messages),
            'summary': memory.get_summary() if memory else None
        }
    
    def list_sessions(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Liệt kê các sessions gần đây.
        
        Args:
            limit: Số sessions tối đa
            
        Returns:
            List thông tin sessions
        """
        sessions = sorted(
            self.sessions.values(),
            key=lambda s: s.updated_at,
            reverse=True
        )[:limit]
        
        return [self.get_session_info(s.session_id) for s in sessions]
    
    def clear_session(self, session_id: str):
        """Xóa một session."""
        with self._lock:
            if session_id in self.memories:
                self.memories[session_id].clear()
            if session_id in self.sessions:
                del self.sessions[session_id]
            if session_id in self.memories:
                del self.memories[session_id]
                
            # Xóa file
            if self.storage_dir:
                file_path = self._get_session_file(session_id)
                if file_path.exists():
                    file_path.unlink()
                    
        rag_logger.info("CONVERSATION", f"Cleared session: {session_id}")
    
    def _cleanup_old_sessions(self):
        """Xóa các sessions cũ nhất."""
        if len(self.sessions) <= self.max_sessions:
            return
            
        # Sort by updated_at (oldest first)
        sorted_sessions = sorted(
            self.sessions.items(),
            key=lambda x: x[1].updated_at
        )
        
        # Remove oldest
        to_remove = len(self.sessions) - self.max_sessions
        for session_id, _ in sorted_sessions[:to_remove]:
            self.clear_session(session_id)
        
        rag_logger.info("CONVERSATION", f"Cleaned up {to_remove} old sessions")
    
    def export_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Export session dưới dạng dict."""
        if session_id not in self.sessions:
            return None
        return self.sessions[session_id].to_dict()
    
    def import_session(self, data: Dict[str, Any]) -> str:
        """
        Import session từ dict.
        
        Returns:
            session_id của session đã import
        """
        session = ConversationSession.from_dict(data)
        
        with self._lock:
            self.sessions[session.session_id] = session
            
            # Recreate memory
            memory = ConversationMemory(max_turns=self.max_turns)
            for msg in session.messages:
                memory.messages.append(msg)
            self.memories[session.session_id] = memory
        
        if self.auto_save:
            self._save_session(session.session_id)
            
        return session.session_id


# Global conversation manager instance
_conversation_manager: Optional[ConversationManager] = None


def get_conversation_manager(storage_dir: Optional[Path] = None) -> ConversationManager:
    """
    Lấy global conversation manager instance.
    
    Args:
        storage_dir: Thư mục lưu sessions (chỉ dùng lần đầu)
        
    Returns:
        ConversationManager instance
    """
    global _conversation_manager
    
    if _conversation_manager is None:
        if storage_dir is None:
            # Default storage in project directory
            storage_dir = Path(__file__).parent / "conversation_history"
        
        _conversation_manager = ConversationManager(
            storage_dir=storage_dir,
            max_turns=10,
            max_sessions=100,
            auto_save=True
        )
        rag_logger.info("CONVERSATION", "Initialized conversation manager")
    
    return _conversation_manager
