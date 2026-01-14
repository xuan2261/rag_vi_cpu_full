"""
Specialized pipelines for different query types.

Each pipeline is optimized for a specific intent:
- legal: Legal document queries with citation focus
- technical: Technical documentation queries
- comparison: Comparison queries between entities
- definition: Definition/concept queries
- general: Default fallback pipeline
"""

from .comparison_pipeline import comparison_pipeline
from .definition_pipeline import definition_pipeline
from .general_pipeline import general_pipeline
from .legal_pipeline import legal_pipeline
from .technical_pipeline import technical_pipeline

__all__ = [
    "general_pipeline",
    "legal_pipeline",
    "technical_pipeline",
    "comparison_pipeline",
    "definition_pipeline",
]
