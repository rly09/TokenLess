"""Build lines, blocks and ruled-table cells from positioned characters.

PDFium reports characters with positions, but no usable lines: it drops the break after a
hyphenated line end and omits spaces that exist only as a positioning gap. Both are recovered
here from geometry. Coordinates are page space with the origin at the top left.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import groupby
from typing import NamedTuple

from tokenless_core.models import BBox, Line, Run, Script, SourceBlock
from tokenless_core.parsers._tables import Cells, enclosing

# Distances in multiples of the font size.
_SPACE_GAP = 0.15  # a wider gap between glyphs is a space
_HIDDEN_SPACE_GAP = 0.3  # OCR text layers have real spaces and imprecise glyph positions
_CELL_GAP = 0.8  # a wider gap starts a new line, so table cells stay apart
_BACKTRACK = 0.5
_SAME_LINE = 0.6  # baseline shift allowed for sub- and superscripts
_SAME_BLOCK = 1.4  # baseline step between lines of one paragraph
_INDENT = 1.0
_SNAP = 2.0  # points: rules closer than this are one rule
_FIGURE = re.compile(r"\d[\d.,/]*")
_MIN_FILLED = 0.2  # share of cells with text; charts and heat maps are emptier
_UPRIGHT = 0.99  # cosine of the writing direction
_MAX_RULES = 2000  # drawings with more rules are figures; the grid search is quadratic


class Style(NamedTuple):
    font: str
    bold: bool
    monospace: bool


class Glyph(NamedTuple):
    text: str
    bbox: BBox
    x: float  # baseline origin
    y: float
    size: float
    direction: tuple[float, float]  # unit vector of the writing direction
    style: Style
    space_after: bool = False  # PDFium saw a word gap that the glyph box hides
    hidden: bool = False  # invisible OCR text that has its own spaces


class Rule(NamedTuple):
    """An axis-aligned drawn line: `at` is its fixed coordinate, `start`-`end` its extent."""

    horizontal: bool
    at: float
    start: float
    end: float


def build_lines(glyphs: Iterable[Glyph], id_prefix: str) -> list[tuple[Line, tuple[Glyph, ...]]]:
    """Group glyphs, in content order, into lines. Every visible glyph is used exactly once."""
    groups: list[list[Glyph]] = []
    last: Glyph | None = None  # last visible glyph of the current group
    pending = False
    for glyph in glyphs:
        if not glyph.text.strip():
            pending = True
            continue
        if last is None or not _same_line(last, glyph):
            groups.append([])
        elif (
            pending
            or (last.space_after and not last.hidden)
            or _gap(last, glyph) > _space_gap(glyph) * max(last.size, glyph.size)
        ):
            groups[-1].append(last._replace(text=" "))
        groups[-1].append(glyph)
        last, pending = glyph, False
    return [
        (_line(group, f"{id_prefix}{index}"), tuple(group)) for index, group in enumerate(groups)
    ]


def build_blocks(
    lines: Sequence[tuple[Line, tuple[Glyph, ...]]], page_number: int
) -> list[SourceBlock]:
    groups: list[list[tuple[Line, Glyph]]] = []
    for line, glyphs in lines:
        first = glyphs[0]
        if not groups or not _continues_block(groups[-1], line, first):
            groups.append([])
        groups[-1].append((line, first))
    return [
        SourceBlock(f"p{page_number}-b{index}", page_number, enclosing(members), members)
        for index, group in enumerate(groups)
        for members in [tuple(line for line, _ in group)]
    ]


def _continues_block(group: Sequence[tuple[Line, Glyph]], line: Line, first: Glyph) -> bool:
    above = _line_above(group, line)
    size = max(above.size, first.size)
    step = _across(above, first)
    if not _same_direction(above, first) or not -_SAME_LINE * size <= step <= _SAME_BLOCK * size:
        return False
    if abs(_across(group[-1][1], first)) <= _SAME_LINE * size:
        return True  # a further cell of the same row
    if not 0.9 <= first.size / above.size <= 1.1:
        return False
    if above.style.monospace and first.style.monospace:
        return True  # code, where indentation is meaningful
    # Text that starts further right than the line above belongs to something new: a body under
    # its heading, or the first line of a paragraph.
    (dx, dy), indent = above.direction, _INDENT * size
    return (first.x - above.x) * dx + (first.y - above.y) * dy <= indent


def _line_above(group: Sequence[tuple[Line, Glyph]], line: Line) -> Glyph:
    """The latest line in the same column, so interleaved columns do not hide paragraph gaps."""
    if line.horizontal:
        for other, first in reversed(group[-4:]):
            if other.bbox.x0 < line.bbox.x1 and line.bbox.x0 < other.bbox.x1:
                return first
    return group[-1][1]


def _space_gap(glyph: Glyph) -> float:
    return _HIDDEN_SPACE_GAP if glyph.hidden else _SPACE_GAP


def _across(first: Glyph, second: Glyph) -> float:
    """Baseline distance, positive in the direction of following lines."""
    dx, dy = first.direction
    return (second.y - first.y) * dx - (second.x - first.x) * dy


def _gap(first: Glyph, second: Glyph) -> float:
    """Distance from the end of one glyph to the start of the next, in writing direction."""
    dx, dy = first.direction
    end = max(x * dx + y * dy for x in first.bbox[::2] for y in first.bbox[1::2])
    start = min(x * dx + y * dy for x in second.bbox[::2] for y in second.bbox[1::2])
    return start - end


def _same_direction(first: Glyph, second: Glyph) -> bool:
    (ax, ay), (bx, by) = first.direction, second.direction
    return ax * bx + ay * by > 0.999


def _same_line(first: Glyph, second: Glyph) -> bool:
    size = max(first.size, second.size)
    return (
        _same_direction(first, second)
        and abs(_across(first, second)) <= _SAME_LINE * size
        and -_BACKTRACK * size <= _gap(first, second) <= _CELL_GAP * size
    )


def _line(glyphs: Sequence[Glyph], line_id: str) -> Line:
    visible = [glyph for glyph in glyphs if glyph.text != " "]
    size = max(glyph.size for glyph in visible)
    # The baseline that carries most of the largest text is the main one.
    weights: dict[float, int] = defaultdict(int)
    for glyph in visible:
        if glyph.size > 0.99 * size:
            weights[round(_across(visible[0], glyph), 1)] += 1
    baseline = max(weights, key=lambda key: weights[key])

    def script(glyph: Glyph) -> Script:
        if glyph.size > 0.85 * size:
            return Script.NORMAL
        offset = _across(visible[0], glyph) - baseline
        if abs(offset) <= 0.08 * size:
            return Script.NORMAL
        return Script.SUB if offset > 0 else Script.SUPER

    runs = tuple(
        Run("".join(glyph.text for glyph in group), kind)
        for kind, group in groupby(glyphs, key=script)
    )
    return Line(
        id=line_id,
        runs=runs,
        bbox=_enclosing(glyph.bbox for glyph in visible),
        font_size=size,
        bold=all(glyph.style.bold for glyph in visible),
        monospace=all(glyph.style.monospace for glyph in visible),
        horizontal=visible[0].direction[0] > 0.999,
    )


def _enclosing(boxes: Iterable[BBox]) -> BBox:
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return BBox(min(x0), min(y0), max(x1), max(y1))


def find_tables(rules: Sequence[Rule], glyphs: Sequence[Glyph]) -> list[tuple[BBox, Cells]]:
    """Read tables from grids of drawn rules.

    The left and right borders may be missing if the top and bottom rules define the width.
    Irregular grids and nearly empty ones, such as chart axes, are ignored: plain rows describe
    those better.
    """
    if len(rules) > _MAX_RULES:
        return []
    tables = []
    for connected in _connected(rules):
        group = _without_underlines(connected)
        rows = _snap(rule.at for rule in group if rule.horizontal)
        spans = [edge for rule in group if rule.horizontal for edge in (rule.start, rule.end)]
        verticals = [rule.at for rule in group if not rule.horizontal]
        columns = _snap([*verticals, min(spans, default=0.0), max(spans, default=0.0)])
        if len(rows) < 3 or len(columns) < 3:
            continue
        owners = _cell_owners(group, rows, columns)
        if owners is None:
            continue
        cells = _fill(owners, rows, columns, glyphs)
        if cells and _is_plausible(cells, len(set(owners.values()))):
            tables.append((BBox(columns[0], rows[0], columns[-1], rows[-1]), cells))
    return tables


def _without_underlines(group: list[Rule]) -> list[Rule]:
    """Drop short horizontal rules, such as the line above a total, that border no cell."""
    ends = [edge for rule in group if rule.horizontal for edge in (rule.start, rule.end)]
    if not ends or all(rule.horizontal for rule in group):
        return group

    def meets(rule: Rule, x: float) -> bool:
        if min(abs(x - min(ends)), abs(x - max(ends))) <= _SNAP:
            return True
        return any(
            not other.horizontal
            and abs(other.at - x) <= _SNAP
            and other.start - _SNAP <= rule.at <= other.end + _SNAP
            for other in group
        )

    return [r for r in group if not r.horizontal or (meets(r, r.start) and meets(r, r.end))]


def _connected(rules: Sequence[Rule]) -> list[list[Rule]]:
    remaining = list(rules)
    groups = []
    while remaining:
        group = [remaining.pop()]
        for rule in group:  # grows while iterating
            touching = [other for other in remaining if _touch(rule, other)]
            group.extend(touching)
            remaining = [other for other in remaining if other not in touching]
        groups.append(group)
    return groups


def _touch(a: Rule, b: Rule) -> bool:
    if a.horizontal == b.horizontal:
        return abs(a.at - b.at) <= _SNAP and a.start <= b.end + _SNAP and b.start <= a.end + _SNAP
    return b.start - _SNAP <= a.at <= b.end + _SNAP and a.start - _SNAP <= b.at <= a.end + _SNAP


def _snap(values: Iterable[float]) -> list[float]:
    result: list[float] = []
    for value in sorted(values):
        if not result or value - result[-1] > _SNAP:
            result.append(value)
    return result


_Cell = tuple[int, int]


def _cell_owners(
    group: Sequence[Rule], rows: Sequence[float], columns: Sequence[float]
) -> dict[_Cell, _Cell] | None:
    """Map each grid cell to the top-left cell of its merged area, or None if not a grid."""

    def ruled(horizontal: bool, at: float, start: float, end: float) -> bool:
        position = start
        for rule in sorted(group, key=lambda r: r.start):
            on_edge = rule.horizontal == horizontal and abs(rule.at - at) <= _SNAP
            if on_edge and rule.start <= position + _SNAP:
                position = max(position, rule.end)
        return position >= end - _SNAP

    if not all(
        (
            ruled(True, rows[0], columns[0], columns[-1]),
            ruled(True, rows[-1], columns[0], columns[-1]),
        )
    ):
        return None
    cells = [(r, c) for r in range(len(rows) - 1) for c in range(len(columns) - 1)]
    owners: dict[_Cell, _Cell] = {}
    for cell in cells:
        if cell in owners:
            continue
        area = [cell]
        owners[cell] = cell
        for r, c in area:  # grows while iterating
            open_right = c + 2 < len(columns) and not ruled(
                False, columns[c + 1], rows[r], rows[r + 1]
            )
            open_below = r + 2 < len(rows) and not ruled(
                True, rows[r + 1], columns[c], columns[c + 1]
            )
            for is_open, neighbour in ((open_right, (r, c + 1)), (open_below, (r + 1, c))):
                if is_open and neighbour not in owners:
                    owners[neighbour] = cell
                    area.append(neighbour)
        height = max(r for r, _ in area) - cell[0] + 1
        width = max(c for _, c in area) - cell[1] + 1
        if height * width != len(area):
            return None  # not a rectangle
    return owners


def _is_plausible(cells: Cells, areas: int) -> bool:
    filled = [(r, c) for r, row in enumerate(cells) for c, text in enumerate(row) if text]
    rows, columns = ({cell[axis] for cell in filled} for axis in (0, 1))
    positions = len(cells) * len(cells[0])
    if len(filled) < _MIN_FILLED * positions:
        return False
    return 2 * len(filled) >= areas and len(rows) >= 2 and len(columns) >= 2


def _is_figure(text: str) -> bool:
    return any(char.isdigit() for char in text) and not any(char.isalpha() for char in text)


def _fill(
    owners: dict[_Cell, _Cell],
    rows: Sequence[float],
    columns: Sequence[float],
    glyphs: Sequence[Glyph],
) -> Cells | None:
    """Cell texts, or None if several values of a data row would share one cell."""
    inside: dict[int, list[Glyph]] = defaultdict(list)
    for glyph in glyphs:
        x, y = _center(glyph)
        if columns[0] <= x < columns[-1] and rows[0] <= y < rows[-1]:
            r, c = _index(rows, y), _index(columns, x)
            inside[owners[(r, c)][0]].append(glyph)
    result: list[tuple[str, ...]] = []
    for r in range(len(rows) - 1):
        cells: list[list[Glyph]] = [[] for _ in columns[1:]]
        for glyph in inside[r]:
            x, y = _center(glyph)
            cells[owners[(_index(rows, y), _index(columns, x))][1]].append(glyph)
        spans_rows = any(owners.get((r + 1, c), (-1,))[0] == r for c in range(len(columns) - 1))
        parts = [] if spans_rows else _data_rows(inside[r], columns)
        if not parts:
            result.append(tuple(map(_text, _spread_figures(cells, columns))))
        for part in parts:
            texts = tuple(map(_text, _by_column(part, columns)))
            if any(_is_figure(text) and len(_FIGURE.findall(text)) > 1 for text in texts):
                return None
            result.append(texts)
    return tuple(result)


def _spread_figures(cells: list[list[Glyph]], columns: Sequence[float]) -> list[list[Glyph]]:
    """Give figures that share a merged cell their own columns, if each fits into one."""
    result = list(cells)
    for c, cell in enumerate(cells):
        text = _text(cell)
        if len(_FIGURE.findall(text)) < 2 or not _is_figure(text):
            continue
        spread = _by_column(cell, columns)
        if all(len(_FIGURE.findall(_text(part))) <= 1 for part in spread):
            result[c] = []
            result = [old or new for old, new in zip(result, spread, strict=True)]
    return result


def _center(glyph: Glyph) -> tuple[float, float]:
    return (glyph.bbox.x0 + glyph.bbox.x1) / 2, (glyph.bbox.y0 + glyph.bbox.y1) / 2


def _index(edges: Sequence[float], value: float) -> int:
    return sum(edge <= value for edge in edges) - 1


def _text(glyphs: Sequence[Glyph]) -> str:
    return "\n".join(line.text for line, _ in build_lines(glyphs, ""))


def _data_rows(glyphs: Sequence[Glyph], columns: Sequence[float]) -> list[list[Glyph]]:
    """Separate data rows that have no rule between them, using their baselines.

    Applies when two columns hold three or more stacked figures each. Otherwise several lines
    are taken as wrapped text and nothing is returned.
    """
    by_column: list[list[Glyph]] = [[] for _ in columns[1:]]
    for glyph in glyphs:
        by_column[_index(columns, _center(glyph)[0])].append(glyph)
    stacked = [sum(map(_is_figure, _text(cell).split("\n"))) >= 3 for cell in by_column]
    if sum(stacked) < 2 or any(glyph.direction[0] < _UPRIGHT for glyph in glyphs):
        return []
    starts: list[float] = []  # first baseline of each data row
    previous = float("-inf")
    for glyph in sorted((g for g in glyphs if g.text.strip()), key=lambda g: g.y):
        if glyph.y - previous > _SAME_LINE * glyph.size:
            starts.append(glyph.y)
        previous = glyph.y
    parts: list[list[Glyph]] = [[] for _ in starts]
    for glyph in glyphs:
        parts[max(_index(starts, glyph.y), 0)].append(glyph)
    return parts


def _by_column(glyphs: Sequence[Glyph], columns: Sequence[float]) -> list[list[Glyph]]:
    """Put each word into the column that contains it. A word that crosses a boundary stays with
    its line in the first column that it touches, as in a heading above several columns."""
    cells: list[list[Glyph]] = [[] for _ in columns[1:]]
    for _, line in build_lines(glyphs, ""):
        words: list[list[Glyph]] = [[]]
        for glyph in line:
            if glyph.text.strip():
                words[-1].append(glyph)
            elif words[-1]:
                words.append([])
        edges = [
            (_index(columns, w[0].bbox.x0 + _SNAP), _index(columns, w[-1].bbox.x1 - _SNAP))
            for w in words
            if w
        ]
        if any(first != last for first, last in edges):
            cells[max(edges[0][0], 0)].extend(line)
            continue
        for word, (column, _) in zip([w for w in words if w], edges, strict=True):
            space = word[-1]._replace(text=" ")
            cells[min(max(column, 0), len(cells) - 1)].extend([*word, space])
    return cells
