"""Two-column reading-order repair.

The parser's order (PDF content-stream order) is kept unless there is strong evidence of two
prose columns. Layouts with three or more columns are not handled and keep parser order.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import groupby
from statistics import median

from tokenless_core.models import Page, SourceBlock
from tokenless_core.normalization.geometry import enclosing

_MIN_LINES_PER_COLUMN = 8
_MIN_COLUMN_WIDTH = 0.25  # of page width: excludes label/value layouts and tables
_MAX_CROSSING = 0.3
_FULL, _LEFT, _RIGHT = 0, 1, 2


def order_blocks(page: Page) -> tuple[SourceBlock, ...]:
    gutter = _find_gutter(page)
    if gutter is None:
        return page.blocks

    pieces: list[tuple[int, SourceBlock]] = []
    for block in page.blocks:
        pieces.extend(_split(block, gutter))
    # Full-width blocks separate the page into bands; inside a band read left, then right.
    dividers = sorted(piece.bbox.y0 for side, piece in pieces if side == _FULL)

    def key(item: tuple[int, SourceBlock]) -> tuple[int, int, float]:
        side, piece = item
        band = sum(1 for y in dividers if y <= piece.bbox.y0 + 1.0)
        return (band, side, piece.bbox.y0)

    ordered = sorted(pieces, key=key)
    return tuple(_merge_fragments(ordered))


def _find_gutter(page: Page) -> float | None:
    lines = [line for block in page.blocks for line in block.lines if line.horizontal]
    if len(lines) < 2 * _MIN_LINES_PER_COLUMN:
        return None
    best: tuple[int, float, float] | None = None
    for step in range(35, 66):
        x = page.width * step / 100
        crossing = sum(1 for line in lines if line.bbox.x0 < x < line.bbox.x1)
        candidate = (crossing, abs(step - 50), x)
        if best is None or candidate < best:
            best = candidate
    if best is None or best[0] > _MAX_CROSSING * len(lines):
        return None
    x = best[2]
    left = [line for line in lines if line.bbox.x1 <= x]
    right = [line for line in lines if line.bbox.x0 >= x]
    for column in (left, right):
        if len(column) < _MIN_LINES_PER_COLUMN:
            return None
        widths = [line.bbox.x1 - line.bbox.x0 for line in column]
        if median(widths) < _MIN_COLUMN_WIDTH * page.width:
            return None
    return x


def _split(block: SourceBlock, gutter: float) -> list[tuple[int, SourceBlock]]:
    if block.table is not None:
        side = _side(block.bbox.x0, block.bbox.x1, gutter)
        return [(side, block)]
    pieces = []
    sides = [_side(line.bbox.x0, line.bbox.x1, gutter) for line in block.lines]
    if len(set(sides)) == 1:
        return [(sides[0], block)]
    # A row such as "left text   right text" inside a full-width region stays with its line order.
    for index, side in enumerate((_FULL, _LEFT, _RIGHT)):
        chosen = [
            line for line, line_side in zip(block.lines, sides, strict=True) if line_side == side
        ]
        for part, (_, group) in enumerate(groupby(chosen, key=lambda line: line.font_size)):
            lines = tuple(group)
            piece_id = f"{block.id}s{index}{part}"
            pieces.append((side, SourceBlock(piece_id, block.page_number, enclosing(lines), lines)))
    return pieces


def _side(x0: float, x1: float, gutter: float) -> int:
    if x1 <= gutter:
        return _LEFT
    if x0 >= gutter:
        return _RIGHT
    return _FULL


def _merge_fragments(ordered: Sequence[tuple[int, SourceBlock]]) -> list[SourceBlock]:
    """Rejoin paragraph lines that the PDF drew one row at a time across both columns."""
    merged: list[tuple[int, SourceBlock]] = []
    for side, block in ordered:
        if merged and _continues(merged[-1], (side, block)):
            previous = merged[-1][1]
            lines = previous.lines + block.lines
            merged[-1] = (
                side,
                SourceBlock(previous.id, previous.page_number, enclosing(lines), lines),
            )
        else:
            merged.append((side, block))
    return [block for _, block in merged]


def _continues(first: tuple[int, SourceBlock], second: tuple[int, SourceBlock]) -> bool:
    (side_a, a), (side_b, b) = first, second
    if side_a != side_b or not a.lines or not b.lines or len(b.lines) > 1:
        return False
    last, following = a.lines[-1], b.lines[0]
    gap = following.bbox.y0 - last.bbox.y1
    same_font = abs(last.font_size - following.font_size) < 0.1 and last.bold == following.bold
    return same_font and -0.5 * last.font_size <= gap <= 0.3 * last.font_size
