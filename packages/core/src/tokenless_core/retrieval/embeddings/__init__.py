"""Interchangeable local embedding models. Importing this package does not load numpy."""

from tokenless_core.retrieval.embeddings.base import EmbeddingProvider, Vector
from tokenless_core.retrieval.embeddings.models import MODELS, ModelSpec, load_embedding_model

__all__ = ["MODELS", "EmbeddingProvider", "ModelSpec", "Vector", "load_embedding_model"]
