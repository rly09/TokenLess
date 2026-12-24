"""Join rankings by reciprocal rank (Cormack, Clarke and Buettcher, 2009)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from tokenless_core.retrieval.base import Hit, Query, Ranking, Retriever

_DEPTH = 50  # hits taken from each ranking


class HybridRetriever:
    method = "hybrid"

    def __init__(self, parts: Sequence[tuple[Retriever, float]], rrf_k: int = 60) -> None:
        self._parts = parts
        self._rrf_k = rrf_k

    def retrieve(self, query: Query, top_k: int) -> Ranking:
        scores: defaultdict[int, float] = defaultdict(float)
        relevance: defaultdict[int, float] = defaultdict(float)
        components: defaultdict[int, dict[str, float]] = defaultdict(dict)
        missing: tuple[str, ...] = ()
        for retriever, weight in self._parts:
            ranking = retriever.retrieve(query, max(top_k, _DEPTH))
            missing = missing or ranking.missing_phrases
            for rank, hit in enumerate(ranking.hits, 1):
                scores[hit.chunk] += weight / (self._rrf_k + rank)
                # Fused scores depend on ranks only, so they cannot tell a good hit from a poor
                # one. The better of the two relevances can.
                relevance[hit.chunk] = max(relevance[hit.chunk], hit.relevance)
                components[hit.chunk].update(hit.components)
        ranked = sorted(scores, key=lambda order: (-scores[order], order))[:top_k]
        hits = tuple(Hit(o, scores[o], relevance[o], components[o]) for o in ranked)
        return Ranking(self.method, hits, missing)
