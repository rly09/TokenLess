"""Rank chunks by the similarity of their vectors to the question."""

from __future__ import annotations

import statistics
from collections.abc import Sequence

from tokenless_core.retrieval.base import Hit, Query, Ranking
from tokenless_core.retrieval.embeddings.base import EmbeddingProvider, Vector


class SemanticRetriever:
    """`vectors` holds one or more windows for each chunk. The best window counts."""

    method = "semantic"

    def __init__(self, vectors: Sequence[Sequence[Vector]], provider: EmbeddingProvider) -> None:
        self._vectors = vectors
        self._provider = provider

    def retrieve(self, query: Query, top_k: int) -> Ranking:
        if not self._vectors:
            return Ranking(self.method, ())
        question = self._provider.embed_query(query.text)
        scores = [max(_dot(question, window) for window in windows) for windows in self._vectors]
        # Unrelated text also has a clearly positive similarity, and how much depends on the
        # model. So relevance is measured from the middle of this document's scores.
        background = statistics.median(scores)
        spread = max(scores) - background
        ranked = sorted(range(len(scores)), key=lambda order: (-scores[order], order))[:top_k]
        return Ranking(
            self.method,
            tuple(
                Hit(
                    order,
                    scores[order],
                    max(0.0, (scores[order] - background) / spread) if spread > 0 else 1.0,
                    {"semantic": scores[order]},
                )
                for order in ranked
            ),
        )


def _dot(first: Vector, second: Vector) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))
