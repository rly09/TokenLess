"""Orders texts of packs by a question. The engine ranks; this only prepares the texts."""

from __future__ import annotations

import re
from collections.abc import Sequence

from tokenless_core import RetrievalOptions
from tokenless_core.integration import BlockType, Bm25Retriever, Chunk, Query, Span, TermIndex

_LONG_WORD = re.compile(r"\S{200}")


class Ranker:
    def __init__(self, texts: Sequence[str]) -> None:
        chunks = [text_chunk(n, text) for n, text in enumerate(map(searchable, texts))]
        self._size = len(chunks)
        self._retriever = Bm25Retriever(chunks, TermIndex.build(chunks), RetrievalOptions())

    def best(self, question: str, limit: int | None = None) -> list[int]:
        """Numbers of the texts that match, best first."""
        query = Query.parse(searchable(question))
        found = self._retriever.retrieve(query, self._size if limit is None else limit)
        return [hit.chunk for hit in found.hits]


def text_chunk(number: int, text: str) -> Chunk:
    """A text without pages, as the engine takes it."""
    return Chunk(number, (), (Span(str(number), 1, BlockType.PARAGRAPH, 0, len(text), text),))


def searchable(text: str) -> str:
    """Very long words are split. A pack can come from anyone, and the time that the search needs
    for one word grows with the square of its length."""
    return _LONG_WORD.sub(r"\g<0> ", text)
