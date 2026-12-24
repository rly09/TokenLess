"""Choose chunks by relevance. Text is left out whole and reported, never cut."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from tokenless_core.chunking import Chunk
from tokenless_core.config import SelectionOptions
from tokenless_core.retrieval import Hit, Query, Ranking, TermIndex
from tokenless_core.retrieval.analysis import query_terms
from tokenless_core.selection.budget import TokenBudget
from tokenless_core.selection.render import Rendered, render_context, render_prompt
from tokenless_core.tokenizers import TokenCounter


class Status(StrEnum):
    OK = "ok"
    # Chunks above `min_relevance` were left out. This is common, and the answer may still be there:
    # see `Omission.outranks_selected` and `Selection.coverage`.
    PARTIAL = "partial"
    BUDGET_INSUFFICIENT = "budget_insufficient"  # not even the best chunk fits
    NO_MATCH = "no_match"


@dataclass(frozen=True, slots=True)
class Omission:
    """A chunk that is relevant enough, but is not in the context."""

    chunk: int
    pages: tuple[int, ...]
    relevance: float
    reason: str  # "budget" or "max_chunks"
    outranks_selected: bool = False  # a less relevant chunk is in the context, because it fitted


@dataclass(frozen=True, slots=True)
class Selection:
    status: Status
    chunks: tuple[int, ...]  # in document order
    rendered: Rendered
    prompt: str  # empty if there is no context
    prompt_tokens: int
    omissions: tuple[Omission, ...]
    budget_needed: int | None  # for everything relevant, or for the best chunk if none fits
    coverage: float  # share of the question's terms in the context, weighted by rarity
    whole_document: bool = False
    missing_terms: tuple[str, ...] = ()  # index terms of the question that the context lacks


class _Fitter:
    """Counts complete prompts, so that no formatting is missed."""

    def __init__(
        self, question: str, content_hash: str, counter: TokenCounter, budget: TokenBudget
    ) -> None:
        self._question = question
        self._hash = content_hash
        self._counter = counter
        self._budget = budget
        self._limit = budget.available(counter.count_type)

    def prompt(self, rendered: Rendered) -> str:
        return render_prompt(rendered.text, self._question, self._hash)

    def tokens(self, chunks: Sequence[Chunk]) -> int:
        return self._counter.count(self.prompt(render_context(chunks)))

    def fits(self, chunks: Sequence[Chunk]) -> bool:
        return self.tokens(chunks) <= self._limit

    def budget_for(self, chunks: Sequence[Chunk]) -> int:
        return self._budget.needed(self.tokens(chunks), self._counter.count_type)


def select_context(
    chunks: Sequence[Chunk],
    terms: TermIndex,
    ranking: Ranking,
    query: Query,
    content_hash: str,
    counter: TokenCounter,
    budget: TokenBudget,
    options: SelectionOptions | None = None,
) -> Selection:
    active = options or SelectionOptions()
    fitter = _Fitter(query.text, content_hash, counter, budget)
    relevant = [hit for hit in ranking.hits if hit.relevance >= active.min_relevance]
    if not relevant:
        return _without_context(Status.NO_MATCH, (), None)

    selected: list[Chunk] = []
    omissions: list[Omission] = []
    last_selected = 0
    for rank, hit in enumerate(relevant):
        chunk = chunks[hit.chunk]
        if len(selected) >= active.max_chunks:
            omissions.append(_omission(chunk, hit, "max_chunks"))
        elif fitter.fits([*selected, chunk]):
            selected.append(chunk)
            last_selected = rank
        else:
            omissions.append(_omission(chunk, hit, "budget"))
    outranking = {hit.chunk for hit in relevant[:last_selected]}
    omissions = [replace(o, outranks_selected=o.chunk in outranking) for o in omissions]
    if not selected:
        needed = fitter.budget_for([chunks[relevant[0].chunk]])
        return _without_context(Status.BUDGET_INSUFFICIENT, tuple(omissions), needed)

    wanted = [chunks[hit.chunk] for hit in relevant]
    needed_for_all = fitter.budget_for(wanted) if omissions else None
    _add_neighbors(selected, chunks, fitter, active)
    coverage = _coverage(terms, query, selected)
    whole = coverage < active.min_confidence and fitter.fits(chunks)
    if whole:
        selected, omissions, needed_for_all = list(chunks), [], None
        coverage = _coverage(terms, query, selected)
    present = {chunk.order for chunk in selected}
    omissions = [item for item in omissions if item.chunk not in present]
    rendered = render_context(selected)
    prompt = fitter.prompt(rendered)
    return Selection(
        status=Status.PARTIAL if omissions else Status.OK,
        chunks=tuple(sorted(present)),
        rendered=rendered,
        prompt=prompt,
        prompt_tokens=counter.count(prompt),
        omissions=tuple(omissions),
        budget_needed=needed_for_all if omissions else None,
        coverage=coverage,
        whole_document=whole,
        missing_terms=_missing_terms(terms, query, selected),
    )


def _add_neighbors(
    selected: list[Chunk], chunks: Sequence[Chunk], fitter: _Fitter, options: SelectionOptions
) -> None:
    """Add the text around the best hits, within their section, while it fits."""
    present = {chunk.order for chunk in selected}
    for center in selected[: options.expand_hits]:
        for distance in range(1, options.neighbors + 1):
            for order in (center.order + distance, center.order - distance):
                if order in present or not 0 <= order < len(chunks):
                    continue
                neighbor = chunks[order]
                if neighbor.heading_path != center.heading_path:
                    continue
                if fitter.fits([*selected, neighbor]):
                    selected.append(neighbor)
                    present.add(order)


def _coverage(terms: TermIndex, query: Query, selected: Sequence[Chunk]) -> float:
    present = {chunk.order for chunk in selected}
    weights = {term: terms.rarity(term) for term in query_terms(query.text)}
    total = sum(weights.values())
    found = sum(
        weight for term, weight in weights.items() if present & terms.postings.get(term, {}).keys()
    )
    return found / total if total else 0.0


def _missing_terms(terms: TermIndex, query: Query, selected: Sequence[Chunk]) -> tuple[str, ...]:
    present = {chunk.order for chunk in selected}
    return tuple(
        term
        for term in dict.fromkeys(query_terms(query.text))
        if not present & terms.postings.get(term, {}).keys()
    )


def _omission(chunk: Chunk, hit: Hit, reason: str) -> Omission:
    return Omission(chunk.order, chunk.pages, hit.relevance, reason)


def _without_context(
    status: Status, omissions: tuple[Omission, ...], needed: int | None
) -> Selection:
    return Selection(status, (), Rendered("", (), ()), "", 0, omissions, needed, 0.0)
