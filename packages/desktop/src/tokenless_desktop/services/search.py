"""Ranked passages with excerpts for the search view."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from tokenless_core.chunking import Chunk
from tokenless_core.chunking.sentences import sentence_starts
from tokenless_core.retrieval.analysis import query_terms, terms
from tokenless_desktop.errors import invalid
from tokenless_desktop.services.corpus import METHODS, CorpusRanker

MAX_QUESTION = 2000
_EXCERPT = 320
_WORD = re.compile(r"[^\W_]+(?:[-'’./,&][^\W_]+)*")
_RULE_ROW = re.compile(r"^\|(?:-\|)+$", re.MULTILINE)
_HEADING_MARK = re.compile(r"^#{1,6} ", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class Passage:
    document_id: str
    document_name: str
    pages: tuple[int, ...]
    heading: str
    excerpt: tuple[tuple[str, bool], ...]  # text, and whether it matches a word of the query
    relevance: float  # compared with the best result of this search; not a probability
    found_by: tuple[str, ...]
    spans: tuple[tuple[int, str], ...]


@dataclass(frozen=True, slots=True)
class SearchResult:
    method: str
    passages: tuple[Passage, ...]
    searched: int  # documents
    notes: tuple[str, ...]


class SearchService:
    def __init__(self, ranker: CorpusRanker, min_relevance: float) -> None:
        self._ranker = ranker
        self._min_relevance = min_relevance

    def search(
        self,
        query: str,
        document_ids: Sequence[str] | None = None,
        method: str = "auto",
        limit: int = 20,
    ) -> SearchResult:
        check_question(query)
        if method not in METHODS:
            raise invalid("The search method is not known.")
        ranked = self._ranker.rank(query, document_ids, method, limit)
        words = frozenset(query_terms(query))
        passages = []
        for hit in ranked.ranking.hits:
            if hit.relevance < self._min_relevance:
                continue
            chunk = ranked.corpus.chunks[hit.chunk]
            document = ranked.corpus.document(hit.chunk)
            passages.append(
                Passage(
                    document_id=document.id,
                    document_name=document.name,
                    pages=chunk.pages,
                    heading=heading(chunk),
                    excerpt=excerpt(chunk.text, words),
                    relevance=round(hit.relevance, 3),
                    found_by=tuple(name for name, score in hit.components.items() if score > 0),
                    spans=spans(chunk),
                )
            )
        return SearchResult(
            ranked.ranking.method, tuple(passages), len(ranked.corpus.documents), ranked.notes
        )


def check_question(text: str) -> None:
    if not text.strip():
        raise invalid("Type a question or some words first.")
    if len(text) > MAX_QUESTION:
        raise invalid(f"The question is longer than {MAX_QUESTION} characters.")


def heading(chunk: Chunk) -> str:
    return " › ".join(chunk.heading_path[-2:])


def spans(chunk: Chunk) -> tuple[tuple[int, str], ...]:
    """What to mark on the pages. Repeated table headers belong to another passage."""
    return tuple((span.page_number, span.text) for span in chunk.spans if not span.repeated)


def excerpt(text: str, words: frozenset[str]) -> tuple[tuple[str, bool], ...]:
    """The part with the most different words of the query, from the start of a sentence."""
    plain = _HEADING_MARK.sub("", _RULE_ROW.sub("", text)).replace("|", " ")
    plain = " ".join(plain.split())
    matches = [
        (match.start(), match.end(), found)
        for match in _WORD.finditer(plain)
        if (found := words.intersection(terms(match[0])))
    ]

    def value(start: int) -> int:
        inside = (found for at, end, found in matches if start <= at and end <= start + _EXCERPT)
        return len(frozenset[str]().union(*inside))

    starts = sentence_starts(plain) or [0]
    begin = max(starts, key=lambda start: (value(start), -start))
    if matches and not value(begin):  # inside a sentence that is longer than an excerpt
        begin = max(0, plain.rfind(" ", 0, max(0, matches[0][0] - _EXCERPT // 3)) + 1)
    end = len(plain)
    if end - begin > _EXCERPT:
        end = max(plain.rfind(" ", begin, begin + _EXCERPT), begin + 1)
    parts: list[tuple[str, bool]] = [("… ", False)] if begin else []
    at = begin
    for first, last, _ in matches:
        if first < at or last > end:
            continue
        if first > at:
            parts.append((plain[at:first], False))
        parts.append((plain[first:last], True))
        at = last
    parts.append((plain[at:end] + (" …" if end < len(plain) else ""), False))
    return tuple(part for part in parts if part[0])
