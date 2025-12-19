# -*- coding: utf-8 -*-
"""
=============================================================================
                    METADATA ENHANCER - NÂNG CAO METADATA TÀI LIỆU
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module nâng cao metadata cho documents khi ingest.
Thêm thông tin như file size, timestamps, content stats, v.v.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import hashlib
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class DocumentStats:
    """Thống kê của một document."""
    char_count: int
    word_count: int
    line_count: int
    sentence_count: int
    avg_word_length: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'char_count': self.char_count,
            'word_count': self.word_count,
            'line_count': self.line_count,
            'sentence_count': self.sentence_count,
            'avg_word_length': round(self.avg_word_length, 2)
        }


class TextAnalyzer:
    """Phân tích text content."""
    
    # Vietnamese sentence endings
    SENTENCE_ENDINGS = re.compile(r'[.!?]\s+')
    
    @classmethod
    def count_sentences(cls, text: str) -> int:
        """Đếm số câu."""
        sentences = cls.SENTENCE_ENDINGS.split(text)
        return len([s for s in sentences if s.strip()])
    
    @classmethod
    def count_words(cls, text: str) -> int:
        """Đếm số từ."""
        words = text.split()
        return len(words)
    
    @classmethod
    def avg_word_length(cls, text: str) -> float:
        """Tính độ dài trung bình của từ."""
        words = text.split()
        if not words:
            return 0.0
        return sum(len(w) for w in words) / len(words)
    
    @classmethod
    def analyze(cls, text: str) -> DocumentStats:
        """
        Phân tích text.
        
        Args:
            text: Text cần phân tích
            
        Returns:
            DocumentStats object
        """
        return DocumentStats(
            char_count=len(text),
            word_count=cls.count_words(text),
            line_count=text.count('\n') + 1,
            sentence_count=cls.count_sentences(text),
            avg_word_length=cls.avg_word_length(text)
        )


class MetadataEnhancer:
    """
    Nâng cao metadata cho documents.
    Thêm thông tin về file, content, và timestamps.
    """
    
    def __init__(self, 
                 base_dir: Optional[Path] = None,
                 include_content_hash: bool = True,
                 include_stats: bool = True):
        """
        Khởi tạo enhancer.
        
        Args:
            base_dir: Thư mục gốc để tính relative path
            include_content_hash: Thêm content hash
            include_stats: Thêm content stats
        """
        self.base_dir = Path(base_dir) if base_dir else None
        self.include_content_hash = include_content_hash
        self.include_stats = include_stats
        self.analyzer = TextAnalyzer()
    
    def _get_content(self, item: Any) -> str:
        """Lấy content từ item."""
        if isinstance(item, str):
            return item
        elif isinstance(item, dict):
            return item.get('text', item.get('content', item.get('page_content', '')))
        elif hasattr(item, 'page_content'):
            return item.page_content
        elif hasattr(item, 'text'):
            return item.text
        else:
            return str(item)
    
    def _get_metadata(self, item: Any) -> Dict[str, Any]:
        """Lấy metadata từ item."""
        if isinstance(item, dict):
            return item.get('metadata', {})
        elif hasattr(item, 'metadata'):
            return item.metadata if isinstance(item.metadata, dict) else {}
        else:
            return {}
    
    def _set_metadata(self, item: Any, metadata: Dict[str, Any]):
        """Set metadata cho item."""
        if isinstance(item, dict):
            item['metadata'] = metadata
        elif hasattr(item, 'metadata'):
            item.metadata = metadata
    
    def _get_source_path(self, item: Any) -> Optional[Path]:
        """Lấy source path từ item."""
        metadata = self._get_metadata(item)
        source = metadata.get('source', '')
        
        if source:
            return Path(source)
        return None
    
    def enhance_document(self, document: Any) -> Any:
        """
        Nâng cao metadata cho một document.
        
        Args:
            document: Document cần enhance
            
        Returns:
            Document đã được enhance
        """
        content = self._get_content(document)
        metadata = self._get_metadata(document).copy()
        source_path = self._get_source_path(document)
        
        # Timestamp
        metadata['enhanced_at'] = datetime.now().isoformat()
        
        # Content hash
        if self.include_content_hash:
            metadata['content_hash'] = hashlib.md5(content.encode('utf-8')).hexdigest()
        
        # Content stats
        if self.include_stats:
            stats = self.analyzer.analyze(content)
            metadata.update(stats.to_dict())
        
        # File info
        if source_path and source_path.exists():
            stat = source_path.stat()
            
            metadata['filename'] = source_path.name
            metadata['file_extension'] = source_path.suffix
            metadata['file_size_bytes'] = stat.st_size
            metadata['file_created_at'] = datetime.fromtimestamp(stat.st_ctime).isoformat()
            metadata['file_modified_at'] = datetime.fromtimestamp(stat.st_mtime).isoformat()
            
            # Relative path
            if self.base_dir:
                try:
                    metadata['relative_path'] = str(source_path.relative_to(self.base_dir))
                except ValueError:
                    metadata['relative_path'] = str(source_path)
            else:
                metadata['relative_path'] = str(source_path)
        
        # Set updated metadata
        self._set_metadata(document, metadata)
        
        return document
    
    def enhance_documents(self, documents: List[Any]) -> List[Any]:
        """
        Nâng cao metadata cho nhiều documents.
        
        Args:
            documents: List documents
            
        Returns:
            List documents đã enhance
        """
        enhanced = []
        
        for doc in documents:
            try:
                enhanced_doc = self.enhance_document(doc)
                enhanced.append(enhanced_doc)
            except Exception as e:
                rag_logger.warning("METADATA", f"Error enhancing document: {e}")
                enhanced.append(doc)
        
        rag_logger.info("METADATA", f"Enhanced metadata for {len(enhanced)} documents")
        
        return enhanced
    
    def enhance_chunk(self, chunk: Any, 
                      chunk_index: int, 
                      total_chunks: int,
                      parent_doc_id: Optional[str] = None) -> Any:
        """
        Nâng cao metadata cho một chunk.
        
        Args:
            chunk: Chunk cần enhance
            chunk_index: Index của chunk
            total_chunks: Tổng số chunks
            parent_doc_id: ID của document gốc
            
        Returns:
            Chunk đã enhance
        """
        # Enhance như document thường
        chunk = self.enhance_document(chunk)
        
        # Thêm chunk-specific metadata
        metadata = self._get_metadata(chunk)
        metadata['chunk_index'] = chunk_index
        metadata['total_chunks'] = total_chunks
        
        if parent_doc_id:
            metadata['parent_doc_id'] = parent_doc_id
        
        # Position info
        metadata['is_first_chunk'] = chunk_index == 0
        metadata['is_last_chunk'] = chunk_index == total_chunks - 1
        
        self._set_metadata(chunk, metadata)
        
        return chunk
    
    def enhance_chunks(self, chunks: List[Any], 
                       parent_doc_id: Optional[str] = None) -> List[Any]:
        """
        Nâng cao metadata cho nhiều chunks.
        
        Args:
            chunks: List chunks
            parent_doc_id: ID của document gốc
            
        Returns:
            List chunks đã enhance
        """
        total = len(chunks)
        enhanced = []
        
        for idx, chunk in enumerate(chunks):
            try:
                enhanced_chunk = self.enhance_chunk(
                    chunk, idx, total, parent_doc_id
                )
                enhanced.append(enhanced_chunk)
            except Exception as e:
                rag_logger.warning("METADATA", f"Error enhancing chunk {idx}: {e}")
                enhanced.append(chunk)
        
        return enhanced


def enhance_document_metadata(
    documents: List[Any],
    base_dir: Optional[Path] = None,
    include_hash: bool = True,
    include_stats: bool = True
) -> List[Any]:
    """
    Helper function để enhance metadata.
    
    Args:
        documents: List documents
        base_dir: Thư mục gốc
        include_hash: Thêm content hash
        include_stats: Thêm content stats
        
    Returns:
        List documents đã enhance
    """
    enhancer = MetadataEnhancer(
        base_dir=base_dir,
        include_content_hash=include_hash,
        include_stats=include_stats
    )
    
    return enhancer.enhance_documents(documents)


def enhance_chunk_metadata(
    chunks: List[Any],
    base_dir: Optional[Path] = None,
    parent_doc_id: Optional[str] = None
) -> List[Any]:
    """
    Helper function để enhance metadata cho chunks.
    
    Args:
        chunks: List chunks
        base_dir: Thư mục gốc
        parent_doc_id: ID document gốc
        
    Returns:
        List chunks đã enhance
    """
    enhancer = MetadataEnhancer(
        base_dir=base_dir,
        include_content_hash=True,
        include_stats=True
    )
    
    return enhancer.enhance_chunks(chunks, parent_doc_id)


def get_document_summary(documents: List[Any]) -> Dict[str, Any]:
    """
    Lấy summary thống kê của documents.
    
    Args:
        documents: List documents
        
    Returns:
        Dictionary summary
    """
    if not documents:
        return {
            'total_documents': 0,
            'total_chars': 0,
            'total_words': 0,
            'avg_doc_length': 0
        }
    
    enhancer = MetadataEnhancer()
    analyzer = TextAnalyzer()
    
    total_chars = 0
    total_words = 0
    file_types = {}
    
    for doc in documents:
        content = enhancer._get_content(doc)
        total_chars += len(content)
        total_words += analyzer.count_words(content)
        
        source = enhancer._get_source_path(doc)
        if source:
            ext = source.suffix.lower()
            file_types[ext] = file_types.get(ext, 0) + 1
    
    return {
        'total_documents': len(documents),
        'total_chars': total_chars,
        'total_words': total_words,
        'avg_doc_length': total_chars / len(documents),
        'avg_words_per_doc': total_words / len(documents),
        'file_types': file_types
    }
