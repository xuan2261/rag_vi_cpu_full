"""
Model Loading utilities cho hệ thống RAG tiếng Việt.

Normalize embedding model paths to avoid path duplication issues.
"""

from pathlib import Path


def normalize_embedding_model_path(model_path: str, embedding_models_dir: Path) -> str:
    """
    Normalize embedding model path to avoid duplication.

    Args:
        model_path: Raw model path from config or parameter
        embedding_models_dir: Base directory for embedding models

    Returns:
        Normalized path that can be used to load the model
    """
    if not model_path:
        return str(embedding_models_dir / "vietnamese-bi-encoder")

    model_path_obj = Path(model_path)

    # If it's an absolute path and exists, use it directly
    if model_path_obj.is_absolute() and model_path_obj.exists():
        return str(model_path_obj)

    # If it's a relative path that already contains the embedding models directory
    embedding_models_str = str(embedding_models_dir).replace("\\", "/")
    model_path_normalized = model_path.replace("\\", "/")

    if embedding_models_str in model_path_normalized:
        # Path already contains models/embedding/, use as-is
        return model_path
    else:
        # Path doesn't contain models/embedding/, prepend it
        return str(embedding_models_dir / model_path)
