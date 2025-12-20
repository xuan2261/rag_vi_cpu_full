"""KB utility functions for quality metrics and statistics"""

import json
from datetime import datetime
from typing import Any, Dict, List

import numpy as np

try:
    from rank_bm25 import BM25Okapi
except ImportError:
    BM25Okapi = None


def calculate_quality_metrics(
    chunks: List[Dict], embeddings: np.ndarray, logger=None
) -> Dict[str, Any]:
    """Calculate quality metrics for the built index"""
    try:
        metrics = {
            "embedding_coverage": 100.0,
            "bm25_coverage": 100.0 if BM25Okapi is not None else 0.0,
            "duplicate_chunks": 0,
            "empty_chunks": 0,
            "validation_passed": True,
            "overall_score": 0.0,
        }

        # Check for empty chunks
        empty_count = sum(1 for chunk in chunks if not chunk.get("text", "").strip())
        metrics["empty_chunks"] = empty_count

        # Check for duplicate chunks
        texts = [chunk.get("text", "") for chunk in chunks]
        unique_texts = set(texts)
        metrics["duplicate_chunks"] = len(texts) - len(unique_texts)

        # Calculate overall quality score
        total_chunks = len(chunks)
        if total_chunks > 0:
            quality_score = (
                (total_chunks - empty_count) / total_chunks * 0.3
                + (total_chunks - metrics["duplicate_chunks"]) / total_chunks * 0.3
                + (metrics["embedding_coverage"] / 100.0) * 0.2
                + (metrics["bm25_coverage"] / 100.0) * 0.2
            ) * 100
            metrics["overall_score"] = min(100.0, max(0.0, quality_score))

        # Validation
        metrics["validation_passed"] = (
            empty_count == 0
            and metrics["duplicate_chunks"] < total_chunks * 0.1
            and embeddings.shape[0] == total_chunks
        )

        return metrics

    except Exception as e:
        if logger:
            logger.error("QUALITY_METRICS", f"Failed to calculate quality metrics: {e}")
        return {
            "embedding_coverage": 0.0,
            "bm25_coverage": 0.0,
            "duplicate_chunks": 0,
            "empty_chunks": 0,
            "validation_passed": False,
            "overall_score": 0.0,
            "error": str(e),
        }


def calculate_chunk_statistics(chunks: List[Dict], logger=None) -> Dict[str, Any]:
    """Calculate detailed statistics for chunks"""
    try:
        if not chunks:
            return {}

        lengths = [len(chunk.get("text", "")) for chunk in chunks]

        statistics = {
            "avg_chunk_length": sum(lengths) / len(lengths),
            "min_chunk_length": min(lengths),
            "max_chunk_length": max(lengths),
            "articles_detected": 0,
            "annexes_detected": 0,
            "sections_detected": 0,
        }

        for chunk in chunks:
            meta = chunk.get("meta", {})
            if meta.get("article"):
                statistics["articles_detected"] += 1
            if meta.get("annex"):
                statistics["annexes_detected"] += 1
            if meta.get("section_type"):
                statistics["sections_detected"] += 1

        return statistics

    except Exception as e:
        if logger:
            logger.error("CHUNK_STATS", f"Failed to calculate chunk statistics: {e}")
        return {"error": str(e)}


def update_kb_metadata_enhanced(
    kb_manager,
    kb_name: str,
    embedding_model_name: str,
    embedding_model_path: str,
    embedding_dimension: int,
    total_documents: int,
    total_chunks: int,
    total_size_bytes: int,
    build_duration: float,
    docs: List[Dict],
    chunks: List[Dict],
    quality_metrics: Dict,
    statistics: Dict,
    logger=None,
) -> bool:
    """Update KB metadata with enhanced information"""
    _ = docs  # Reserved for future use
    try:
        success = kb_manager.update_kb_metadata(
            kb_name=kb_name,
            embedding_model_name=embedding_model_name,
            embedding_model_path=embedding_model_path,
            embedding_dimension=embedding_dimension,
            total_documents=total_documents,
            total_chunks=total_chunks,
            total_size_bytes=total_size_bytes,
            build_duration=build_duration,
        )

        if not success:
            return False

        _, _, _, _, _, _, kb_metadata_path = kb_manager._get_kb_paths(kb_name)

        if kb_metadata_path.exists():
            with open(kb_metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        else:
            return False

        metadata["statistics"] = statistics
        metadata["quality_metrics"] = quality_metrics

        # Role distribution analysis
        role_distribution = {}
        keyword_density = {}

        for chunk in chunks:
            role = chunk.get("meta", {}).get("role", "khac")
            role_distribution[role] = role_distribution.get(role, 0) + 1

            text_lower = chunk.get("text", "").lower()
            for keyword in ["giảng viên", "nghiên cứu", "chức danh", "tiêu chuẩn"]:
                if keyword in text_lower:
                    keyword_density[keyword] = keyword_density.get(
                        keyword, 0
                    ) + text_lower.count(keyword)

        metadata["search_optimization"] = {
            "role_distribution": role_distribution,
            "keyword_density": keyword_density,
        }

        if "version_history" not in metadata:
            metadata["version_history"] = []

        metadata["version_history"].append(
            {
                "version": "2.0",
                "created_at": datetime.now().isoformat(),
                "embedding_model": embedding_model_name,
                "chunks": total_chunks,
                "changes": "Enhanced metadata with quality metrics and statistics",
            }
        )

        with open(kb_metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        return True

    except Exception as e:
        if logger:
            logger.error(
                "ENHANCED_METADATA", f"Failed to update enhanced metadata: {e}"
            )
        return False
