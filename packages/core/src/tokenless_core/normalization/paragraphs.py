"""Divide paragraphs that the parser left together, and rejoin those that were cut in two.

The parser starts a new block at a clear indent or gap. Many journals indent by one em or less, so
smaller indents are examined here, where more evidence is at hand: the sentence before has ended,
the indented line is full, and the next line returns to the margin.

A column break, a figure or a footnote cuts a paragraph in two. Two pieces are joined only if the
first stops in mid-sentence and the second goes on in the same font. Nothing is joined across pages,
headings, tables, equations or list items.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from tokenless_core.models import Line, SourceBlock
from tokenless_core.normalization.geometry import enclosing, visual_rows
from tokenless_core.normalization.reading_order import is_prose, is_table

_ITEM = re.compile(r"(?:[•◦‣▪■●○→]|[-\u2013*]\s|\(?\w{1,3}[.)]\s)")
_FINAL = re.compile(r"[.!?:;][\"'\u201d\u2019)\]]*(?:\d{1,3})?$")
_SENTENCE_START = re.compile(
    r"(?:The|This|These|Those|That|There|A|An|In|On|At|By|For|From|With|Under|To|As|If|When|While"
    r"|It|Its|We|Our|You|Your|He|She|They|Their|However|Because|Since|After|Before|During)\b"
)
_PARAGRAPH_END = re.compile(r"[.!?:][\"'\u201d\u2019)\]]*(?:\d{1,3})?$")
_MIN_INDENT = 0.5  # em: smaller differences are inaccurate positions
_MAX_INDENT = 3.0
_AT_MARGIN = 0.3  # em
_MIN_AT_MARGIN = 0.6  # share of lines; in a list with hanging indents, about half are indented
_HEADING_SIZE = 1.05  # of the size of the text below
_MAX_HEADING_ROWS = 3
_MAX_DIVIDED_ROWS = 0.2  # share; wide spaces can divide a few lines of justified text
_FULL = 0.93  # the last line reaches this share of the width of its column


def split_paragraphs(pieces: Sequence[SourceBlock]) -> list[SourceBlock]:
    """Divide pieces before indented first lines, and below headings in larger bold type."""
    return [part for piece in pieces for part in _split(piece)]


def _split(piece: SourceBlock) -> list[SourceBlock]:
    if piece.table is not None or len(piece.lines) < 2:
        return [piece]
    if not all(line.horizontal and not line.monospace for line in piece.lines):
        return [piece]
    rows = visual_rows(piece.lines)
    if sum(len(row) > 1 for row in rows) > _MAX_DIVIDED_ROWS * len(rows) and is_table(piece):
        return [piece]
    starts = _first_rows(rows)
    if not starts:
        return [piece]
    parts = []
    for number, (start, end) in enumerate(zip([0, *starts], [*starts, None], strict=True)):
        members = {line.id for row in rows[start:end] for line in row}
        lines = tuple(line for line in piece.lines if line.id in members)
        name = f"{piece.id}q{number}" if number else piece.id
        parts.append(SourceBlock(name, piece.page_number, enclosing(lines), lines))
    return parts


def _first_rows(rows: Sequence[Sequence[Line]]) -> list[int]:
    """Numbers of the rows at which a new paragraph starts, without the first."""
    heading = _heading_rows(rows)
    text = rows[heading:]
    starts = [heading] if heading else []
    left = _margin([row[0] for row in text])
    if left is None:
        return starts
    right = max(row[-1].bbox.x1 for row in text)
    for index in range(1, len(text)):
        first, following = text[index], text[index + 1] if index + 1 < len(text) else None
        if (
            _PARAGRAPH_END.search(text[index - 1][-1].text.rstrip())
            and _is_indented(first[0], left)
            and not first[0].text.lstrip()[:1].islower()
            and is_prose(max(first, key=lambda line: len(line.text)))
            and (following is None or _is_at(following[0], left))
            and _is_filled(first[-1], following[0] if following else None, left, right)
        ):
            starts.append(heading + index)
    return starts


def _is_filled(line: Line, following: Line | None, left: float, right: float) -> bool:
    """The line is nearly full, or the next word would not have fitted."""
    if line.bbox.x1 - left >= _FULL * (right - left):
        return True
    if following is None:
        return False
    character = (following.bbox.x1 - following.bbox.x0) / max(len(following.text), 1)
    word = following.text.split(" ", 1)[0]
    return line.bbox.x1 + character * (len(word) + 1) >= right - character


def _heading_rows(rows: Sequence[Sequence[Line]]) -> int:
    """How many rows at the top are a heading: bold, and larger than the text below."""
    count = 0
    while count < len(rows) and all(line.bold for line in rows[count]):
        count += 1
    if not 0 < count <= _MAX_HEADING_ROWS or count == len(rows):
        return 0
    if rows[count][0].text.lstrip()[:1].islower():
        return 0  # a large number and its label, or a title that goes on
    size = min(line.font_size for row in rows[:count] for line in row)
    below = max(line.font_size for line in rows[count])
    return count if size >= _HEADING_SIZE * below else 0


def _margin(firsts: Sequence[Line]) -> float | None:
    """Where most rows begin, if there is such a place and no row begins further left."""
    left = min(line.bbox.x0 for line in firsts)
    share = sum(_is_at(line, left) for line in firsts) / len(firsts)
    return left if share >= _MIN_AT_MARGIN else None


def _is_at(line: Line, left: float) -> bool:
    return line.bbox.x0 - left <= _AT_MARGIN * line.font_size


def _is_indented(line: Line, left: float) -> bool:
    return _MIN_INDENT <= (line.bbox.x0 - left) / line.font_size <= _MAX_INDENT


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
