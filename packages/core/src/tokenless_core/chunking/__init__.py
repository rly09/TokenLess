"""Divide an optimized document into chunks that keep structure and provenance."""

from tokenless_core.chunking.chunker import CHUNKER_VERSION, chunk_document
from tokenless_core.chunking.models import Chunk, Span

__all__ = ["CHUNKER_VERSION", "Chunk", "Span", "chunk_document"]
