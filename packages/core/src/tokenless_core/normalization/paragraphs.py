"""Rejoin paragraphs that a column break, a figure or a footnote cuts in two.

Two pieces are joined only if the first stops in mid-sentence and the second goes on in the same
font. Nothing is joined across pages, headings, tables, equations or list items.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from tokenless_core.models import SourceBlock
from tokenless_core.normalization.geometry import enclosing
from tokenless_core.normalization.reading_order import is_prose, is_table

_ITEM = re.compile(r"(?:[•◦‣▪■●○→]|[-\u2013*]\s|\(?\w{1,3}[.)]\s)")
_FINAL = re.compile(r"[.!?:;][\"'\u201d\u2019)\]]*(?:\d{1,3})?$")
_SENTENCE_START = re.compile(
    r"(?:The|This|These|Those|That|There|A|An|In|On|At|By|For|From|With|Under|To|As|If|When|While"
    r"|It|Its|We|Our|You|Your|He|She|They|Their|However|Because|Since|After|Before|During)\b"
)
_FULL = 0.93  # the last line reaches this share of the width of its column


def join_interrupted(
    pieces: Sequence[SourceBlock], aside: frozenset[str], is_body: Callable[[SourceBlock], bool]
) -> list[SourceBlock]:
    """`aside` names pieces that stand beside the text: captions, labels in figures, and notes.

    The joined paragraph takes the place of its first part, so what stood between follows it.
    """
    result: list[SourceBlock] = []
    last: int | None = None  # index in `result` of the latest piece of text
    for piece in pieces:
        if piece.id in aside:
            result.append(piece)
            continue
        if last is not None and is_body(piece) and is_body(result[last]):
            first = result[last]
            interrupted = last != len(result) - 1
            if _goes_on(first, piece, interrupted=interrupted):
                lines = first.lines + piece.lines
                result[last] = SourceBlock(first.id, first.page_number, enclosing(lines), lines)
                continue
        result.append(piece)
        last = len(result) - 1
    return result


def _goes_on(first: SourceBlock, second: SourceBlock, *, interrupted: bool) -> bool:
    last, following = first.lines[-1], second.lines[0]
    new_column = following.bbox.y1 < last.bbox.y0
    if not (interrupted or new_column) or not (last.horizontal and following.horizontal):
        return False
    if is_table(first) or is_table(second):
        return False
    if abs(last.font_size - following.font_size) > 0.02 * last.font_size:
        return False
    if last.bold != following.bold or last.monospace or following.monospace:
        return False
    text, start = last.text.rstrip(), following.text.lstrip()
    if _FINAL.search(text) or _ITEM.match(start) or not _ends_in_prose(first):
        return False
    if start[:1].islower():
        return is_prose(following) or text.endswith("-") or len(second.lines) == 1
    # A capital or a digit proves little, so here everything else must fit: a new column, a full
    # line before it, and no word that usually begins a sentence.
    return (
        new_column
        and start[:1].isalnum()
        and not text[-1:].isdigit()
        and not _SENTENCE_START.match(start)
        and _is_full(first)
    )


def _ends_in_prose(piece: SourceBlock) -> bool:
    """The last line of a paragraph can be a single word, so the one above it counts too."""
    return any(is_prose(line) for line in piece.lines[-2:])


def _is_full(piece: SourceBlock) -> bool:
    last = piece.lines[-1].bbox
    column = [
        line.bbox for line in piece.lines if line.bbox.x0 < last.x1 and line.bbox.x1 > last.x0
    ]
    if len(column) < 2:
        return False
    left, right = min(box.x0 for box in column), max(box.x1 for box in column)
    return last.x1 - left >= _FULL * (right - left)
