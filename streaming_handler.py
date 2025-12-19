# -*- coding: utf-8 -*-
"""
=============================================================================
                    STREAMING HANDLER - HỆ THỐNG STREAMING RESPONSE
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module xử lý streaming response cho LLM generation.
Cho phép hiển thị câu trả lời từng token thay vì chờ toàn bộ.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import asyncio
import threading
from queue import Queue
from typing import Generator, Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class StreamingSession:
    """Thông tin một session streaming."""
    session_id: str
    started_at: datetime
    question: str
    kb: str
    is_complete: bool = False
    total_tokens: int = 0
    error: Optional[str] = None


class StreamingCallbackHandler:
    """
    Callback handler để stream tokens từ LLM.
    Sử dụng queue để truyền tokens từ LLM thread sang main thread.
    """
    
    def __init__(self, queue: Queue):
        """
        Khởi tạo handler.
        
        Args:
            queue: Queue để đẩy tokens
        """
        self.queue = queue
        self.streaming_active = False
        self.token_count = 0
        self.start_time = None
        self.end_time = None
    
    def on_llm_start(self, *args, **kwargs):
        """Được gọi khi LLM bắt đầu generate."""
        self.streaming_active = True
        self.token_count = 0
        self.start_time = datetime.now()
        rag_logger.info("STREAMING", "LLM streaming started")
    
    def on_llm_new_token(self, token: str, **kwargs):
        """
        Được gọi khi có token mới.
        
        Args:
            token: Token mới được generate
        """
        if self.streaming_active:
            self.queue.put({"type": "token", "content": token})
            self.token_count += 1
    
    def on_llm_end(self, *args, **kwargs):
        """Được gọi khi LLM kết thúc generate."""
        self.streaming_active = False
        self.end_time = datetime.now()
        
        duration = (self.end_time - self.start_time).total_seconds() if self.start_time else 0
        tokens_per_second = self.token_count / duration if duration > 0 else 0
        
        self.queue.put({
            "type": "done", 
            "content": None,
            "stats": {
                "total_tokens": self.token_count,
                "duration": duration,
                "tokens_per_second": tokens_per_second
            }
        })
        
        rag_logger.info("STREAMING", 
                       f"LLM streaming ended: {self.token_count} tokens in {duration:.2f}s "
                       f"({tokens_per_second:.1f} tok/s)")
    
    def on_llm_error(self, error: Exception, **kwargs):
        """Được gọi khi có lỗi."""
        self.streaming_active = False
        self.queue.put({"type": "error", "content": str(error)})
        rag_logger.error("STREAMING", f"LLM streaming error: {error}")


class StreamingManager:
    """
    Quản lý các streaming sessions.
    Hỗ trợ nhiều clients streaming đồng thời.
    """
    
    def __init__(self):
        """Khởi tạo manager."""
        self.sessions: dict[str, StreamingSession] = {}
        self._lock = threading.Lock()
    
    def create_session(self, session_id: str, question: str, kb: str) -> StreamingSession:
        """
        Tạo session mới.
        
        Args:
            session_id: ID của session
            question: Câu hỏi
            kb: Knowledge base
            
        Returns:
            StreamingSession object
        """
        with self._lock:
            session = StreamingSession(
                session_id=session_id,
                started_at=datetime.now(),
                question=question,
                kb=kb
            )
            self.sessions[session_id] = session
            return session
    
    def get_session(self, session_id: str) -> Optional[StreamingSession]:
        """Lấy session theo ID."""
        return self.sessions.get(session_id)
    
    def complete_session(self, session_id: str, total_tokens: int = 0):
        """Đánh dấu session hoàn thành."""
        with self._lock:
            if session_id in self.sessions:
                self.sessions[session_id].is_complete = True
                self.sessions[session_id].total_tokens = total_tokens
    
    def error_session(self, session_id: str, error: str):
        """Đánh dấu session lỗi."""
        with self._lock:
            if session_id in self.sessions:
                self.sessions[session_id].is_complete = True
                self.sessions[session_id].error = error
    
    def cleanup_old_sessions(self, max_age_seconds: int = 3600):
        """Dọn dẹp các sessions cũ (mặc định 1 giờ)."""
        with self._lock:
            now = datetime.now()
            to_remove = []
            
            for session_id, session in self.sessions.items():
                age = (now - session.started_at).total_seconds()
                if age > max_age_seconds and session.is_complete:
                    to_remove.append(session_id)
            
            for session_id in to_remove:
                del self.sessions[session_id]
            
            if to_remove:
                rag_logger.info("STREAMING", f"Cleaned up {len(to_remove)} old sessions")


def create_streaming_generator(
    queue: Queue,
    timeout: float = 60.0
) -> Generator[str, None, None]:
    """
    Tạo generator để stream tokens.
    
    Args:
        queue: Queue chứa tokens
        timeout: Thời gian timeout (giây)
        
    Yields:
        SSE formatted strings
    """
    import json
    
    while True:
        try:
            message = queue.get(timeout=timeout)
            
            if message["type"] == "token":
                # Stream token as SSE data
                yield f"data: {json.dumps({'token': message['content']})}\n\n"
                
            elif message["type"] == "done":
                # Send completion message
                stats = message.get("stats", {})
                yield f"data: {json.dumps({'done': True, 'stats': stats})}\n\n"
                break
                
            elif message["type"] == "error":
                # Send error message
                yield f"data: {json.dumps({'error': message['content']})}\n\n"
                break
                
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Timeout or error: {str(e)}'})}\n\n"
            break


async def async_streaming_generator(
    queue: Queue,
    timeout: float = 60.0
) -> Generator[str, None, None]:
    """
    Async version của streaming generator.
    
    Args:
        queue: Queue chứa tokens
        timeout: Thời gian timeout (giây)
        
    Yields:
        SSE formatted strings
    """
    import json
    
    while True:
        try:
            # Non-blocking check với asyncio
            message = await asyncio.get_event_loop().run_in_executor(
                None, lambda: queue.get(timeout=timeout)
            )
            
            if message["type"] == "token":
                yield f"data: {json.dumps({'token': message['content']})}\n\n"
                
            elif message["type"] == "done":
                stats = message.get("stats", {})
                yield f"data: {json.dumps({'done': True, 'stats': stats})}\n\n"
                break
                
            elif message["type"] == "error":
                yield f"data: {json.dumps({'error': message['content']})}\n\n"
                break
                
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Timeout or error: {str(e)}'})}\n\n"
            break


# Global streaming manager instance
streaming_manager = StreamingManager()


def get_streaming_manager() -> StreamingManager:
    """Lấy global streaming manager instance."""
    return streaming_manager
