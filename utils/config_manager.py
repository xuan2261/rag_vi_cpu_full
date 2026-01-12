"""
=============================================================================
                    CONFIGURATION MANAGER
                    HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Centralized configuration management for RAG system.
Handles environment variables, default values, and type-safe parsing.
"""

import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# =============================================================================
#                    DIRECTORY STRUCTURE
# =============================================================================

# Root directory of the project
ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")

# Main directories
DATA_DIR = ROOT / "data"  # Documents storage
INDEX_DIR = ROOT / "index"  # FAISS indexes and BM25
STATIC_DIR = ROOT / "static"  # Web interface
MODELS_DIR = ROOT / "models"  # Model storage

# Model subdirectories
LLM_MODELS_DIR = MODELS_DIR / "model"  # GGUF LLM models
EMBEDDING_MODELS_DIR = MODELS_DIR / "embedding"  # SentenceTransformer models

# Create directories if not exist
LLM_MODELS_DIR.mkdir(parents=True, exist_ok=True)
EMBEDDING_MODELS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
INDEX_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
#                    SAFE ENVIRONMENT VARIABLE PARSERS
# =============================================================================

def safe_int_from_env(env_var: str, default_value: int) -> int:
    """
    Safely parse integer from environment variable

    Handles comments (#) and whitespace in .env files

    Args:
        env_var: Environment variable name
        default_value: Default value if parsing fails

    Returns:
        Parsed integer or default value
    """
    try:
        value = os.environ.get(env_var, str(default_value))
        # Remove comments and whitespace
        value = value.split("#")[0].strip()
        return int(value)
    except (ValueError, TypeError):
        return default_value


def safe_float_from_env(env_var: str, default_value: float) -> float:
    """
    Safely parse float from environment variable

    Args:
        env_var: Environment variable name
        default_value: Default value if parsing fails

    Returns:
        Parsed float or default value
    """
    try:
        value = os.environ.get(env_var, str(default_value))
        # Remove comments and whitespace
        value = value.split("#")[0].strip()
        return float(value)
    except (ValueError, TypeError):
        return default_value


def safe_bool_from_env(env_var: str, default_value: bool) -> bool:
    """
    Safely parse boolean from environment variable

    Accepts: "1"/"0", "true"/"false", "yes"/"no"

    Args:
        env_var: Environment variable name
        default_value: Default value if parsing fails

    Returns:
        Parsed boolean or default value
    """
    try:
        value = os.environ.get(env_var, "1" if default_value else "0")
        value = value.split("#")[0].strip().lower()
        return value in ("1", "true", "yes")
    except:
        return default_value


def safe_str_from_env(env_var: str, default_value: str) -> str:
    """
    Safely parse string from environment variable

    Args:
        env_var: Environment variable name
        default_value: Default value if not found

    Returns:
        String value or default
    """
    value = os.environ.get(env_var, default_value)
    # Remove comments
    return value.split("#")[0].strip()


# =============================================================================
#                    MODEL CONFIGURATION
# =============================================================================


class ModelConfig:
    """Model paths and settings"""

    # LLM Model
    GGUF_PATH = safe_str_from_env(
        "GGUF_PATH", str(LLM_MODELS_DIR / "qwen2.5-3b-instruct.Q4_K_M.gguf")
    )

    # Embedding Model
    EMB_MODEL_NAME = safe_str_from_env(
        "EMB_MODEL", str(EMBEDDING_MODELS_DIR / "vietnamese-bi-encoder")
    )

    # Reranker Model
    RERANKER_PATH = safe_str_from_env(
        "RERANKER_PATH", str(MODELS_DIR / "bge-reranker-v2-m3")
    )

    # LLM Runtime Settings
    CTX_LEN = safe_int_from_env("CTX_LEN", 16384)  # Context window
    N_GPU_LAYERS = safe_int_from_env("N_GPU_LAYERS", 0)  # 0 = CPU only
    N_THREADS = safe_int_from_env("N_THREADS", os.cpu_count() or 4)
    N_BATCH = safe_int_from_env("N_BATCH", 256)  # Batch size for prompt processing


# =============================================================================
#                    SERVER CONFIGURATION
# =============================================================================


class ServerConfig:
    """FastAPI server settings"""

    HOST = safe_str_from_env("HOST", "0.0.0.0")
    PORT = safe_int_from_env("PORT", 8000)

    # CORS settings
    CORS_ORIGINS = safe_str_from_env("CORS_ORIGINS", "*").split(",")


# =============================================================================
#                    RETRIEVAL CONFIGURATION
# =============================================================================


class RetrievalConfig:
    """Hybrid search and retrieval settings

    Optimized for Vietnamese legal documents
    """

    # Hybrid search weights (optimized for Vietnamese legal docs)
    HYBRID_ALPHA = safe_float_from_env("HYBRID_ALPHA", 0.75)  # was 0.9, better BM25 balance
    BM25_BOOST = safe_float_from_env("BM25_BOOST", 1.0)  # was 0.7, full keyword matching
    HYBRID_POOL = safe_int_from_env("HYBRID_POOL", 40)  # was 60, reduced for efficiency

    # Chunking
    CHUNK_SIZE = safe_int_from_env("CHUNK_SIZE", 1200)  # Characters per chunk
    CHUNK_OVERLAP = safe_int_from_env("CHUNK_OVERLAP", 200)  # Overlap between chunks

    # Retrieval limits
    TOP_K_DEFAULT = safe_int_from_env("TOP_K", 5)  # Default number of results
    MAX_CONTEXT_TOKENS = safe_int_from_env("MAX_CONTEXT_TOKENS", 6144)  # was 12000, 50% reduction

    # Reranking
    MIN_RERANK_SCORE = safe_float_from_env("MIN_RERANK_SCORE", 0.15)  # 15% threshold


# =============================================================================
#                    GENERATION CONFIGURATION
# =============================================================================


class GenerationConfig:
    """LLM generation settings"""

    TEMPERATURE = safe_float_from_env("TEMPERATURE", 0.1)  # Low for factual
    MAX_TOKENS = safe_int_from_env("MAX_TOKENS", 1200)
    TOP_P = safe_float_from_env("TOP_P", 0.9)
    REPEAT_PENALTY = safe_float_from_env("REPEAT_PENALTY", 1.05)

    # Prompt compliance
    MAX_WORDS = safe_int_from_env("MAX_RESPONSE_WORDS", 200)  # Word limit


# =============================================================================
#                    SYSTEM CONFIGURATION
# =============================================================================


class SystemConfig:
    """System-level settings"""

    # Modes
    STRICT_MODE = safe_bool_from_env("STRICT_MODE", False)
    DEBUG_MODE = safe_bool_from_env("DEBUG_MODE", False)

    # Caching
    ENABLE_CACHE = safe_bool_from_env("ENABLE_CACHE", True)
    CACHE_SIZE = safe_int_from_env("CACHE_SIZE", 1000)

    # Logging
    LOG_LEVEL = safe_str_from_env("LOG_LEVEL", "INFO")


# =============================================================================
#                    CONFIGURATION REGISTRY
# =============================================================================


class Config:
    """
    Centralized configuration access

    Usage:
        from utils.config_manager import Config

        # Access model settings
        llm_path = Config.Model.GGUF_PATH

        # Access retrieval settings
        alpha = Config.Retrieval.HYBRID_ALPHA
    """

    Model = ModelConfig
    Server = ServerConfig
    Retrieval = RetrievalConfig
    Generation = GenerationConfig
    System = SystemConfig

    # Directories (class-level for easy access)
    ROOT_DIR = ROOT
    DATA_DIR = DATA_DIR
    INDEX_DIR = INDEX_DIR
    STATIC_DIR = STATIC_DIR
    MODELS_DIR = MODELS_DIR
    LLM_MODELS_DIR = LLM_MODELS_DIR
    EMBEDDING_MODELS_DIR = EMBEDDING_MODELS_DIR

    @classmethod
    def get_all_settings(cls) -> dict:
        """
        Get all configuration as dictionary

        Returns:
            Dictionary of all settings organized by category
        """
        return {
            "model": {
                "gguf_path": cls.Model.GGUF_PATH,
                "embedding_model": cls.Model.EMB_MODEL_NAME,
                "reranker_path": cls.Model.RERANKER_PATH,
                "ctx_len": cls.Model.CTX_LEN,
                "n_gpu_layers": cls.Model.N_GPU_LAYERS,
                "n_threads": cls.Model.N_THREADS,
            },
            "server": {
                "host": cls.Server.HOST,
                "port": cls.Server.PORT,
            },
            "retrieval": {
                "hybrid_alpha": cls.Retrieval.HYBRID_ALPHA,
                "bm25_boost": cls.Retrieval.BM25_BOOST,
                "hybrid_pool": cls.Retrieval.HYBRID_POOL,
                "top_k": cls.Retrieval.TOP_K_DEFAULT,
            },
            "generation": {
                "temperature": cls.Generation.TEMPERATURE,
                "max_tokens": cls.Generation.MAX_TOKENS,
            },
            "system": {
                "strict_mode": cls.System.STRICT_MODE,
                "debug_mode": cls.System.DEBUG_MODE,
            },
        }

    @classmethod
    def print_config(cls):
        """Print current configuration to console"""
        import json

        print("=" * 80)
        print("CURRENT CONFIGURATION")
        print("=" * 80)
        print(json.dumps(cls.get_all_settings(), indent=2, ensure_ascii=False))
        print("=" * 80)


# =============================================================================
#                    HELPER FUNCTIONS
# =============================================================================


def get_config() -> Config:
    """
    Get configuration instance

    Returns:
        Config class with all settings
    """
    return Config


def reload_config():
    """
    Reload configuration from environment

    Useful for runtime config changes
    """
    load_dotenv(ROOT / ".env", override=True)

    # Force reload all config classes
    # (In practice, this requires re-importing the module)
    import importlib
    import sys

    if "utils.config_manager" in sys.modules:
        importlib.reload(sys.modules["utils.config_manager"])


# =============================================================================
#                    VALIDATION
# =============================================================================


def validate_config() -> tuple[bool, list[str]]:
    """
    Validate configuration settings

    Returns:
        (is_valid, error_messages) tuple
    """
    errors = []

    # Check model paths exist
    if not Path(Config.Model.GGUF_PATH).exists():
        errors.append(f"LLM model not found: {Config.Model.GGUF_PATH}")

    if not Path(Config.Model.EMB_MODEL_NAME).exists():
        errors.append(f"Embedding model not found: {Config.Model.EMB_MODEL_NAME}")

    # Check value ranges
    if not (0.0 <= Config.Retrieval.HYBRID_ALPHA <= 1.0):
        errors.append(
            f"HYBRID_ALPHA must be between 0 and 1, got {Config.Retrieval.HYBRID_ALPHA}"
        )
        errors.append(f"HYBRID_ALPHA must be between 0 and 1, got {Config.Retrieval.HYBRID_ALPHA}")

    if Config.Model.CTX_LEN < 1024:
        errors.append(f"CTX_LEN too small: {Config.Model.CTX_LEN} (minimum 1024)")

    is_valid = len(errors) == 0
    return is_valid, errors
