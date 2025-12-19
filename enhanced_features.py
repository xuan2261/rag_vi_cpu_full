# -*- coding: utf-8 -*-
"""
=============================================================================
                    ENHANCED FEATURES INTEGRATION - TÍCH HỢP TÍNH NĂNG MỚI
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module tích hợp các tính năng nâng cao vào hệ thống RAG.
Import và đăng ký các endpoints API mới.

Phiên bản: 1.0
Ngày tạo: 19/12/2025

HƯỚNG DẪN SỬ DỤNG:
------------------
Để kích hoạt các tính năng nâng cao, thêm dòng sau vào index_and_run.py:

    from enhanced_features import register_enhanced_endpoints
    register_enhanced_endpoints(app)

Các endpoints mới sẽ tự động được đăng ký vào FastAPI app.
"""

import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# Import các modules mới
try:
    from streaming_handler import (
        StreamingCallbackHandler,
        StreamingManager,
        get_streaming_manager,
        create_streaming_generator
    )
    STREAMING_AVAILABLE = True
except ImportError:
    STREAMING_AVAILABLE = False

try:
    from conversation_memory import (
        ConversationManager,
        ConversationMemory,
        get_conversation_manager
    )
    CONVERSATION_MEMORY_AVAILABLE = True
except ImportError:
    CONVERSATION_MEMORY_AVAILABLE = False

try:
    from analytics import QueryAnalytics, get_analytics, track_query
    ANALYTICS_AVAILABLE = True
except ImportError:
    ANALYTICS_AVAILABLE = False

try:
    from deduplication import (
        DocumentDeduplicator,
        deduplicate_chunks,
        get_deduplication_stats
    )
    DEDUPLICATION_AVAILABLE = True
except ImportError:
    DEDUPLICATION_AVAILABLE = False

try:
    from batch_processor import BatchProcessor, batch_process_documents
    BATCH_PROCESSOR_AVAILABLE = True
except ImportError:
    BATCH_PROCESSOR_AVAILABLE = False

try:
    from metadata_enhancer import (
        MetadataEnhancer,
        enhance_document_metadata,
        get_document_summary
    )
    METADATA_ENHANCER_AVAILABLE = True
except ImportError:
    METADATA_ENHANCER_AVAILABLE = False

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


# =============================================================================
#                           REQUEST/RESPONSE MODELS
# =============================================================================

class ConversationRequest(BaseModel):
    """Request model cho conversation endpoints."""
    session_id: str
    question: str
    kb: str = "default"
    use_memory: bool = True


class ConversationResponse(BaseModel):
    """Response model cho conversation endpoints."""
    ok: bool
    answer: Optional[str] = None
    sources: Optional[List[Dict]] = None
    session_id: Optional[str] = None
    context_used: Optional[str] = None
    error: Optional[str] = None


class AnalyticsResponse(BaseModel):
    """Response model cho analytics endpoints."""
    ok: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# =============================================================================
#                           ENHANCED ENDPOINTS
# =============================================================================

def register_enhanced_endpoints(app: FastAPI):
    """
    Đăng ký các endpoints nâng cao vào FastAPI app.
    
    Args:
        app: FastAPI application instance
    """
    rag_logger.info("ENHANCED", "Registering enhanced feature endpoints...")
    
    # =========================================================================
    # CONVERSATION MEMORY ENDPOINTS
    # =========================================================================
    
    if CONVERSATION_MEMORY_AVAILABLE:
        conversation_manager = get_conversation_manager()
        
        @app.get("/api/conversations")
        def api_list_conversations(limit: int = Query(20)):
            """Liệt kê các sessions hội thoại."""
            try:
                sessions = conversation_manager.list_sessions(limit)
                return {"ok": True, "sessions": sessions}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}")
        def api_get_conversation(session_id: str):
            """Lấy thông tin một session."""
            try:
                info = conversation_manager.get_session_info(session_id)
                if info is None:
                    return {"ok": False, "error": "Session not found"}
                return {"ok": True, "session": info}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}/context")
        def api_get_conversation_context(session_id: str):
            """Lấy context của session để dùng trong prompt."""
            try:
                context = conversation_manager.get_context(session_id, include_system=True)
                return {"ok": True, "context": context}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.delete("/api/conversations/{session_id}")
        def api_delete_conversation(session_id: str):
            """Xóa một session."""
            try:
                conversation_manager.clear_session(session_id)
                return {"ok": True, "message": f"Session {session_id} deleted"}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}/export")
        def api_export_conversation(session_id: str):
            """Export session dưới dạng JSON."""
            try:
                data = conversation_manager.export_session(session_id)
                if data is None:
                    return {"ok": False, "error": "Session not found"}
                return {"ok": True, "data": data}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        rag_logger.info("ENHANCED", "Conversation memory endpoints registered")
    
    # =========================================================================
    # ANALYTICS ENDPOINTS
    # =========================================================================
    
    if ANALYTICS_AVAILABLE:
        analytics = get_analytics()
        
        @app.get("/api/analytics/overview")
        def api_analytics_overview():
            """Lấy thống kê tổng quan."""
            try:
                stats = analytics.get_overview_stats()
                return {"ok": True, "stats": stats}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/timeseries")
        def api_analytics_timeseries(
            period: str = Query("day", regex="^(hour|day|week)$"),
            limit: int = Query(30)
        ):
            """Lấy time series data."""
            try:
                data = analytics.get_time_series(period, limit)
                return {"ok": True, "data": data}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/kb-stats")
        def api_analytics_kb_stats():
            """Lấy thống kê theo knowledge base."""
            try:
                stats = analytics.get_kb_stats()
                return {"ok": True, "stats": stats}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/popular-words")
        def api_analytics_popular_words(limit: int = Query(20)):
            """Lấy từ khóa phổ biến."""
            try:
                words = analytics.get_popular_words(limit)
                return {"ok": True, "words": words}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/response-time")
        def api_analytics_response_time():
            """Lấy phân bổ response time."""
            try:
                distribution = analytics.get_response_time_distribution()
                return {"ok": True, "distribution": distribution}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/recent")
        def api_analytics_recent(limit: int = Query(20)):
            """Lấy queries gần đây."""
            try:
                queries = analytics.get_recent_queries(limit)
                return {"ok": True, "queries": queries}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/analytics/search")
        def api_analytics_search(
            keyword: str = Query(...),
            limit: int = Query(50)
        ):
            """Tìm kiếm trong queries."""
            try:
                results = analytics.search_queries(keyword, limit)
                return {"ok": True, "results": results}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.delete("/api/analytics/clear")
        def api_analytics_clear():
            """Xóa tất cả analytics data."""
            try:
                analytics.clear_records()
                return {"ok": True, "message": "Analytics data cleared"}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        rag_logger.info("ENHANCED", "Analytics endpoints registered")
    
    # =========================================================================
    # DEDUPLICATION ENDPOINTS
    # =========================================================================
    
    if DEDUPLICATION_AVAILABLE:
        
        @app.post("/api/dedup/analyze")
        def api_dedup_analyze(kb: str = Query("default")):
            """Phân tích duplicates trong knowledge base."""
            try:
                # This would need access to chunks from the index
                # For now, return feature info
                return {
                    "ok": True,
                    "message": "Deduplication analysis available",
                    "features": {
                        "exact_matching": True,
                        "fuzzy_matching": True,
                        "similarity_threshold": 0.95
                    }
                }
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        rag_logger.info("ENHANCED", "Deduplication endpoints registered")
    
    # =========================================================================
    # STREAMING ENDPOINTS
    # =========================================================================
    
    if STREAMING_AVAILABLE:
        streaming_manager = get_streaming_manager()
        
        @app.get("/api/streaming/status")
        def api_streaming_status():
            """Lấy trạng thái streaming."""
            try:
                return {
                    "ok": True,
                    "available": True,
                    "active_sessions": len(streaming_manager.sessions)
                }
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        rag_logger.info("ENHANCED", "Streaming endpoints registered")
    
    # =========================================================================
    # METADATA ENHANCEMENT ENDPOINTS
    # =========================================================================
    
    if METADATA_ENHANCER_AVAILABLE:
        
        @app.get("/api/metadata/info")
        def api_metadata_info():
            """Thông tin về metadata enhancement."""
            return {
                "ok": True,
                "features": {
                    "content_hash": True,
                    "content_stats": True,
                    "file_info": True,
                    "chunk_tracking": True
                }
            }
        
        rag_logger.info("ENHANCED", "Metadata enhancement endpoints registered")
    
    # =========================================================================
    # BATCH PROCESSING ENDPOINTS
    # =========================================================================
    
    if BATCH_PROCESSOR_AVAILABLE:
        
        @app.get("/api/batch/info")
        def api_batch_info():
            """Thông tin về batch processing."""
            return {
                "ok": True,
                "features": {
                    "sequential_processing": True,
                    "parallel_processing": True,
                    "progress_tracking": True,
                    "batch_size_configurable": True
                }
            }
        
        rag_logger.info("ENHANCED", "Batch processing endpoints registered")
    
    # =========================================================================
    # FEATURE STATUS ENDPOINT
    # =========================================================================
    
    @app.get("/api/enhanced/status")
    def api_enhanced_status():
        """Lấy trạng thái các tính năng nâng cao."""
        return {
            "ok": True,
            "features": {
                "streaming": STREAMING_AVAILABLE,
                "conversation_memory": CONVERSATION_MEMORY_AVAILABLE,
                "analytics": ANALYTICS_AVAILABLE,
                "deduplication": DEDUPLICATION_AVAILABLE,
                "batch_processing": BATCH_PROCESSOR_AVAILABLE,
                "metadata_enhancement": METADATA_ENHANCER_AVAILABLE
            },
            "version": "1.0",
            "registered_at": datetime.now().isoformat()
        }
    
    rag_logger.info("ENHANCED", "All enhanced feature endpoints registered successfully")


# =============================================================================
#                           HELPER FUNCTIONS
# =============================================================================

def track_query_with_analytics(
    question: str,
    kb: str,
    response_time: float,
    answer: str,
    sources: List[Dict],
    session_id: Optional[str] = None,
    use_hybrid: bool = True,
    use_reranker: bool = True
):
    """
    Helper để track query trong analytics.
    Gọi function này sau mỗi query thành công.
    
    Example:
        from enhanced_features import track_query_with_analytics
        
        # Sau khi xử lý query
        track_query_with_analytics(
            question=question,
            kb=kb,
            response_time=time.time() - start_time,
            answer=answer,
            sources=sources_list,
            session_id=session_id
        )
    """
    if ANALYTICS_AVAILABLE:
        try:
            source_names = [s.get("source", s.get("meta", {}).get("source", "unknown")) 
                           for s in sources]
            
            track_query(
                question=question,
                kb=kb,
                response_time=response_time,
                num_sources=len(sources),
                answer_length=len(answer),
                use_hybrid=use_hybrid,
                use_reranker=use_reranker,
                session_id=session_id,
                sources=source_names
            )
        except Exception as e:
            rag_logger.warning("ANALYTICS", f"Failed to track query: {e}")


def add_conversation_context(
    session_id: str,
    question: str,
    answer: str,
    kb: str = "default"
):
    """
    Helper để thêm exchange vào conversation memory.
    Gọi function này sau mỗi query thành công.
    
    Example:
        from enhanced_features import add_conversation_context
        
        # Sau khi có câu trả lời
        add_conversation_context(
            session_id=session_id,
            question=question,
            answer=answer,
            kb=kb
        )
    """
    if CONVERSATION_MEMORY_AVAILABLE:
        try:
            manager = get_conversation_manager()
            manager.add_exchange(
                session_id=session_id,
                question=question,
                answer=answer,
                kb=kb
            )
        except Exception as e:
            rag_logger.warning("CONVERSATION", f"Failed to add exchange: {e}")


def get_conversation_context_for_prompt(session_id: str) -> str:
    """
    Helper để lấy context từ conversation memory.
    Sử dụng trong prompt để cung cấp context.
    
    Example:
        from enhanced_features import get_conversation_context_for_prompt
        
        # Trước khi tạo prompt
        context = get_conversation_context_for_prompt(session_id)
        if context:
            prompt = f"{context}\n\n{original_prompt}"
    """
    if CONVERSATION_MEMORY_AVAILABLE:
        try:
            manager = get_conversation_manager()
            return manager.get_context(session_id, include_system=True)
        except Exception as e:
            rag_logger.warning("CONVERSATION", f"Failed to get context: {e}")
    return ""


# =============================================================================
#                           MODULE INFO
# =============================================================================

def get_module_info() -> Dict[str, Any]:
    """Lấy thông tin về các modules đã cài đặt."""
    return {
        "enhanced_features_version": "1.0",
        "modules": {
            "streaming_handler": STREAMING_AVAILABLE,
            "conversation_memory": CONVERSATION_MEMORY_AVAILABLE,
            "analytics": ANALYTICS_AVAILABLE,
            "deduplication": DEDUPLICATION_AVAILABLE,
            "batch_processor": BATCH_PROCESSOR_AVAILABLE,
            "metadata_enhancer": METADATA_ENHANCER_AVAILABLE
        },
        "total_available": sum([
            STREAMING_AVAILABLE,
            CONVERSATION_MEMORY_AVAILABLE,
            ANALYTICS_AVAILABLE,
            DEDUPLICATION_AVAILABLE,
            BATCH_PROCESSOR_AVAILABLE,
            METADATA_ENHANCER_AVAILABLE
        ])
    }


if __name__ == "__main__":
    # Print module info when run directly
    import json
    print(json.dumps(get_module_info(), indent=2))
