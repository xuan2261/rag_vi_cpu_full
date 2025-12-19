# -*- coding: utf-8 -*-
"""
=============================================================================
                    ANALYTICS MODULE - PHÂN TÍCH SỬ DỤNG HỆ THỐNG
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module phân tích và thống kê sử dụng hệ thống RAG.
Theo dõi queries, response times, và các metrics khác.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import json
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import re

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class QueryRecord:
    """Record của một query."""
    timestamp: str
    question: str
    kb: str
    response_time: float
    num_sources: int
    answer_length: int
    use_hybrid: bool = True
    use_reranker: bool = True
    session_id: Optional[str] = None
    sources: Optional[List[str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QueryRecord':
        """Create from dictionary."""
        return cls(
            timestamp=data['timestamp'],
            question=data['question'],
            kb=data.get('kb', 'default'),
            response_time=data['response_time'],
            num_sources=data.get('num_sources', 0),
            answer_length=data.get('answer_length', 0),
            use_hybrid=data.get('use_hybrid', True),
            use_reranker=data.get('use_reranker', True),
            session_id=data.get('session_id'),
            sources=data.get('sources')
        )


class QueryAnalytics:
    """
    Phân tích và thống kê queries.
    Lưu trữ và phân tích lịch sử queries.
    """
    
    def __init__(self, storage_file: Optional[Path] = None, max_records: int = 10000):
        """
        Khởi tạo analytics.
        
        Args:
            storage_file: File lưu trữ records
            max_records: Số records tối đa lưu trữ
        """
        self.storage_file = Path(storage_file) if storage_file else Path("query_analytics.json")
        self.max_records = max_records
        self.records: List[QueryRecord] = []
        self._lock = threading.Lock()
        
        self._load_records()
    
    def _load_records(self):
        """Load records từ file."""
        if self.storage_file.exists():
            try:
                with open(self.storage_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.records = [QueryRecord.from_dict(r) for r in data]
                rag_logger.info("ANALYTICS", f"Loaded {len(self.records)} query records")
            except Exception as e:
                rag_logger.error("ANALYTICS", f"Failed to load records: {e}")
                self.records = []
    
    def _save_records(self):
        """Save records to file."""
        try:
            with open(self.storage_file, 'w', encoding='utf-8') as f:
                json.dump([r.to_dict() for r in self.records], f, 
                         ensure_ascii=False, indent=2)
        except Exception as e:
            rag_logger.error("ANALYTICS", f"Failed to save records: {e}")
    
    def add_query(self, 
                  question: str,
                  kb: str,
                  response_time: float,
                  num_sources: int,
                  answer_length: int,
                  use_hybrid: bool = True,
                  use_reranker: bool = True,
                  session_id: Optional[str] = None,
                  sources: Optional[List[str]] = None):
        """
        Thêm một query record.
        
        Args:
            question: Câu hỏi
            kb: Knowledge base
            response_time: Thời gian xử lý (giây)
            num_sources: Số nguồn tài liệu
            answer_length: Độ dài câu trả lời
            use_hybrid: Có dùng hybrid search không
            use_reranker: Có dùng reranker không
            session_id: ID session (optional)
            sources: Danh sách tên nguồn (optional)
        """
        record = QueryRecord(
            timestamp=datetime.now().isoformat(),
            question=question,
            kb=kb,
            response_time=response_time,
            num_sources=num_sources,
            answer_length=answer_length,
            use_hybrid=use_hybrid,
            use_reranker=use_reranker,
            session_id=session_id,
            sources=sources
        )
        
        with self._lock:
            self.records.append(record)
            
            # Trim if too many
            if len(self.records) > self.max_records:
                self.records = self.records[-self.max_records:]
            
            self._save_records()
    
    def get_overview_stats(self) -> Dict[str, Any]:
        """
        Lấy thống kê tổng quan.
        
        Returns:
            Dictionary thống kê
        """
        if not self.records:
            return {
                'total_queries': 0,
                'avg_response_time': 0,
                'avg_sources': 0,
                'avg_answer_length': 0,
                'queries_today': 0,
                'queries_this_week': 0
            }
        
        now = datetime.now()
        today = now.date()
        week_ago = now - timedelta(days=7)
        
        response_times = [r.response_time for r in self.records]
        num_sources = [r.num_sources for r in self.records]
        answer_lengths = [r.answer_length for r in self.records]
        
        # Count queries by time
        queries_today = sum(1 for r in self.records 
                          if datetime.fromisoformat(r.timestamp).date() == today)
        queries_week = sum(1 for r in self.records 
                         if datetime.fromisoformat(r.timestamp) > week_ago)
        
        return {
            'total_queries': len(self.records),
            'avg_response_time': sum(response_times) / len(response_times),
            'min_response_time': min(response_times),
            'max_response_time': max(response_times),
            'avg_sources': sum(num_sources) / len(num_sources),
            'avg_answer_length': sum(answer_lengths) / len(answer_lengths),
            'queries_today': queries_today,
            'queries_this_week': queries_week,
            'first_query': self.records[0].timestamp if self.records else None,
            'last_query': self.records[-1].timestamp if self.records else None
        }
    
    def get_time_series(self, 
                        period: str = 'day',
                        limit: int = 30) -> List[Dict[str, Any]]:
        """
        Lấy time series data.
        
        Args:
            period: 'hour', 'day', or 'week'
            limit: Số periods tối đa
            
        Returns:
            List of {period, count, avg_response_time}
        """
        if not self.records:
            return []
        
        # Group by period
        grouped = defaultdict(list)
        
        for record in self.records:
            dt = datetime.fromisoformat(record.timestamp)
            
            if period == 'hour':
                key = dt.strftime('%Y-%m-%d %H:00')
            elif period == 'day':
                key = dt.strftime('%Y-%m-%d')
            else:  # week
                key = dt.strftime('%Y-W%W')
            
            grouped[key].append(record)
        
        # Build result
        result = []
        for key in sorted(grouped.keys())[-limit:]:
            records = grouped[key]
            result.append({
                'period': key,
                'count': len(records),
                'avg_response_time': sum(r.response_time for r in records) / len(records),
                'avg_sources': sum(r.num_sources for r in records) / len(records)
            })
        
        return result
    
    def get_kb_stats(self) -> Dict[str, Dict[str, Any]]:
        """
        Lấy thống kê theo knowledge base.
        
        Returns:
            Dict of {kb_name: stats}
        """
        grouped = defaultdict(list)
        
        for record in self.records:
            grouped[record.kb].append(record)
        
        result = {}
        for kb, records in grouped.items():
            response_times = [r.response_time for r in records]
            result[kb] = {
                'total_queries': len(records),
                'avg_response_time': sum(response_times) / len(response_times),
                'last_query': max(r.timestamp for r in records)
            }
        
        return result
    
    def get_popular_words(self, 
                          limit: int = 20,
                          exclude_stopwords: bool = True) -> List[Dict[str, Any]]:
        """
        Lấy từ khóa phổ biến trong queries.
        
        Args:
            limit: Số từ tối đa
            exclude_stopwords: Loại bỏ stopwords
            
        Returns:
            List of {word, count}
        """
        # Vietnamese stopwords
        stopwords = {
            'là', 'của', 'và', 'có', 'được', 'trong', 'cho', 'về', 'này', 
            'đã', 'với', 'từ', 'theo', 'như', 'không', 'một', 'những', 
            'các', 'để', 'khi', 'thì', 'nếu', 'hay', 'hoặc', 'mà', 'tôi',
            'bạn', 'họ', 'nó', 'gì', 'nào', 'sao', 'vì', 'mà'
        }
        
        all_words = []
        for record in self.records:
            # Simple tokenization
            words = re.findall(r'\w+', record.question.lower())
            
            if exclude_stopwords:
                words = [w for w in words if w not in stopwords and len(w) > 2]
            
            all_words.extend(words)
        
        # Count
        word_counts = Counter(all_words)
        
        return [
            {'word': word, 'count': count}
            for word, count in word_counts.most_common(limit)
        ]
    
    def get_response_time_distribution(self, bins: int = 10) -> List[Dict[str, Any]]:
        """
        Lấy phân bổ response time.
        
        Args:
            bins: Số bins
            
        Returns:
            List of {range, count}
        """
        if not self.records:
            return []
        
        times = [r.response_time for r in self.records]
        min_time = min(times)
        max_time = max(times)
        
        if max_time == min_time:
            return [{'range': f'{min_time:.1f}s', 'count': len(times)}]
        
        bin_size = (max_time - min_time) / bins
        
        result = []
        for i in range(bins):
            bin_start = min_time + i * bin_size
            bin_end = bin_start + bin_size
            
            count = sum(1 for t in times if bin_start <= t < bin_end)
            
            result.append({
                'range': f'{bin_start:.1f}-{bin_end:.1f}s',
                'bin_start': bin_start,
                'bin_end': bin_end,
                'count': count
            })
        
        return result
    
    def get_recent_queries(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Lấy queries gần đây.
        
        Args:
            limit: Số queries tối đa
            
        Returns:
            List of query records
        """
        return [r.to_dict() for r in reversed(self.records[-limit:])]
    
    def search_queries(self, 
                       keyword: str,
                       limit: int = 50) -> List[Dict[str, Any]]:
        """
        Tìm kiếm trong queries.
        
        Args:
            keyword: Từ khóa tìm kiếm
            limit: Số kết quả tối đa
            
        Returns:
            List of matching queries
        """
        keyword_lower = keyword.lower()
        
        matches = []
        for record in reversed(self.records):
            if keyword_lower in record.question.lower():
                matches.append(record.to_dict())
                if len(matches) >= limit:
                    break
        
        return matches
    
    def export_to_csv(self, file_path: Path) -> bool:
        """
        Export records to CSV.
        
        Args:
            file_path: Đường dẫn file CSV
            
        Returns:
            True nếu thành công
        """
        try:
            import csv
            
            with open(file_path, 'w', newline='', encoding='utf-8') as f:
                if not self.records:
                    return True
                    
                writer = csv.DictWriter(f, fieldnames=self.records[0].to_dict().keys())
                writer.writeheader()
                
                for record in self.records:
                    row = record.to_dict()
                    row['sources'] = ','.join(row['sources']) if row['sources'] else ''
                    writer.writerow(row)
            
            return True
            
        except Exception as e:
            rag_logger.error("ANALYTICS", f"Failed to export CSV: {e}")
            return False
    
    def clear_records(self):
        """Xóa tất cả records."""
        with self._lock:
            self.records = []
            self._save_records()
        rag_logger.info("ANALYTICS", "Cleared all analytics records")


# Global analytics instance
_analytics: Optional[QueryAnalytics] = None


def get_analytics(storage_file: Optional[Path] = None) -> QueryAnalytics:
    """
    Lấy global analytics instance.
    
    Args:
        storage_file: File lưu trữ (chỉ dùng lần đầu)
        
    Returns:
        QueryAnalytics instance
    """
    global _analytics
    
    if _analytics is None:
        if storage_file is None:
            storage_file = Path(__file__).parent / "query_analytics.json"
        
        _analytics = QueryAnalytics(storage_file=storage_file)
        rag_logger.info("ANALYTICS", "Initialized analytics system")
    
    return _analytics


def track_query(question: str, kb: str, response_time: float, 
               num_sources: int, answer_length: int, **kwargs):
    """
    Helper function để track một query.
    
    Args:
        question: Câu hỏi
        kb: Knowledge base
        response_time: Thời gian xử lý
        num_sources: Số nguồn
        answer_length: Độ dài câu trả lời
        **kwargs: Các tham số khác
    """
    analytics = get_analytics()
    analytics.add_query(
        question=question,
        kb=kb,
        response_time=response_time,
        num_sources=num_sources,
        answer_length=answer_length,
        **kwargs
    )
