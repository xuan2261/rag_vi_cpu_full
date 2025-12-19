# -*- coding: utf-8 -*-
"""
=============================================================================
                    SERVER INTEGRATION - TÍCH HỢP ĐẦY ĐỦ TÍNH NĂNG MỚI
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
File này tích hợp tất cả các tính năng mới vào server FastAPI.
Import file này vào cuối index_and_run.py để kích hoạt.

Phiên bản: 1.0
Ngày tạo: 19/12/2025

HƯỚNG DẪN SỬ DỤNG:
------------------
Thêm dòng sau vào cuối file index_and_run.py (trước if __name__ == "__main__"):

    # Import và đăng ký các tính năng nâng cao
    from server_integration import integrate_enhanced_features
    integrate_enhanced_features(app)

Hoặc chạy server với file này:
    python server_integration.py --port 8000
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


def integrate_enhanced_features(app):
    """
    Tích hợp tất cả tính năng nâng cao vào FastAPI app.
    
    Args:
        app: FastAPI application instance
    """
    from fastapi import Query
    from fastapi.responses import StreamingResponse, HTMLResponse
    from pydantic import BaseModel
    
    rag_logger.info("INTEGRATION", "Starting enhanced features integration...")
    
    # =========================================================================
    # 1. ANALYTICS ENDPOINTS
    # =========================================================================
    
    try:
        from analytics import get_analytics, track_query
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
            period: str = Query("day"),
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
        
        rag_logger.info("INTEGRATION", "Analytics endpoints registered (8 endpoints)")
        
    except ImportError as e:
        rag_logger.warning("INTEGRATION", f"Analytics not available: {e}")
    
    # =========================================================================
    # 2. CONVERSATION MEMORY ENDPOINTS
    # =========================================================================
    
    try:
        from conversation_memory import get_conversation_manager
        conv_manager = get_conversation_manager()
        
        @app.get("/api/conversations")
        def api_list_conversations(limit: int = Query(20)):
            """Liệt kê các sessions hội thoại."""
            try:
                sessions = conv_manager.list_sessions(limit)
                return {"ok": True, "sessions": sessions}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}")
        def api_get_conversation(session_id: str):
            """Lấy thông tin một session."""
            try:
                info = conv_manager.get_session_info(session_id)
                if info is None:
                    return {"ok": False, "error": "Session not found"}
                return {"ok": True, "session": info}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}/context")
        def api_get_conversation_context(session_id: str):
            """Lấy context của session."""
            try:
                context = conv_manager.get_context(session_id, include_system=True)
                return {"ok": True, "context": context}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.delete("/api/conversations/{session_id}")
        def api_delete_conversation(session_id: str):
            """Xóa một session."""
            try:
                conv_manager.clear_session(session_id)
                return {"ok": True, "message": f"Session {session_id} deleted"}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        @app.get("/api/conversations/{session_id}/export")
        def api_export_conversation(session_id: str):
            """Export session dưới dạng JSON."""
            try:
                data = conv_manager.export_session(session_id)
                if data is None:
                    return {"ok": False, "error": "Session not found"}
                return {"ok": True, "data": data}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        
        rag_logger.info("INTEGRATION", "Conversation memory endpoints registered (5 endpoints)")
        
    except ImportError as e:
        rag_logger.warning("INTEGRATION", f"Conversation memory not available: {e}")
    
    # =========================================================================
    # 3. STREAMING ENDPOINT
    # =========================================================================
    
    try:
        from streaming_llama import create_llama_cpp_streaming_generator, build_context_from_chunks
        
        class StreamRequest(BaseModel):
            question: str
            kb: str = "default"
            top_k: int = 5
            max_tokens: int = 512
            temperature: float = 0.7
            session_id: Optional[str] = None
        
        @app.post("/ask/stream")
        async def api_ask_stream(req: StreamRequest):
            """
            Streaming RAG endpoint - trả về response từng token.
            
            Sử dụng Server-Sent Events (SSE) format.
            """
            try:
                # Import từ index_and_run
                from index_and_run import (
                    load_llm, load_emb, load_index, 
                    hybrid_search, rerank_passages,
                    SYSTEM_PROMPT, HYBRID_POOL
                )
                
                rag_logger.info("STREAMING", f"Streaming request: {req.question[:50]}...")
                
                # Load models
                llm = load_llm()
                emb = load_emb()
                
                # Load index
                try:
                    index, chunks, bm25 = load_index(req.kb)
                except Exception as e:
                    return StreamingResponse(
                        iter([f"data: {json.dumps({'error': f'KB not found: {e}'})}\n\n"]),
                        media_type="text/event-stream"
                    )
                
                # Hybrid search
                candidates = hybrid_search(
                    req.question, index, bm25, chunks, emb, 
                    top_k=req.top_k * 2, pool=HYBRID_POOL
                )
                
                # Rerank
                passages = rerank_passages(req.question, candidates, top_k=req.top_k)
                
                # Build context
                context = build_context_from_chunks(passages)
                
                # Build prompt
                prompt = f"""{SYSTEM_PROMPT}

Dựa vào thông tin sau đây để trả lời câu hỏi:

=== THÔNG TIN TỪ TÀI LIỆU ===
{context}
=== HẾT THÔNG TIN ===

Câu hỏi: {req.question}

Trả lời chi tiết bằng tiếng Việt:"""
                
                # Return streaming response
                return StreamingResponse(
                    create_llama_cpp_streaming_generator(
                        llm=llm,
                        prompt=prompt,
                        max_tokens=req.max_tokens,
                        temperature=req.temperature
                    ),
                    media_type="text/event-stream"
                )
                
            except Exception as e:
                rag_logger.error("STREAMING", f"Streaming error: {e}")
                return StreamingResponse(
                    iter([f"data: {json.dumps({'error': str(e)})}\n\n"]),
                    media_type="text/event-stream"
                )
        
        rag_logger.info("INTEGRATION", "Streaming endpoint registered: POST /ask/stream")
        
    except ImportError as e:
        rag_logger.warning("INTEGRATION", f"Streaming not available: {e}")
    
    # =========================================================================
    # 4. ANALYTICS DASHBOARD ROUTE
    # =========================================================================
    
    @app.get("/analytics")
    async def analytics_dashboard():
        """Redirect to analytics dashboard."""
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/static/analytics.html")
    
    rag_logger.info("INTEGRATION", "Analytics dashboard route registered: GET /analytics")
    
    # =========================================================================
    # 5. ENHANCED STATUS ENDPOINT
    # =========================================================================
    
    @app.get("/api/enhanced/status")
    def api_enhanced_status():
        """Lấy trạng thái các tính năng nâng cao."""
        features = {
            "analytics": False,
            "conversation_memory": False,
            "streaming": False,
            "deduplication": False,
            "batch_processing": False,
            "metadata_enhancement": False
        }
        
        try:
            from analytics import get_analytics
            features["analytics"] = True
        except: pass
        
        try:
            from conversation_memory import get_conversation_manager
            features["conversation_memory"] = True
        except: pass
        
        try:
            from streaming_llama import create_llama_cpp_streaming_generator
            features["streaming"] = True
        except: pass
        
        try:
            from deduplication import DocumentDeduplicator
            features["deduplication"] = True
        except: pass
        
        try:
            from batch_processor import BatchProcessor
            features["batch_processing"] = True
        except: pass
        
        try:
            from metadata_enhancer import MetadataEnhancer
            features["metadata_enhancement"] = True
        except: pass
        
        return {
            "ok": True,
            "features": features,
            "active_count": sum(features.values()),
            "total_count": len(features),
            "version": "1.0",
            "registered_at": datetime.now().isoformat()
        }
    
    rag_logger.info("INTEGRATION", "Enhanced status endpoint registered")
    
    # =========================================================================
    # SUMMARY
    # =========================================================================
    
    rag_logger.info("INTEGRATION", "=" * 50)
    rag_logger.info("INTEGRATION", "Enhanced features integration completed!")
    rag_logger.info("INTEGRATION", "New endpoints:")
    rag_logger.info("INTEGRATION", "  - GET  /api/analytics/*       (8 endpoints)")
    rag_logger.info("INTEGRATION", "  - GET  /api/conversations/*   (5 endpoints)")
    rag_logger.info("INTEGRATION", "  - POST /ask/stream            (SSE streaming)")
    rag_logger.info("INTEGRATION", "  - GET  /analytics             (Dashboard)")
    rag_logger.info("INTEGRATION", "  - GET  /api/enhanced/status   (Feature status)")
    rag_logger.info("INTEGRATION", "=" * 50)
    
    return app


# =============================================================================
#                           STANDALONE RUNNER
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("     SERVER INTEGRATION - ENHANCED FEATURES")
    print("=" * 60)
    print()
    print("Để tích hợp các tính năng này vào server, thêm code sau")
    print("vào cuối file index_and_run.py (trước if __name__):")
    print()
    print("    from server_integration import integrate_enhanced_features")
    print("    integrate_enhanced_features(app)")
    print()
    print("Sau đó chạy server như bình thường:")
    print("    python index_and_run.py")
    print()
    print("Các endpoints mới sẽ có sẵn:")
    print("  - /api/analytics/*")
    print("  - /api/conversations/*")
    print("  - /ask/stream")
    print("  - /analytics (Dashboard HTML)")
    print("  - /api/enhanced/status")
    print()
