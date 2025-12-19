# -*- coding: utf-8 -*-
"""
=============================================================================
                    BATCH PROCESSOR - XỬ LÝ HÀNG LOẠT VỚI PROGRESS
                           HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================
Module xử lý hàng loạt với progress tracking.
Hỗ trợ sequential và parallel processing.

Phiên bản: 1.0
Ngày tạo: 19/12/2025
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from typing import List, Callable, Any, Optional, Generator, Tuple
import threading

try:
    from rag_logger import rag_logger
except ImportError:
    import logging
    rag_logger = logging.getLogger(__name__)


@dataclass
class BatchResult:
    """Kết quả của batch processing."""
    total_items: int
    successful: int
    failed: int
    duration_seconds: float
    errors: List[Tuple[int, str]]  # (index, error_message)
    
    @property
    def success_rate(self) -> float:
        """Tỷ lệ thành công."""
        if self.total_items == 0:
            return 0.0
        return self.successful / self.total_items
    
    @property
    def items_per_second(self) -> float:
        """Tốc độ xử lý."""
        if self.duration_seconds == 0:
            return 0.0
        return self.successful / self.duration_seconds


class ProgressTracker:
    """Theo dõi tiến độ xử lý."""
    
    def __init__(self, total: int, description: str = "Processing"):
        """
        Khởi tạo tracker.
        
        Args:
            total: Tổng số items
            description: Mô tả công việc
        """
        self.total = total
        self.description = description
        self.current = 0
        self.start_time = datetime.now()
        self._lock = threading.Lock()
        self._callbacks: List[Callable[[int, int, float], None]] = []
    
    def add_callback(self, callback: Callable[[int, int, float], None]):
        """
        Thêm callback khi progress update.
        
        Callback nhận: (current, total, percentage)
        """
        self._callbacks.append(callback)
    
    def update(self, n: int = 1):
        """Update progress."""
        with self._lock:
            self.current += n
            percentage = (self.current / self.total * 100) if self.total > 0 else 0
            
            for callback in self._callbacks:
                try:
                    callback(self.current, self.total, percentage)
                except Exception:
                    pass
    
    def get_progress(self) -> dict:
        """Lấy thông tin progress hiện tại."""
        elapsed = (datetime.now() - self.start_time).total_seconds()
        percentage = (self.current / self.total * 100) if self.total > 0 else 0
        
        # Estimate remaining time
        if self.current > 0:
            rate = self.current / elapsed
            remaining = (self.total - self.current) / rate if rate > 0 else 0
        else:
            remaining = 0
        
        return {
            'current': self.current,
            'total': self.total,
            'percentage': percentage,
            'elapsed_seconds': elapsed,
            'remaining_seconds': remaining,
            'items_per_second': self.current / elapsed if elapsed > 0 else 0
        }
    
    def __str__(self) -> str:
        progress = self.get_progress()
        return (f"{self.description}: {progress['current']}/{progress['total']} "
                f"({progress['percentage']:.1f}%) - "
                f"{progress['items_per_second']:.1f} items/s")


class BatchProcessor:
    """
    Xử lý items theo batch với progress tracking.
    Hỗ trợ sequential và parallel processing.
    """
    
    def __init__(self, 
                 batch_size: int = 32,
                 num_workers: int = 1,
                 show_progress: bool = True):
        """
        Khởi tạo processor.
        
        Args:
            batch_size: Số items mỗi batch
            num_workers: Số workers cho parallel processing
            show_progress: Hiển thị progress
        """
        self.batch_size = batch_size
        self.num_workers = num_workers
        self.show_progress = show_progress
    
    def process_sequential(
        self,
        items: List[Any],
        process_fn: Callable[[Any], Any],
        description: str = "Processing"
    ) -> Tuple[List[Any], BatchResult]:
        """
        Xử lý items tuần tự.
        
        Args:
            items: List items cần xử lý
            process_fn: Function xử lý mỗi item
            description: Mô tả công việc
            
        Returns:
            Tuple (results, batch_result)
        """
        if not items:
            return [], BatchResult(0, 0, 0, 0, [])
        
        results = []
        errors = []
        tracker = ProgressTracker(len(items), description)
        
        start_time = time.time()
        
        for idx, item in enumerate(items):
            try:
                result = process_fn(item)
                results.append(result)
            except Exception as e:
                errors.append((idx, str(e)))
                results.append(None)
                rag_logger.warning("BATCH", f"Error processing item {idx}: {e}")
            
            tracker.update(1)
            
            if self.show_progress and idx % 10 == 0:
                rag_logger.info("BATCH", str(tracker))
        
        duration = time.time() - start_time
        
        batch_result = BatchResult(
            total_items=len(items),
            successful=len(items) - len(errors),
            failed=len(errors),
            duration_seconds=duration,
            errors=errors
        )
        
        rag_logger.info("BATCH", 
                       f"Completed: {batch_result.successful}/{batch_result.total_items} "
                       f"in {duration:.1f}s ({batch_result.items_per_second:.1f} items/s)")
        
        return results, batch_result
    
    def process_batched(
        self,
        items: List[Any],
        process_fn: Callable[[List[Any]], List[Any]],
        description: str = "Processing"
    ) -> Tuple[List[Any], BatchResult]:
        """
        Xử lý items theo batch (function nhận cả batch).
        
        Args:
            items: List items cần xử lý
            process_fn: Function xử lý cả batch
            description: Mô tả công việc
            
        Returns:
            Tuple (results, batch_result)
        """
        if not items:
            return [], BatchResult(0, 0, 0, 0, [])
        
        results = []
        errors = []
        total_batches = (len(items) + self.batch_size - 1) // self.batch_size
        tracker = ProgressTracker(total_batches, description)
        
        start_time = time.time()
        
        for i in range(0, len(items), self.batch_size):
            batch = items[i:i + self.batch_size]
            batch_idx = i // self.batch_size
            
            try:
                batch_results = process_fn(batch)
                results.extend(batch_results)
            except Exception as e:
                errors.append((batch_idx, str(e)))
                results.extend([None] * len(batch))
                rag_logger.warning("BATCH", f"Error processing batch {batch_idx}: {e}")
            
            tracker.update(1)
            
            if self.show_progress:
                rag_logger.info("BATCH", str(tracker))
        
        duration = time.time() - start_time
        
        batch_result = BatchResult(
            total_items=len(items),
            successful=len(items) - len(errors) * self.batch_size,
            failed=len(errors) * self.batch_size,
            duration_seconds=duration,
            errors=errors
        )
        
        return results, batch_result
    
    def process_parallel(
        self,
        items: List[Any],
        process_fn: Callable[[Any], Any],
        description: str = "Processing"
    ) -> Tuple[List[Any], BatchResult]:
        """
        Xử lý items song song.
        
        Args:
            items: List items cần xử lý
            process_fn: Function xử lý mỗi item
            description: Mô tả công việc
            
        Returns:
            Tuple (results, batch_result)
        """
        if not items:
            return [], BatchResult(0, 0, 0, 0, [])
        
        results = [None] * len(items)
        errors = []
        tracker = ProgressTracker(len(items), description)
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            # Submit all tasks
            future_to_idx = {
                executor.submit(process_fn, item): idx 
                for idx, item in enumerate(items)
            }
            
            # Collect results
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                
                try:
                    results[idx] = future.result()
                except Exception as e:
                    errors.append((idx, str(e)))
                    rag_logger.warning("BATCH", f"Error processing item {idx}: {e}")
                
                tracker.update(1)
                
                if self.show_progress and tracker.current % 10 == 0:
                    rag_logger.info("BATCH", str(tracker))
        
        duration = time.time() - start_time
        
        batch_result = BatchResult(
            total_items=len(items),
            successful=len(items) - len(errors),
            failed=len(errors),
            duration_seconds=duration,
            errors=errors
        )
        
        rag_logger.info("BATCH", 
                       f"Parallel completed: {batch_result.successful}/{batch_result.total_items} "
                       f"in {duration:.1f}s ({batch_result.items_per_second:.1f} items/s)")
        
        return results, batch_result
    
    def process_with_generator(
        self,
        items: List[Any],
        process_fn: Callable[[Any], Any],
        description: str = "Processing"
    ) -> Generator[Tuple[int, Any, Optional[str]], None, None]:
        """
        Xử lý items và yield kết quả từng cái.
        
        Yields:
            Tuple (index, result, error_message or None)
        """
        tracker = ProgressTracker(len(items), description)
        
        for idx, item in enumerate(items):
            try:
                result = process_fn(item)
                yield (idx, result, None)
            except Exception as e:
                yield (idx, None, str(e))
            
            tracker.update(1)


def batch_encode_embeddings(
    texts: List[str],
    encode_fn: Callable[[List[str]], List[Any]],
    batch_size: int = 32
) -> List[Any]:
    """
    Helper để encode embeddings theo batch.
    
    Args:
        texts: List texts cần encode
        encode_fn: Function encode (nhận list texts)
        batch_size: Batch size
        
    Returns:
        List embeddings
    """
    processor = BatchProcessor(batch_size=batch_size, show_progress=True)
    
    results, _ = processor.process_batched(
        texts,
        encode_fn,
        description="Encoding embeddings"
    )
    
    return results


def batch_process_documents(
    documents: List[Any],
    process_fn: Callable[[Any], Any],
    batch_size: int = 10,
    parallel: bool = False,
    num_workers: int = 4
) -> Tuple[List[Any], BatchResult]:
    """
    Helper để xử lý documents theo batch.
    
    Args:
        documents: List documents
        process_fn: Function xử lý mỗi document
        batch_size: Batch size
        parallel: Sử dụng parallel processing
        num_workers: Số workers
        
    Returns:
        Tuple (results, batch_result)
    """
    processor = BatchProcessor(
        batch_size=batch_size,
        num_workers=num_workers,
        show_progress=True
    )
    
    if parallel:
        return processor.process_parallel(
            documents,
            process_fn,
            description="Processing documents"
        )
    else:
        return processor.process_sequential(
            documents,
            process_fn,
            description="Processing documents"
        )
