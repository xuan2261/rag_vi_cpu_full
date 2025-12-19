# -*- coding: utf-8 -*-
"""
=============================================================================
                    DOCUMENT DEDUPLICATION - LOẠI BỎ TÀI LIỆU TRÙNG LẶP
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module loại bỏ tài liệu và chunks trùng lặp khi ingest.
Hỗ trợ exact matching và fuzzy matching.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Set, Tuple, Dict, Any, Optional

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class DeduplicationResult:
    """Kết quả của quá trình deduplication."""
    original_count: int
    unique_count: int
    duplicates_removed: int
    duplicate_groups: List[List[int]]  # Groups of duplicate indices
    method: str
    
    @property
    def duplicate_ratio(self) -> float:
        """Tỷ lệ trùng lặp."""
        if self.original_count == 0:
            return 0.0
        return self.duplicates_removed / self.original_count
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'original_count': self.original_count,
            'unique_count': self.unique_count,
            'duplicates_removed': self.duplicates_removed,
            'duplicate_ratio': f"{self.duplicate_ratio:.2%}",
            'method': self.method,
            'num_duplicate_groups': len(self.duplicate_groups)
        }


class TextNormalizer:
    """Chuẩn hóa text trước khi so sánh."""
    
    @staticmethod
    def normalize(text: str) -> str:
        """
        Chuẩn hóa text.
        
        - Lowercase
        - Remove extra whitespace
        - Remove special characters (giữ chữ và số)
        """
        # Lowercase
        text = text.lower()
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Strip
        text = text.strip()
        
        return text
    
    @staticmethod
    def normalize_aggressive(text: str) -> str:
        """
        Chuẩn hóa mạnh hơn - chỉ giữ chữ và số.
        """
        # Lowercase
        text = text.lower()
        
        # Keep only alphanumeric and Vietnamese characters
        text = re.sub(r'[^\w\sàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]', '', text)
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()


class DocumentDeduplicator:
    """
    Loại bỏ documents trùng lặp.
    Hỗ trợ exact và fuzzy matching.
    """
    
    def __init__(self, 
                 similarity_threshold: float = 0.95,
                 normalize_text: bool = True,
                 aggressive_normalize: bool = False):
        """
        Khởi tạo deduplicator.
        
        Args:
            similarity_threshold: Ngưỡng similarity cho fuzzy matching (0-1)
            normalize_text: Chuẩn hóa text trước khi so sánh
            aggressive_normalize: Sử dụng chuẩn hóa mạnh
        """
        self.similarity_threshold = similarity_threshold
        self.normalize_text = normalize_text
        self.aggressive_normalize = aggressive_normalize
        self.normalizer = TextNormalizer()
    
    def _get_content(self, item: Any) -> str:
        """Lấy content từ item (có thể là dict, Document, hoặc string)."""
        if isinstance(item, str):
            return item
        elif isinstance(item, dict):
            return item.get('text', item.get('content', item.get('page_content', str(item))))
        elif hasattr(item, 'page_content'):
            return item.page_content
        elif hasattr(item, 'text'):
            return item.text
        else:
            return str(item)
    
    def _normalize(self, text: str) -> str:
        """Chuẩn hóa text."""
        if not self.normalize_text:
            return text
        if self.aggressive_normalize:
            return self.normalizer.normalize_aggressive(text)
        return self.normalizer.normalize(text)
    
    def _get_hash(self, text: str) -> str:
        """Tạo hash cho text."""
        normalized = self._normalize(text)
        return hashlib.md5(normalized.encode('utf-8')).hexdigest()
    
    def deduplicate_exact(self, items: List[Any]) -> Tuple[List[Any], DeduplicationResult]:
        """
        Loại bỏ duplicates chính xác (dựa trên hash).
        
        Args:
            items: List items cần deduplicate
            
        Returns:
            Tuple (unique_items, result)
        """
        if not items:
            return [], DeduplicationResult(0, 0, 0, [], "exact")
        
        seen_hashes: Dict[str, int] = {}  # hash -> first index
        unique_items = []
        duplicate_groups: Dict[str, List[int]] = defaultdict(list)  # hash -> indices
        
        for idx, item in enumerate(items):
            content = self._get_content(item)
            content_hash = self._get_hash(content)
            
            if content_hash not in seen_hashes:
                # First occurrence
                seen_hashes[content_hash] = len(unique_items)
                unique_items.append(item)
                
                # Add hash to metadata if possible
                if hasattr(item, 'metadata') and isinstance(item.metadata, dict):
                    item.metadata['content_hash'] = content_hash
                    item.metadata['dedup_method'] = 'exact'
            
            # Track duplicates
            duplicate_groups[content_hash].append(idx)
        
        # Get groups with duplicates
        dup_groups = [indices for indices in duplicate_groups.values() if len(indices) > 1]
        
        result = DeduplicationResult(
            original_count=len(items),
            unique_count=len(unique_items),
            duplicates_removed=len(items) - len(unique_items),
            duplicate_groups=dup_groups,
            method="exact"
        )
        
        rag_logger.info("DEDUPLICATION", 
                       f"Exact dedup: {result.original_count} -> {result.unique_count} "
                       f"(removed {result.duplicates_removed}, {result.duplicate_ratio:.1%})")
        
        return unique_items, result
    
    def deduplicate_fuzzy(self, items: List[Any], 
                         use_minhash: bool = True) -> Tuple[List[Any], DeduplicationResult]:
        """
        Loại bỏ near-duplicates sử dụng fuzzy matching.
        
        Args:
            items: List items cần deduplicate
            use_minhash: Sử dụng MinHash LSH (cần datasketch)
            
        Returns:
            Tuple (unique_items, result)
        """
        if not items:
            return [], DeduplicationResult(0, 0, 0, [], "fuzzy")
        
        if use_minhash:
            try:
                return self._deduplicate_minhash(items)
            except ImportError:
                rag_logger.warning("DEDUPLICATION", 
                                  "datasketch not installed, falling back to simhash")
        
        # Fallback to simpler approach
        return self._deduplicate_simhash(items)
    
    def _deduplicate_minhash(self, items: List[Any]) -> Tuple[List[Any], DeduplicationResult]:
        """Deduplicate using MinHash LSH."""
        from datasketch import MinHash, MinHashLSH
        
        # Create LSH index
        lsh = MinHashLSH(threshold=self.similarity_threshold, num_perm=128)
        
        unique_items = []
        minhashes: Dict[str, MinHash] = {}
        duplicate_groups: List[List[int]] = []
        duplicates_found: Set[int] = set()
        
        for idx, item in enumerate(items):
            content = self._get_content(item)
            normalized = self._normalize(content)
            
            # Create MinHash
            m = MinHash(num_perm=128)
            for word in normalized.split():
                m.update(word.encode('utf-8'))
            
            # Check for similar documents
            result = lsh.query(m)
            
            if not result:
                # No similar documents found
                key = f"doc_{len(unique_items)}"
                lsh.insert(key, m)
                minhashes[key] = m
                unique_items.append(item)
                
                # Add metadata
                if hasattr(item, 'metadata') and isinstance(item.metadata, dict):
                    item.metadata['dedup_method'] = 'minhash'
            else:
                # Found similar, mark as duplicate
                duplicates_found.add(idx)
        
        result = DeduplicationResult(
            original_count=len(items),
            unique_count=len(unique_items),
            duplicates_removed=len(items) - len(unique_items),
            duplicate_groups=duplicate_groups,
            method="minhash"
        )
        
        rag_logger.info("DEDUPLICATION", 
                       f"MinHash dedup: {result.original_count} -> {result.unique_count} "
                       f"(removed {result.duplicates_removed}, {result.duplicate_ratio:.1%})")
        
        return unique_items, result
    
    def _deduplicate_simhash(self, items: List[Any]) -> Tuple[List[Any], DeduplicationResult]:
        """Deduplicate using simple simhash (no external deps)."""
        unique_items = []
        seen_simhashes: List[int] = []
        
        for item in items:
            content = self._get_content(item)
            normalized = self._normalize(content)
            
            # Simple simhash using word hashes
            simhash = self._compute_simhash(normalized)
            
            # Check similarity with existing
            is_duplicate = False
            for existing_hash in seen_simhashes:
                similarity = self._simhash_similarity(simhash, existing_hash)
                if similarity >= self.similarity_threshold:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                seen_simhashes.append(simhash)
                unique_items.append(item)
                
                if hasattr(item, 'metadata') and isinstance(item.metadata, dict):
                    item.metadata['dedup_method'] = 'simhash'
        
        result = DeduplicationResult(
            original_count=len(items),
            unique_count=len(unique_items),
            duplicates_removed=len(items) - len(unique_items),
            duplicate_groups=[],
            method="simhash"
        )
        
        rag_logger.info("DEDUPLICATION", 
                       f"Simhash dedup: {result.original_count} -> {result.unique_count} "
                       f"(removed {result.duplicates_removed}, {result.duplicate_ratio:.1%})")
        
        return unique_items, result
    
    def _compute_simhash(self, text: str, bits: int = 64) -> int:
        """Compute simhash for text."""
        v = [0] * bits
        words = text.split()
        
        for word in words:
            word_hash = hash(word) & ((1 << bits) - 1)
            for i in range(bits):
                if word_hash & (1 << i):
                    v[i] += 1
                else:
                    v[i] -= 1
        
        fingerprint = 0
        for i in range(bits):
            if v[i] >= 0:
                fingerprint |= (1 << i)
        
        return fingerprint
    
    def _simhash_similarity(self, hash1: int, hash2: int, bits: int = 64) -> float:
        """Compute similarity between two simhashes."""
        x = hash1 ^ hash2
        hamming_distance = bin(x).count('1')
        return 1 - (hamming_distance / bits)
    
    def get_duplicate_pairs(self, items: List[Any]) -> List[Tuple[int, int, float]]:
        """
        Tìm tất cả cặp documents tương tự.
        
        Returns:
            List of (idx1, idx2, similarity) tuples
        """
        pairs = []
        
        for i in range(len(items)):
            content_i = self._normalize(self._get_content(items[i]))
            hash_i = self._compute_simhash(content_i)
            
            for j in range(i + 1, len(items)):
                content_j = self._normalize(self._get_content(items[j]))
                hash_j = self._compute_simhash(content_j)
                
                similarity = self._simhash_similarity(hash_i, hash_j)
                
                if similarity >= self.similarity_threshold:
                    pairs.append((i, j, similarity))
        
        return pairs


def deduplicate_chunks(chunks: List[Any], 
                       method: str = 'exact',
                       similarity_threshold: float = 0.95) -> Tuple[List[Any], DeduplicationResult]:
    """
    Helper function để deduplicate chunks.
    
    Args:
        chunks: List chunks cần deduplicate
        method: 'exact' hoặc 'fuzzy'
        similarity_threshold: Ngưỡng cho fuzzy matching
        
    Returns:
        Tuple (unique_chunks, result)
    """
    deduplicator = DocumentDeduplicator(
        similarity_threshold=similarity_threshold,
        normalize_text=True
    )
    
    if method == 'exact':
        return deduplicator.deduplicate_exact(chunks)
    else:
        return deduplicator.deduplicate_fuzzy(chunks)


def get_deduplication_stats(items: List[Any]) -> Dict[str, Any]:
    """
    Lấy thống kê về duplicates mà không thực sự remove.
    
    Args:
        items: List items cần kiểm tra
        
    Returns:
        Dictionary thống kê
    """
    deduplicator = DocumentDeduplicator()
    
    # Check exact duplicates
    _, exact_result = deduplicator.deduplicate_exact(items.copy())
    
    # Check fuzzy duplicates
    _, fuzzy_result = deduplicator.deduplicate_fuzzy(items.copy(), use_minhash=False)
    
    return {
        'total_items': len(items),
        'exact_duplicates': exact_result.duplicates_removed,
        'exact_duplicate_ratio': exact_result.duplicate_ratio,
        'fuzzy_duplicates': fuzzy_result.duplicates_removed,
        'fuzzy_duplicate_ratio': fuzzy_result.duplicate_ratio,
        'num_duplicate_groups': len(exact_result.duplicate_groups)
    }
