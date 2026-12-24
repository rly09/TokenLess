from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

_QUOTED = re.compile(r'"([^"]+)"|“([^”]+)”')


@dataclass(frozen=True, slots=True)
class Query:
    text: str  # as the user typed it
    phrases: tuple[str, ...]  # parts in quotation marks, which must match exactly

    @classmethod
    def parse(cls, text: str) -> Query:
        found = (first or second for first, second in _QUOTED.findall(text))
        return cls(text, tuple(phrase.strip() for phrase in found if phrase.strip()))


@dataclass(frozen=True, slots=True)
class Hit:
    chunk: int  # `Chunk.order`
    score: float  # comparable only within one ranking
    relevance: float  # 0 to 1, relative to the best hit; not a probability
    components: Mapping[str, float] = field(default_factory=dict)  # scores by method


@dataclass(frozen=True, slots=True)
class Ranking:
    method: str
    hits: tuple[Hit, ...]  # best first; equal scores in document order
    missing_phrases: tuple[str, ...] = ()


class Retriever(Protocol):
    def retrieve(self, query: Query, top_k: int) -> Ranking: ...
