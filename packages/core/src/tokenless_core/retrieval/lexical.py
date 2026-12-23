"""BM25 (Robertson and Zaragoza, 2009) over the chunks of one document."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tokenless_core.chunking import Chunk
from tokenless_core.config import RetrievalOptions
from tokenless_core.retrieval.analysis import phrase_key, query_terms, terms
from tokenless_core.retrieval.base import Hit, Query, Ranking


@dataclass(frozen=True, slots=True)
class TermIndex:
    lengths: tuple[int, ...]  # terms per chunk
    postings: Mapping[str, Mapping[int, int]]  # term -> chunk -> count

    @classmethod
    def build(cls, chunks: Sequence[Chunk]) -> TermIndex:
        lengths = []
        postings: defaultdict[str, dict[int, int]] = defaultdict(dict)
        for chunk in chunks:
            counts = Counter(terms(chunk.search_text))
            lengths.append(counts.total())
            for term, count in counts.items():
                postings[term][chunk.order] = count
        return cls(tuple(lengths), dict(postings))

    def rarity(self, term: str) -> float:
        """Inverse document frequency; never negative, highest for a term that does not occur."""
        found = len(self.postings.get(term, ()))
        return math.log(1 + (len(self.lengths) - found + 0.5) / (found + 0.5))


class Bm25Retriever:
    method = "bm25"

    def __init__(
        self, chunks: Sequence[Chunk], index: TermIndex, options: RetrievalOptions | None = None
    ) -> None:
        self._chunks = chunks
        self._index = index
        self._options = options or RetrievalOptions()

    def retrieve(self, query: Query, top_k: int) -> Ranking:
        scores = self._scores(query_terms(query.text))
        bm25 = dict(scores)
        missing = []
        for phrase in query.phrases:
            key = phrase_key(phrase)
            matches = [c.order for c in self._chunks if key in phrase_key(c.search_text)]
            if not matches or not key.strip():
                missing.append(phrase)
                continue
            # A chunk with the exact phrase ranks above every chunk without it.
            lead = max(scores.values(), default=0.0) + 1.0
            for order in matches:
                scores[order] = scores.get(order, 0.0) + lead
        best = max(scores.values(), default=0.0)
        ranked = sorted(scores, key=lambda order: (-scores[order], order))[:top_k]
        hits = tuple(
            Hit(order, scores[order], scores[order] / best, {"bm25": bm25.get(order, 0.0)})
            for order in ranked
        )
        return Ranking(self.method, hits, tuple(missing))

    def _scores(self, words: Sequence[str]) -> dict[int, float]:
        k1, b = self._options.bm25_k1, self._options.bm25_b
        lengths = self._index.lengths
        average = sum(lengths) / len(lengths) if lengths else 1.0
        scores: defaultdict[int, float] = defaultdict(float)
        for word in words:
            rarity = self._index.rarity(word)
            for order, count in self._index.postings.get(word, {}).items():
                norm = k1 * (1 - b + b * lengths[order] / average)
                scores[order] += rarity * count * (k1 + 1) / (count + norm)
        return dict(scores)
