"""Reading order of pages with several columns.

The parser's order (PDF content order) is right on most pages, so it is kept unless there is strong
evidence of prose columns. The evidence is a *gutter*: a vertical white strip, with prose on both
sides, in which the lines to its right start flush. The page is then divided step by step: into the
parts above, beside and below the longest gutter, and each part again. This handles any number of
columns, layouts that change on a page, and double-page spreads.

Tables, figures and lines that cross a gutter end it. They divide only the columns that they
cover: text that runs on beside them stays in one piece. If no gutter is certain, nothing is moved.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Sequence
from itertools import groupby, pairwise
from statistics import median
from typing import NamedTuple

from tokenless_core.models import BBox, Line, Page, SourceBlock
from tokenless_core.normalization.geometry import enclosing, visual_rows

_MIN_LINES = 8  # prose lines on each side of a gutter that is found for the first time
_MIN_LINES_AGAIN = 2  # the same gutter elsewhere on the page needs less evidence
_MIN_PROSE_CHARS = 18  # median length; table cells and labels are shorter
_MIN_FULL_LINES = 0.4  # share of lines that nearly fill their column, as wrapped text does
_MIN_FULL_LINES_MIXED = 0.6  # the same, if the PDF does not draw one column after the other
_MIN_BALANCE = 0.75  # and the shorter side has this share of the lines of the longer one
_MAX_SWITCHES = 0.1  # share of lines at which the drawing order changes sides
_MIN_SWITCHES = 0.5  # the same, if the PDF draws columns row by row; in between, it is a table
_FULL = 0.8
_FLUSH = 2.0  # points: tolerance for a common left edge
_RUN_ON_GAP = 1.0  # em: closer lines are one text
_COLUMN_GAP = 3.0  # em: a wider gap ends a column that runs on beside a table or figure
_OVERHANG = 16.0  # points: how far text may begin before the edge of its column
_SAME_GUTTER = 20.0  # points: indents in a column do not make a second one
_MIN_SPREAD = 1.2  # width by height of two pages side by side
_INDENT = 3.0  # em: indented lines still belong to the column
_MAX_EDGES = 40  # left edges to examine, most frequent first
_MAX_DEPTH = 12
_HEADING_SIZE = 1.1  # of the usual size
_MARGIN = 0.1  # of the page height: headers, footers and page numbers
_MARGIN_GAP = 1.2  # em of blank space between them and the text
_HEADER, _BODY, _FOOTER, _OUTSIDE = range(4)
_WIDE_LEADING = 1.4  # em: the parser joins lines that are closer than this
_MAX_LEADING = 2.6
_MIN_LEADING_LINES = 6
_FINAL = ".!?:;"
_ITEM = re.compile(r"(?:[•◦‣▪■●○→]|[-–*]\s|\(?\w{1,3}[.)]\s)")


class _Gutter(NamedTuple):
    x: float
    top: float
    bottom: float
    support: int


def order_blocks(page: Page, skip: frozenset[str] = frozenset()) -> tuple[SourceBlock, ...]:
    """Blocks in reading order. `skip` names lines, such as running headers, that are no text."""
    lines = [
        line
        for block in page.blocks
        for line in block.lines
        if line.horizontal and line.id not in skip
    ]
    obstacles = _obstacles(page, lines)
    edges = _gutters(page, lines, obstacles)
    middle = page.width / 2 if _is_spread(page, lines, obstacles) else None
    if not edges and middle is None:
        return tuple(join_lines(page.blocks, in_columns=False))
    region = _margin_regions(page, lines, skip)
    parts: list[list[SourceBlock]] = [[], [], [], []]
    for block in page.blocks:
        if block.table is not None:
            parts[_BODY].append(block)
            continue
        for piece in _split(block, lambda line: region.get(line.id, _BODY)):
            parts[region.get(piece.lines[0].id, _BODY)].append(piece)
    if middle is None:
        parts[_BODY] = _arrange(parts[_BODY], edges, obstacles, 0)
    else:
        halves = _halves(parts[_HEADER] + parts[_BODY], middle)
        parts[_HEADER] = []
        parts[_BODY] = [p for half in halves for p in _arrange(half, edges, obstacles, 0)]
    return tuple(join_lines([piece for part in parts for piece in part], in_columns=True))


def is_prose(line: Line) -> bool:
    text = line.text
    letters = sum(char.isalpha() for char in text)
    return len(text) >= _MIN_PROSE_CHARS and 2 * letters >= len(text)


# --- finding gutters ------------------------------------------------------------------------


def _obstacles(page: Page, lines: Sequence[Line]) -> list[BBox]:
    """Tables and figures, which end a gutter."""
    boxes = [block.bbox for block in page.blocks if is_table(block)]
    return boxes + figure_boxes(page, lines)


def figure_boxes(page: Page, lines: Sequence[Line]) -> list[BBox]:
    """Drawings with little prose inside. The others are frames around text."""
    prose = [line.bbox for line in lines if is_prose(line)] if page.drawings else []
    return [
        drawing.bbox
        for drawing in page.drawings
        if sum(_contains(drawing.bbox, box) for box in prose) < _MIN_LINES
    ]


def is_table(block: SourceBlock) -> bool:
    """A verified table, or rows of short cells. Columns of prose drawn row by row are neither."""
    if block.table is not None:
        return True
    rows = [row for row in visual_rows(block.lines) if len(row) > 1]
    if any(len(row) > 2 and not any(is_prose(line) for line in row[1:]) for row in rows):
        return True
    cells = [line for row in rows for line in row]
    return len(rows) >= 2 and 2 * sum(is_prose(line) for line in cells) < len(cells)


def _gutters(page: Page, lines: Sequence[Line], obstacles: Sequence[BBox]) -> list[float]:
    """Positions of white strips that have enough prose on both sides."""
    starts = Counter(round(line.bbox.x0) for line in lines)
    boxes = [*(line.bbox for line in lines), *obstacles]
    found = _search_gutters(lines, boxes, starts, page.height, [])
    # A caption over two columns starts where a column starts, and the cells of a table can stand
    # below a column. Both make that column look ragged, and can hide the gutter beside it.
    narrow = [
        line
        for line in lines
        if not any(line.bbox.x0 < x - 1.0 and line.bbox.x1 > x + 1.0 for x in found)
        and not any(_contains(box, line.bbox) for box in obstacles)
    ]
    if found and len(narrow) < len(lines):
        found = _search_gutters(narrow, boxes, starts, page.height, found)
    return sorted(found)


def _search_gutters(
    lines: Sequence[Line],
    boxes: Sequence[BBox],
    starts: Counter[int],
    height: float,
    known: Sequence[float],
) -> list[float]:
    prose = [line for line in lines if is_prose(line)]
    found = list(known)
    for start, _ in starts.most_common(_MAX_EDGES):
        near = [line.bbox.x0 for line in lines if abs(line.bbox.x0 - start) <= _FLUSH]
        if len(near) < _MIN_LINES // 2:
            continue
        edge = min(near)
        if not _has_prose_beside(edge, prose):
            continue
        left = _prose_left_of(edge, lines, boxes, height)
        if left:
            x = _widest_place(edge, left, boxes)
            if all(abs(x - other) > _SAME_GUTTER for other in found):
                found.append(x)
    return found


def _is_spread(page: Page, lines: Sequence[Line], obstacles: Sequence[BBox]) -> bool:
    """Two pages side by side: a wide page with prose on both halves and nothing in the middle."""
    middle = page.width / 2
    if page.width < _MIN_SPREAD * page.height:
        return False
    if any(box.x0 < middle < box.x1 for box in [*(line.bbox for line in lines), *obstacles]):
        return False
    prose = [line for line in lines if is_prose(line)]
    left = sum(line.bbox.x1 <= middle for line in prose)
    return min(left, len(prose) - left) >= _MIN_LINES


def _prose_left_of(
    edge: float, lines: Sequence[Line], boxes: Sequence[BBox], height: float
) -> list[Line]:
    """The column left of `edge`, in a part of the page where a white strip separates the two.

    The strip is first sought at the edge itself, then a little to the left, because captions and
    first lines may begin before the edge.
    """
    for x in (edge, edge - _OVERHANG):
        bands = [
            [line for line in lines if top <= _middle(line.bbox) <= bottom]
            for top, bottom in _open_intervals(x, boxes, height)
        ]
        # A figure across the page can leave short columns above and below it. Together they count.
        beside = [
            line
            for band in bands
            if sum(line.bbox.x1 <= edge + 1.0 for line in band) >= _MIN_LINES_AGAIN
            and sum(abs(line.bbox.x0 - edge) <= _FLUSH for line in band) >= _MIN_LINES_AGAIN
            for line in band
        ]
        for band in [*bands, beside]:
            if len(band) >= 2 * _MIN_LINES and (left := _left_column(edge, band)):
                return left
    return []


def _has_prose_beside(edge: float, prose: Sequence[Line]) -> bool:
    """A quick test that rules out most edges, before the page is examined piece by piece."""
    right = sum(edge - 1 <= x.bbox.x0 <= edge + _INDENT * x.font_size for x in prose)
    return right >= _MIN_LINES and sum(x.bbox.x1 <= edge + 1 for x in prose) >= _MIN_LINES


def _widest_place(edge: float, left: Sequence[Line], boxes: Sequence[BBox]) -> float:
    """The place in the white strip that the fewest lines cross.

    `edge` may be an indent inside the right column, so the strip can begin further left.
    """
    start = _percentile([line.bbox.x1 for line in left], 0.9)
    steps = max(int((edge - start) // _FLUSH), 0)
    places = [edge - _FLUSH * step for step in reversed(range(min(steps, _MAX_EDGES) + 1))]
    return min(places, key=lambda x: sum(box.x0 < x - 1.0 and box.x1 > x + 1.0 for box in boxes))


def _open_intervals(x: float, boxes: Sequence[BBox], height: float) -> list[tuple[float, float]]:
    """Vertical intervals in which nothing crosses the strip just left of `x`."""
    crossing = sorted((box.y0, box.y1) for box in boxes if box.x0 < x - 1.0 and box.x1 > x + 1.0)
    intervals = []
    position = 0.0
    for top, bottom in crossing:
        if top > position:
            intervals.append((position, top))
        position = max(position, bottom)
    if position < height:
        intervals.append((position, height))
    return intervals


def _left_column(edge: float, band: Sequence[Line]) -> list[Line]:
    """The prose column left of `edge`, or nothing if there is no prose column on either side."""
    right = [line for line in band if edge - 1.0 <= line.bbox.x0 <= edge + _INDENT * line.font_size]
    if len(right) < _MIN_LINES or not _is_column(right):
        return []
    flush = sum(line.bbox.x0 <= edge + _FLUSH for line in right)
    if flush < _MIN_LINES // 2:
        return []
    # Only the nearest column on the left counts: a page may have three or more.
    width = _percentile([line.bbox.x1 for line in right], 0.9) - edge
    left = [
        line for line in band if line.bbox.x1 <= edge + 1.0 and _center_x(line.bbox) > edge - width
    ]
    if len(left) < _MIN_LINES or not _is_column(left):
        return []
    return left if _is_drawn_as_columns(band, left, right) else []


def _is_drawn_as_columns(band: Sequence[Line], left: Sequence[Line], right: Sequence[Line]) -> bool:
    """Tell columns from a table that has text in its cells, by the order in which they are drawn.

    Columns come one after the other, or row by row. If the PDF switches sides after a few lines,
    each group of lines is a cell. If it goes row by row, only columns have full lines nearly
    everywhere, on both sides.
    """
    side = {line.id: 0 for line in left} | {line.id: 1 for line in right}
    sides = [side[line.id] for line in band if line.id in side]
    switches = sum(a != b for a, b in pairwise(sides))
    if switches <= max(3, _MAX_SWITCHES * len(sides)):
        return True
    fewer, more = sorted((len(left), len(right)))
    return (
        switches >= _MIN_SWITCHES * len(sides)
        and fewer >= _MIN_BALANCE * more
        and all(_is_column(lines, _MIN_FULL_LINES_MIXED) for lines in (left, right))
    )


def _is_column(lines: Sequence[Line], min_full: float = _MIN_FULL_LINES) -> bool:
    prose = [line for line in lines if is_prose(line)]
    if len(prose) < _MIN_LINES or median(len(line.text) for line in lines) < _MIN_PROSE_CHARS:
        return False
    start = _percentile([line.bbox.x0 for line in prose], 0.1)
    width = _percentile([line.bbox.x1 for line in prose], 0.9) - start
    full = sum(line.bbox.x1 - line.bbox.x0 >= _FULL * width for line in prose)
    return full >= min_full * len(prose)


# --- arranging ------------------------------------------------------------------------------


def _halves(pieces: Sequence[SourceBlock], middle: float) -> tuple[list[SourceBlock], ...]:
    halves: tuple[list[SourceBlock], ...] = ([], [])
    for block in pieces:
        parts = [block]
        if block.table is None:
            parts = _split(block, lambda line: int(_center_x(line.bbox) >= middle))
        for piece in parts:
            halves[_center_x(piece.bbox) >= middle].append(piece)
    return halves


def _arrange(
    pieces: list[SourceBlock], edges: Sequence[float], obstacles: Sequence[BBox], depth: int
) -> list[SourceBlock]:
    gutter = _longest_gutter(pieces, edges, obstacles) if depth < _MAX_DEPTH else None
    if gutter is None:
        return pieces if depth == 0 else _top_to_bottom(pieces)
    beside = _running_on(pieces, gutter, obstacles)

    def part(name: str, box: BBox) -> int:
        if name in beside:
            return 1 if _center_x(box) < gutter.x else 2
        middle = _middle(box)
        if middle < gutter.top:
            return 0
        if middle > gutter.bottom:
            return 3
        return 1 if _center_x(box) < gutter.x else 2

    parts: list[list[SourceBlock]] = [[], [], [], []]
    for block in pieces:
        if block.table is not None:
            parts[part(block.id, block.bbox)].append(block)
            continue
        for piece in _split(block, lambda line: part(line.id, line.bbox)):
            parts[part(piece.lines[0].id, piece.lines[0].bbox)].append(piece)
    return [
        piece for group in parts if group for piece in _arrange(group, edges, obstacles, depth + 1)
    ]


def _running_on(
    pieces: Sequence[SourceBlock], gutter: _Gutter, obstacles: Sequence[BBox]
) -> set[str]:
    """Lines and tables above or below the gutter, in a column that runs on past its end.

    A table or figure over two columns ends the gutter between them, but the third column goes on
    beside it. A cut through that column would put its parts in different places.
    """
    lines = [x for b in pieces if b.table is None for x in b.lines if x.horizontal]
    items = [(line.id, line.bbox) for line in lines]
    items += [(piece.id, piece.bbox) for piece in pieces if piece.table is not None]
    items += [("", box) for box in obstacles]
    prose = [
        line
        for line in lines
        if is_prose(line) and not line.bbox.x0 < gutter.x - 1.0 < gutter.x + 1.0 < line.bbox.x1
    ]
    inside = [line for line in prose if gutter.top <= _middle(line.bbox) <= gutter.bottom]
    result: set[str] = set()
    for cut, sign in ((gutter.top, -1), (gutter.bottom, 1)):
        for line in prose:
            if sign * (_middle(line.bbox) - cut) <= 0 or line.id in result:
                continue
            if not any(_is_one_text(line, other) for other in inside):
                continue
            column = _column_beyond(items, _extent(line, inside), cut, sign, line.font_size)
            # One row can be a page footer, or the end of a paragraph as wide as the page.
            if len(visual_rows([x for x in lines if x.id in column])) >= _MIN_LINES_AGAIN:
                result |= column
    return result


def _is_one_text(first: Line, second: Line) -> bool:
    gap = max(first.bbox.y0, second.bbox.y0) - min(first.bbox.y1, second.bbox.y1)
    return gap <= _RUN_ON_GAP * first.font_size and _is_in_line(first, second)


def _is_in_line(first: Line, second: Line) -> bool:
    is_near = abs(first.bbox.x0 - second.bbox.x0) <= _INDENT * first.font_size
    return is_near and _same_size(first, second)


def _extent(line: Line, inside: Sequence[Line]) -> tuple[float, float]:
    """Left and right edge of the column that a line belongs to."""
    column = [line.bbox, *(other.bbox for other in inside if _is_in_line(line, other))]
    return min(box.x0 for box in column), max(box.x1 for box in column)


def _column_beyond(
    items: Sequence[tuple[str, BBox]],
    extent: tuple[float, float],
    cut: float,
    sign: int,
    size: float,
) -> set[str]:
    """What stands in one column beyond the cut, up to a wide gap or something wider."""
    left, right = extent
    beyond = [
        (min(sign * (box.y0 - cut), sign * (box.y1 - cut)), box, name)
        for name, box in items
        if sign * (_middle(box) - cut) > 0 and box.x1 > left and box.x0 < right
    ]
    column: set[str] = set()
    end = 0.0
    for start, box, name in sorted(beyond, key=lambda item: (item[0], item[1].x0)):
        is_wider = box.x0 < left - size or box.x1 > right + size
        if is_wider or start - end > _COLUMN_GAP * size:
            break
        end = max(end, sign * (box.y0 - cut), sign * (box.y1 - cut))
        column.add(name)
    return column - {""}


def _top_to_bottom(pieces: list[SourceBlock]) -> list[SourceBlock]:
    """Order one column. Its own order is kept if the prose already runs downwards, because it
    is better for the parts of an equation, which overlap in height."""
    prose = [line for piece in pieces for line in piece.lines if line.horizontal and is_prose(line)]
    boxes = [piece.bbox for piece in pieces if piece.table is not None]
    if not boxes and all(b.bbox.y0 >= a.bbox.y0 - a.font_size for a, b in pairwise(prose)):
        return pieces
    if not boxes and _runs_down_columns(pieces):
        return pieces
    return sorted(pieces, key=lambda piece: piece.bbox.y0)


def _runs_down_columns(pieces: Sequence[SourceBlock]) -> bool:
    """The text runs down one column, then down the next one to the right of it.

    This keeps the order of columns whose lines are too ragged to find a gutter, as in an index.
    """
    boxes = [line.bbox for piece in pieces for line in piece.lines if line.horizontal]
    starts = [i for i, (a, b) in enumerate(pairwise(boxes), 1) if b.y1 < a.y0]
    runs = [boxes[a:b] for a, b in zip([0, *starts], [*starts, None], strict=True)]
    return min(map(len, runs)) >= _MIN_LINES and all(
        max(box.x1 for box in left) <= min(box.x0 for box in right)
        for left, right in pairwise(runs)
    )


def _longest_gutter(
    pieces: Sequence[SourceBlock], edges: Sequence[float], obstacles: Sequence[BBox]
) -> _Gutter | None:
    text = [line for piece in pieces for line in piece.lines if line.horizontal]
    lines = [line.bbox for line in text]
    size = median([line.font_size for line in text if is_prose(line)] or [0.0])
    headings = [
        _middle(x.bbox) - 0.1
        for x in text
        if (x.bold or x.font_size > _HEADING_SIZE * size) and not _ITEM.match(x.text)
    ]
    tables = [piece.bbox for piece in pieces if piece.table is not None]
    if not lines:
        return None
    top, bottom = min(box.y0 for box in lines) - 1.0, max(box.y1 for box in lines) + 1.0
    blocking = [box for box in obstacles if box.y0 < bottom and box.y1 > top]
    best: _Gutter | None = None
    for edge in edges:
        for start, end in _open_intervals(edge, [*lines, *blocking, *tables], bottom):
            inside = [box for box in [*lines, *tables] if start <= _middle(box) <= end]
            on_right = [box for box in inside if _center_x(box) >= edge]
            if not on_right:
                continue
            first = min(box.y0 for box in on_right)
            above = [box for box in inside if _middle(box) < first]
            if any(box.x0 < x - 1.0 and box.x1 > x + 1.0 for box in above for x in edges):
                start = first  # what stands above belongs to a part with other columns
            # No column ends with a heading. Below both columns, it belongs to what follows.
            last = max(box.y1 for box in on_right)
            while (
                below := max((y for y in headings if last <= y < end), default=None)
            ) is not None and not any(below + 1.0 < _middle(box) < end for box in inside):
                end = below
            inside = [box for box in inside if start <= _middle(box) <= end]
            left = sum(_center_x(box) < edge for box in inside)
            right = len(inside) - left
            if min(left, right) < _MIN_LINES_AGAIN:
                continue
            candidate = _Gutter(edge, start, end, left + right)
            if best is None or candidate.support > best.support:
                best = candidate
    return best


def _margin_regions(page: Page, lines: Sequence[Line], skip: frozenset[str]) -> dict[str, int]:
    """Lines outside the text area, which would otherwise end up inside the outer columns."""
    region = dict.fromkeys(skip, _OUTSIDE)
    top = _first_rows([(line.bbox.y0, line.bbox.y1, line) for line in lines])
    if top and max(line.bbox.y1 for line in top) <= _MARGIN * page.height:
        region.update({line.id: _HEADER for line in top})
    bottom = _first_rows([(-line.bbox.y1, -line.bbox.y0, line) for line in lines])
    if bottom and min(line.bbox.y0 for line in bottom) >= (1 - _MARGIN) * page.height:
        region.update({line.id: _FOOTER for line in bottom})
    # Notes set sideways in the margin, such as the arXiv stamp.
    left, right = min(line.bbox.x0 for line in lines), max(line.bbox.x1 for line in lines)
    region.update(
        {
            line.id: _OUTSIDE
            for block in page.blocks
            for line in block.lines
            if not line.horizontal and (line.bbox.x1 <= left or line.bbox.x0 >= right)
        }
    )
    return region


def _first_rows(spans: list[tuple[float, float, Line]]) -> list[Line]:
    """The lines before the first wide vertical gap, or none if there is no such gap."""
    rows: list[Line] = []
    end = 0.0
    for start, stop, line in sorted(spans, key=lambda span: span[:2]):
        if rows and start - end >= _MARGIN_GAP * line.font_size:
            return rows
        end = max(end, stop) if rows else stop
        rows.append(line)
    return []


# --- blocks ---------------------------------------------------------------------------------


def _split(block: SourceBlock, part_of: Callable[[Line], int]) -> list[SourceBlock]:
    """Divide a block by the part that each line belongs to. Whole blocks keep their identity."""
    parts = [part_of(line) for line in block.lines]
    if len(set(parts)) <= 1:
        return [block]
    pieces = []
    for part in sorted(set(parts)):
        chosen = [line for line, own in zip(block.lines, parts, strict=True) if own == part]
        for index, (_, group) in enumerate(groupby(chosen, key=lambda line: line.font_size)):
            lines = tuple(group)
            name = f"{block.id}s{part}{index}"
            pieces.append(SourceBlock(name, block.page_number, enclosing(lines), lines))
    return pieces


def join_lines(blocks: Sequence[SourceBlock], *, in_columns: bool) -> list[SourceBlock]:
    """Rejoin lines of one paragraph that the parser left apart.

    This happens when the PDF draws one row at a time across the columns, and when the space
    between lines is wide.
    """
    leading = _wide_leading(blocks)
    merged: list[SourceBlock] = []
    for block in blocks:
        if merged and (
            (in_columns and _touches(merged[-1], block)) or _continues(merged[-1], block, leading)
        ):
            previous = merged[-1]
            lines = previous.lines + block.lines
            merged[-1] = SourceBlock(previous.id, previous.page_number, enclosing(lines), lines)
        else:
            merged.append(block)
    return merged


def _touches(first: SourceBlock, second: SourceBlock) -> bool:
    if not first.lines or len(second.lines) != 1 or is_table(first):
        return False
    last, following = first.lines[-1], second.lines[0]
    gap = following.bbox.y0 - last.bbox.y1
    beside = following.bbox.x0 < last.bbox.x1 and last.bbox.x0 < following.bbox.x1
    same_font = _same_size(last, following) and last.bold == following.bold
    return same_font and beside and -0.5 * last.font_size <= gap <= 0.3 * last.font_size


class _Leading(NamedTuple):
    step: float  # distance between lines, in font sizes
    right: float  # right edge of the widest lines, relative to the left edge


def _wide_leading(blocks: Sequence[SourceBlock]) -> dict[float, _Leading]:
    """Usual line distance per font size, for text that is set wider than the parser expects."""
    steps: dict[float, Counter[float]] = {}
    widths: dict[float, list[float]] = {}
    lines = [line for block in blocks for line in block.lines if line.horizontal]
    for above, below in pairwise(lines):
        if is_prose(above) and _same_size(above, below) and _same_left(above, below):
            size = round(above.font_size, 1)
            step = round((below.bbox.y0 - above.bbox.y0) / above.font_size, 1)
            steps.setdefault(size, Counter())[step] += 1
            widths.setdefault(size, []).append(above.bbox.x1 - above.bbox.x0)
    result = {}
    for size, counts in steps.items():
        step, count = min(counts.items(), key=lambda item: (-item[1], item[0]))
        if _WIDE_LEADING < step <= _MAX_LEADING and count >= _MIN_LEADING_LINES:
            result[size] = _Leading(step, _percentile(widths[size], 0.9))
    return result


def _continues(first: SourceBlock, second: SourceBlock, leading: dict[float, _Leading]) -> bool:
    if not leading or not first.lines or not second.lines:
        return False
    last, following = first.lines[-1], second.lines[0]
    usual = leading.get(round(last.font_size, 1))
    if usual is None or not (last.horizontal and following.horizontal):
        return False
    if not _same_size(last, following) or last.bold != following.bold:
        return False
    step = (following.bbox.y0 - last.bbox.y0) / last.font_size
    indent = last.bbox.x0 - following.bbox.x0  # positive below an indented first line
    size = last.font_size
    starts_left = abs(indent) <= 0.3 * size or (len(first.lines) == 1 and 0 < indent <= 3 * size)
    if abs(step - usual.step) > 0.15 or not starts_left or _ITEM.match(following.text):
        return False
    if following.text[:1].islower() and last.text.rstrip()[-1:] not in _FINAL and is_prose(last):
        return True
    # The line was full: the next word would not have fitted.
    word = following.text.split(" ", 1)[0]
    character = (following.bbox.x1 - following.bbox.x0) / max(len(following.text), 1)
    needed = last.bbox.x1 + character * (len(word) + 1)
    return needed >= min(last.bbox.x0, following.bbox.x0) + usual.right - character


def _same_size(first: Line, second: Line) -> bool:
    return abs(first.font_size - second.font_size) <= 0.02 * first.font_size


def _same_left(first: Line, second: Line) -> bool:
    return abs(first.bbox.x0 - second.bbox.x0) <= 0.3 * first.font_size


# --- geometry -------------------------------------------------------------------------------


def _middle(box: BBox) -> float:
    return (box.y0 + box.y1) / 2


def _center_x(box: BBox) -> float:
    return (box.x0 + box.x1) / 2


def _contains(outer: BBox, inner: BBox) -> bool:
    x, y = _center_x(inner), _middle(inner)
    return outer.x0 <= x <= outer.x1 and outer.y0 <= y <= outer.y1


def _percentile(values: Sequence[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[round(share * (len(ordered) - 1))]
