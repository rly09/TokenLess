from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

Vector = Sequence[float]  # of length 1, so that a dot product is the cosine similarity


class EmbeddingProvider(Protocol):
    """A replaceable embedding model. Must not use the network."""

    @property
    def model_id(self) -> str:
        """Name, version and settings. Stored vectors are reused only for the same ID."""

    @property
    def dimensions(self) -> int: ...

    def embed_passages(self, texts: Sequence[str]) -> list[list[Vector]]:
        """One or more vectors for each text. Long texts get several; none is cut."""

    def embed_query(self, text: str) -> Vector: ...
