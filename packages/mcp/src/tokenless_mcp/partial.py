"""What to return when the best passage does not fit: its sentences that match the question best.

The core never cuts a passage, because a cut can lose a condition. A reply without any text did
not help a model either: it answered from short search extracts instead. Nor does a shorter, less
relevant passage, which the core takes if it fits. So this returns consecutive, complete sentences,
marks each cut and has the status `budget_insufficient`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import replace

from tokenless_core import ContextResult, DocumentIndex
from tokenless_core.chunking import Chunk, Span
from tokenless_core.chunking.sentences import sentence_starts
from tokenless_core.models import BlockType
from tokenless_core.retrieval.analysis import query_terms, terms
from tokenless_core.selection import (
    Omission,
    Status,
    TokenBudget,
    render_context,
    render_prompt,
)

STATUS_ROOM = 250  # tokens for the lines around the excerpts, when a budget is suggested

_GAP = "[...]"
_ANY_BUDGET = 99_999  # as long as the longest number that a reply can suggest

Unit = tuple[Span, ...]


def term_weights(index: DocumentIndex, question: str) -> dict[str, float]:
    """A word that is rare in the document says more about where the answer is."""
    return {term: index.terms.rarity(term) for term in query_terms(question)}


def score(text: str, weights: Mapping[str, float]) -> float:
    # The exact sum does not depend on the order of the set, which differs between processes.
    return math.fsum(weights[term] for term in weights.keys() & set(terms(text)))


def with_best_part(
    result: ContextResult,
    index: DocumentIndex,
    question: str,
    best_chunk: int,
    count: Callable[[str], int],
    reply_tokens: Callable[[ContextResult], int],
    limit: int,
) -> ContextResult | None:
    """The result with the best passage, or with its best part. None: keep the result as it is."""
    chunk = index.chunks[best_chunk]
    units = _units(chunk)
    # That warning is about text that is replaced here. The reply names missing words anyway.
    warnings = tuple(w for w in result.warnings if w.code != "LOW_RETRIEVAL_CONFIDENCE")

    whole = _with_units(result, index, question, count, chunk, units, 0, len(units))
    whole = _as_passage(replace(whole, warnings=warnings), index, best_chunk)
    if reply_tokens(whole) <= limit:  # the core plans for a longer reply with several passages
        return whole

    # Counted on the real reply with its longest status line, so that asking again with this budget
    # returns the passage.
    hinted = replace(whole.selection, status=Status.PARTIAL, budget_needed=_ANY_BUDGET)
    whole_tokens = reply_tokens(replace(whole, status=Status.PARTIAL, selection=hinted))
    needed = TokenBudget(1, overhead_tokens=0).needed(whole_tokens, result.count_type)
    selection = replace(
        result.selection,
        status=Status.BUDGET_INSUFFICIENT,
        chunks=(),
        budget_needed=needed - STATUS_ROOM,
        whole_document=False,
    )
    insufficient = replace(
        result, status=Status.BUDGET_INSUFFICIENT, selection=selection, warnings=warnings
    )
    weights = term_weights(index, question)

    def part(start: int, end: int) -> ContextResult | None:
        if end - start == len(units):
            return None  # the whole passage, which does not fit with its own status line
        found = _with_units(insufficient, index, question, count, chunk, units, start, end)
        return found if reply_tokens(found) <= limit else None

    best: tuple[float, ContextResult] | None = None
    end = 0
    for start in range(len(units)):
        candidate = part(start, end) if end > start else None
        if candidate is None:
            end = start
        while end < len(units) and (longer := part(start, end + 1)):
            candidate, end = longer, end + 1
        if candidate is None:
            continue
        found = score(candidate.context, weights)
        # Of equal parts, the last one has the match first and then what follows it.
        if found and (best is None or found >= best[0]):
            best = found, candidate
        if end == len(units):
            break  # the rest is contained in this part
    if best:
        return best[1]
    return insufficient if result.status is Status.BUDGET_INSUFFICIENT else None


def _as_passage(result: ContextResult, index: DocumentIndex, best_chunk: int) -> ContextResult:
    """The status of a reply with the complete best passage and nothing else."""
    others = [item for item in result.selection.omissions if item.chunk != best_chunk]
    known = {item.chunk for item in others}
    others.extend(
        Omission(order, index.chunks[order].pages, 0.0, "budget")
        for order in result.selection.chunks
        if order not in known and order != best_chunk
    )
    status = Status.PARTIAL if others else Status.OK
    # After BUDGET_INSUFFICIENT, the budget of the core is for the best passage, not for the rest.
    needed = result.selection.budget_needed if result.status is Status.PARTIAL else None
    selection = replace(
        result.selection,
        status=status,
        chunks=(best_chunk,),
        omissions=tuple(others),
        budget_needed=needed,
        whole_document=False,
    )
    return replace(result, status=status, selection=selection)


def _units(chunk: Chunk) -> list[Unit]:
    """Pieces that are never cut: sentences, and whole tables, lists and code. A repeated part,
    such as the header of a divided table, stays with what follows it.
    """
    units: list[Unit] = []
    waiting: Unit = ()
    for span in chunk.spans:
        if span.repeated:
            waiting += (span,)
        elif span.kind is BlockType.PARAGRAPH:
            starts = sentence_starts(span.text)
            ends = [*starts[1:], len(span.text)]
            for start, end in zip(starts, ends, strict=True):
                piece = span._replace(
                    start=span.start + start, end=span.start + end, text=span.text[start:end]
                )
                units.append((*waiting, piece))
                waiting = ()
        else:
            units.append((*waiting, span))
            waiting = ()
    return units


def _with_units(
    result: ContextResult,
    index: DocumentIndex,
    question: str,
    count: Callable[[str], int],
    chunk: Chunk,
    units: list[Unit],
    start: int,
    end: int,
) -> ContextResult:
    spans = tuple(span for unit in units[start:end] for span in unit)
    # The footnotes of the passage stay: they can limit what the text says.
    rendered = render_context([replace(chunk, spans=spans)])
    before = f"{_GAP}\n" if start else ""
    after = f"\n{_GAP}" if end < len(units) else ""
    rendered = replace(rendered, text=f"{before}{rendered.text.rstrip()}{after}")
    prompt = render_prompt(rendered.text, question, index.content_hash)
    present = set(terms(rendered.text))
    selection = replace(
        result.selection,
        rendered=rendered,
        prompt=prompt,
        prompt_tokens=count(prompt),
        missing_terms=tuple(term for term in query_terms(question) if term not in present),
    )
    return replace(
        result,
        selection=selection,
        context_tokens=count(rendered.text),
        prompt_tokens=selection.prompt_tokens,
    )
