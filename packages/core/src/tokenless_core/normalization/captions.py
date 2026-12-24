"""Find captions and the figures and tables that they describe.

A caption starts with a printed label ("Fig. 3:", "TABLE II"). A sentence that begins with such a
label is not a caption, so without a separator or a font of its own the text stays a paragraph.
Every figure and table is given to one caption at most. Nothing is moved or removed here.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from enum import Enum
from itertools import pairwise
from typing import NamedTuple

from tokenless_core.models import BBox, Line, Page, SourceBlock
from tokenless_core.normalization.geometry import enclosing, union, visual_rows
from tokenless_core.normalization.reading_order import is_prose, is_table

_LABEL = re.compile(
    r"\s*(?P<label>(?:(?:Supplementary|SUPPLEMENTARY|Extended Data)\s)?"
    r"(?P<kind>Fig(?:ure)?s?\b\.?|FIG(?:URE)?S?\b\.?|Table|TABLE|Chart|CHART|Exhibit|EXHIBIT"
    r"|Scheme|SCHEME)\s*"
    r"(?:[A-Z]{0,2}[.\-\u2013]?\d{1,3}(?:[.\-\u2013]\d{1,3})*[a-z]?|[IVXL]{1,6})(?![\w(]))"
    r"(?P<separator>\s*[.:|\u2014\u2013])?\s*(?P<rest>.*)",
    re.DOTALL,
)
_PANEL = re.compile(r"\s*\(?[a-z]\)")  # "(a) Before treatment", below a part of a figure
_LISTED = re.compile(r"\.{4,}|(?:\. ){4,}")  # dot leaders of a list of figures
_MAX_CAPTIONS = 60  # on one page; the search for targets is not made for more
_MIN_SHARE = 0.3  # of the narrower box: the caption and its target overlap sideways
_LABEL_GAP = 2.0  # em between a label on its own line and the title
_TITLE_GAP = 1.5  # em between the lines of a title that the parser left apart
_MAX_TITLE_ROWS = 6
_MAX_PANEL_ROWS = 3
_LINE_GAP = 0.35  # em between lines of one paragraph
_FULL = 0.85  # a caption goes on below a line that fills this share of its width
_CELL_GAP = 1.0  # em between the cells of a row
_MAX_GAP = 0.25  # of the page height, between a caption and its target
_MIN_CELLS = 4  # short lines in the place of a table, if the rows were not recognised
_MIN_CUT = 0.05  # of the page height: the visible part of a drawing that is cut
_INSIDE = 12.0  # points: axis labels just outside the drawn part of a figure


class Caption(NamedTuple):
    label: str
    kind: str
    piece_id: str
    target_bbox: BBox | None
    target_ids: tuple[str, ...]


class _Side(Enum):
    ABOVE = 0
    BELOW = 1


class _Label(NamedTuple):
    text: str
    kind: str
    strong: bool  # followed by a separator, or alone on its line
    rest: str


class _Target(NamedTuple):
    bbox: BBox
    ids: tuple[str, ...]
    drawings: frozenset[int]


def find_captions(
    page: Page, pieces: Sequence[SourceBlock], body_size: float
) -> tuple[list[SourceBlock], list[Caption]]:
    """The pieces, with each caption in a piece of its own, and what the captions belong to."""
    separate: list[SourceBlock] = []
    for piece in pieces:
        separate.extend(_split_caption(piece))
    merged = _join_titles(separate)
    found = [
        (piece, label)
        for index, piece in enumerate(merged)
        if (label := _caption_label(merged, index, body_size)) is not None
    ]
    if not found:
        return list(pieces), []
    if len(found) > _MAX_CAPTIONS:
        return merged, [Caption(x.text, x.kind, piece.id, None, ()) for piece, x in found]
    return merged, _with_targets(page, merged, found, body_size)


# --- captions -------------------------------------------------------------------------------


def _read_label(text: str) -> _Label | None:
    match = _LABEL.match(text)
    if match is None:
        return None
    rest = match["rest"].strip()
    kind = "table" if match["kind"].lower() == "table" else "figure"
    alone = text[match.end("label") :].lstrip(" ")[:1] in ("", "\n")
    strong = bool(match["separator"]) or alone
    return _Label(" ".join(match["label"].split()), kind, strong, rest)


def _split_caption(piece: SourceBlock) -> list[SourceBlock]:
    """Cut a caption out of a block that also holds other text, if the font shows where."""
    if piece.table is not None:
        return [piece]
    lines = piece.lines
    starts = [0]
    for index in range(1, len(lines)):
        label = _read_label(lines[index].text)
        if label and label.strong and not _same_size(lines[index - 1], lines[index]):
            starts.append(index)
    begin = starts[-1]
    label = _read_label(lines[begin].text)
    if label is not None and label.strong:
        # The caption ends where another size begins and stays. Single lines may differ, because
        # symbols and indices change the size that the parser reports.
        end = next((i for i in range(begin + 1, len(lines)) if _other_size(lines, begin, i)), None)
        if end is None and label.kind == "table":
            end = _first_table_line(lines[begin:])
            end = None if end is None else begin + end
        if end is not None:
            starts.append(end)
    if len(starts) == 1:
        return [piece]
    parts = [lines[a:b] for a, b in zip(starts, [*starts[1:], None], strict=True)]
    return [
        SourceBlock(f"{piece.id}c{number}", piece.page_number, enclosing(part), part)
        for number, part in enumerate(parts)
    ]


def _other_size(lines: Sequence[Line], begin: int, index: int) -> bool:
    """All lines from `index` on have another size than all lines of the caption before it."""
    return all(not _same_size(a, b) for a in lines[begin:index] for b in lines[index:]) and all(
        is_prose(line) for line in lines[index : index + 1]
    )


def _first_table_line(lines: Sequence[Line]) -> int | None:
    """Where the rows of a table begin that the parser did not separate from the title."""
    rows = visual_rows(lines)
    cells = [
        any(b.bbox.x0 - a.bbox.x1 > _CELL_GAP * a.font_size for a, b in pairwise(row))
        for row in rows
    ]
    for index in range(1, len(rows)):
        if cells[index]:
            if 2 * sum(cells[index:]) < len(rows) - index or len(rows) - index < 2:
                return None
            return sum(len(row) for row in rows[:index])
    return None


def _same_size(first: Line, second: Line) -> bool:
    return abs(first.font_size - second.font_size) <= 0.04 * first.font_size


def _join_titles(pieces: Sequence[SourceBlock]) -> list[SourceBlock]:
    """Join "TABLE I" with the title that is printed below or beside it."""
    result: list[SourceBlock] = []
    index = 0
    while index < len(pieces):
        piece = pieces[index]
        index += 1
        label = None if piece.table is not None else _read_label(_text(piece))
        if label is not None and label.strong and not label.rest:
            while index < len(pieces) and _is_title(piece, pieces[index], first=len(piece.lines)):
                following = pieces[index]
                lines = piece.lines + following.lines
                piece = SourceBlock(piece.id, piece.page_number, enclosing(lines), lines)
                index += 1
        elif label is not None and label.strong:
            while index < len(pieces) and _is_rest(piece, pieces[index]):
                lines = piece.lines + pieces[index].lines
                piece = SourceBlock(piece.id, piece.page_number, enclosing(lines), lines)
                index += 1
        result.append(piece)
    return result


def _is_rest(caption: SourceBlock, following: SourceBlock) -> bool:
    """The next lines of a caption that the parser cut, for example at an equation or indent."""
    if following.table is not None or _read_label(_text(following)):
        return False
    last, line = caption.lines[-1], following.lines[0]
    gap = line.bbox.y0 - last.bbox.y1
    left = min(caption.bbox.x0, following.bbox.x0)
    width = max(caption.bbox.x1, following.bbox.x1) - left
    return (
        last.horizontal
        and line.horizontal
        and is_prose(line)
        and _same_size(last, line)
        and last.bold == line.bold
        and -0.5 * last.font_size <= gap <= _LINE_GAP * last.font_size
        and last.bbox.x1 - left >= _FULL * width
    )


def _is_title(label: SourceBlock, following: SourceBlock, *, first: int) -> bool:
    if following.table is not None or is_table(following):
        return False
    if len(visual_rows(following.lines)) > _MAX_TITLE_ROWS or _read_label(_text(following)):
        return False
    last, line = label.lines[-1], following.lines[0]
    if not (last.horizontal and line.horizontal) or not any(c.isalpha() for c in _text(following)):
        return False
    size = max(last.font_size, line.font_size)
    if abs(last.font_size - line.font_size) > 0.35 * size:
        return False
    beside = abs(line.bbox.y1 - last.bbox.y1) <= 0.5 * size and line.bbox.x0 >= last.bbox.x1 - 1
    if beside and first == 1:
        return line.bbox.x0 - last.bbox.x1 <= _LABEL_GAP * size
    gap = line.bbox.y0 - last.bbox.y1
    limit = _LABEL_GAP if first == 1 else 0.3
    same_font = first == 1 or (last.font_size == line.font_size and last.bold == line.bold)
    return (
        same_font
        and -0.5 * size <= gap <= limit * size
        and _overlap(label.bbox, following.bbox) > _MIN_SHARE
    )


def _caption_label(pieces: Sequence[SourceBlock], index: int, body_size: float) -> _Label | None:
    piece = pieces[index]
    if piece.table is not None or not piece.lines[0].horizontal:
        return None
    text = _text(piece)
    label = _read_label(text)
    if label is None or _LISTED.search(text):
        return None
    if sum(_read_label(line.text) is not None for line in piece.lines) > 1 and _is_list(piece):
        return None
    first = piece.lines[0]
    own_font = _has_own_font(piece, body_size)
    starts_title = label.rest[:1].isupper() or not label.rest[:1].isalpha()
    if not label.strong and not (own_font and starts_title):
        return None
    if index and not own_font and _continues_sentence(pieces[index - 1], first):
        return None
    return label


def _has_own_font(piece: SourceBlock, body_size: float) -> bool:
    first = piece.lines[0]
    return first.bold or abs(first.font_size - body_size) >= 0.04 * body_size


def _is_list(piece: SourceBlock) -> bool:
    """Several strong labels in one block: a list of tables, not a caption."""
    labels = [label for line in piece.lines if (label := _read_label(line.text)) is not None]
    return sum(label.strong for label in labels) > 1


def _continues_sentence(previous: SourceBlock, first: Line) -> bool:
    """ "... is shown in" + "Figure 2. The filters ..." is a sentence that the parser cut."""
    if previous.table is not None:
        return False
    last = previous.lines[-1]
    return (
        is_prose(last)
        and last.text.rstrip()[-1:] not in ".:;!?"
        and abs(last.font_size - first.font_size) <= 0.02 * last.font_size
        and abs(last.bbox.x0 - first.bbox.x0) <= last.font_size
        and 0 <= first.bbox.y0 - last.bbox.y0 <= 2 * last.font_size
    )


# --- targets --------------------------------------------------------------------------------


def _with_targets(
    page: Page,
    pieces: Sequence[SourceBlock],
    found: Sequence[tuple[SourceBlock, _Label]],
    body_size: float,
) -> list[Caption]:
    ids = {piece.id for piece, _ in found}
    targets: dict[str, _Target] = {}
    taken: set[str] = set()
    drawn: set[int] = set()
    for kind, sides in (
        ("table", (_Side.BELOW, _Side.ABOVE)),
        ("figure", (_Side.ABOVE, _Side.BELOW)),
    ):
        captions = [piece for piece, label in found if label.kind == kind]
        search = _table_target if kind == "table" else _figure_target
        # A document sets its captions on one side, so the side that explains more goes first.
        matches = {
            side: [search(page, pieces, ids, piece, side, taken, drawn) for piece in captions]
            for side in sides
        }
        order = sorted(sides, key=lambda side: -sum(m is not None for m in matches[side]))
        for side in order:
            for piece in captions:
                if piece.id in targets:
                    continue
                target = search(page, pieces, ids, piece, side, taken, drawn)
                if target is not None:
                    targets[piece.id] = target
                    taken.update(target.ids)
                    drawn.update(target.drawings)
    for piece, label in found:
        # A table at the top of the next column follows its caption in reading order only.
        following = _next_piece(pieces, piece)
        wanted = label.kind == "table" and piece.id not in targets
        if wanted and following and is_table(following) and following.id not in taken:
            targets[piece.id] = _Target(following.bbox, (following.id,), frozenset())
        if label.kind == "figure" and piece.id not in targets and following is not None:
            # Some charts are drawn as a ruled table.
            near = _gap(piece.bbox, following.bbox) <= _LABEL_GAP * piece.lines[-1].font_size
            if following.table is not None and near and following.id not in taken:
                targets[piece.id] = _Target(following.bbox, (following.id,), frozenset())
    result = []
    for piece, label in found:
        if (
            label.kind == "table"
            and piece.id not in targets
            and not _has_own_font(piece, body_size)
        ):
            continue  # "Table 1-2. These rules are also shown in Table 1-2." is a sentence
        found_target = targets.get(piece.id)
        box = found_target.bbox if found_target else None
        target_ids = found_target.ids if found_target else ()
        result.append(Caption(label.text, label.kind, piece.id, box, target_ids))
    return result


def _next_piece(pieces: Sequence[SourceBlock], piece: SourceBlock) -> SourceBlock | None:
    index = next(i for i, other in enumerate(pieces) if other.id == piece.id)
    return pieces[index + 1] if index + 1 < len(pieces) else None


def _table_target(
    page: Page,
    pieces: Sequence[SourceBlock],
    captions: set[str],
    caption: SourceBlock,
    side: _Side,
    taken: set[str],
    drawn: set[int],
) -> _Target | None:
    """The rows nearest to the caption, up to the next running text or caption."""
    rows: list[SourceBlock] = []
    others: list[SourceBlock] = []
    for piece in _outwards(pieces, caption, side):
        reached = union([caption.bbox, *(p.bbox for p in [*rows, *others])])
        if _gap(reached, piece.bbox) > _MAX_GAP * page.height:
            break
        if piece.id in captions or piece.id in taken:
            break
        if is_table(piece):
            rows += [*others, piece]
            others = []
        elif _is_text(piece):
            break
        else:
            others.append(piece)
    if not rows and sum(len(piece.lines) for piece in others) >= _MIN_CELLS:
        rows = others
    if rows:
        box = union([piece.bbox for piece in rows])
        return _Target(box, tuple(piece.id for piece in rows), frozenset())
    # The rows may be an image, or lines that were not recognised as rows.
    return _figure_target(page, pieces, captions, caption, side, taken, drawn)


def _figure_target(
    page: Page,
    pieces: Sequence[SourceBlock],
    captions: set[str],
    caption: SourceBlock,
    side: _Side,
    taken: set[str],
    drawn: set[int],
) -> _Target | None:
    """The drawings between the caption and the next running text, with the text inside them."""
    limit = _barrier(pieces, captions, caption, side)
    chosen: list[int] = []
    for index, drawing in enumerate(page.drawings):
        box = drawing.bbox
        middle = (box.y0 + box.y1) / 2
        inside = (
            limit <= middle <= caption.bbox.y0
            if side is _Side.ABOVE
            else caption.bbox.y1 <= middle <= limit
        )
        if inside and index not in drawn and _overlap(box, caption.bbox) > _MIN_SHARE:
            chosen.append(index)
    chosen = _nearest_group([(i, page.drawings[i].bbox) for i in chosen], caption, page.height)
    if chosen:
        box = union([page.drawings[index].bbox for index in chosen])
    else:
        cut = _cut_drawing(page, caption, side, limit)
        if cut is None:
            return None
        box = cut
    ids = tuple(
        piece.id
        for piece in pieces
        if piece.id not in captions
        and piece.id not in taken
        and piece.table is None
        and not _is_text(piece)
        and _is_inside(piece.bbox, box)
    )
    return _Target(box, ids, frozenset(chosen))


def _cut_drawing(page: Page, caption: SourceBlock, side: _Side, limit: float) -> BBox | None:
    """The part between caption and text of a drawing that is larger than what can be seen.

    PDFs clip drawings, and the parser reports them unclipped.
    """
    top, bottom = (
        (limit, caption.bbox.y0)
        if side is _Side.ABOVE
        else (caption.bbox.y1, min(limit, page.height))
    )
    for drawing in page.drawings:
        box = drawing.bbox
        crosses = box.y0 < caption.bbox.y0 and box.y1 > caption.bbox.y1
        beyond = box.y0 < top - 1 if side is _Side.ABOVE else box.y1 > bottom + 1
        if not (crosses or beyond) or _overlap(box, caption.bbox) <= _MIN_SHARE:
            continue
        cut = box._replace(y0=max(box.y0, top), y1=min(box.y1, bottom))
        if cut.y1 - cut.y0 >= _MIN_CUT * page.height and _gap(cut, caption.bbox) <= _INSIDE * 2:
            return cut
    return None


def _nearest_group(
    drawings: list[tuple[int, BBox]], caption: SourceBlock, height: float
) -> list[int]:
    """Drawings that follow each other without a large gap, starting at the caption."""
    reached = caption.bbox
    chosen: list[int] = []
    for index, box in sorted(drawings, key=lambda item: _gap(caption.bbox, item[1])):
        if _gap(reached, box) > (0.5 * _MAX_GAP if chosen else _MAX_GAP) * height:
            break
        chosen.append(index)
        reached = union([reached, box])
    return chosen


def _barrier(
    pieces: Sequence[SourceBlock], captions: set[str], caption: SourceBlock, side: _Side
) -> float:
    for piece in _outwards(pieces, caption, side):
        if piece.id in captions or _is_text(piece) or piece.table is not None:
            return piece.bbox.y1 if side is _Side.ABOVE else piece.bbox.y0
    return 0.0 if side is _Side.ABOVE else float("inf")


def _outwards(
    pieces: Sequence[SourceBlock], caption: SourceBlock, side: _Side
) -> list[SourceBlock]:
    """Pieces above or below the caption that overlap with it sideways, nearest first."""
    box = caption.bbox
    beyond = [
        piece
        for piece in pieces
        if piece.id != caption.id
        and _overlap(piece.bbox, box) > _MIN_SHARE
        and (
            (piece.bbox.y0 + piece.bbox.y1) / 2 < box.y0
            if side is _Side.ABOVE
            else (piece.bbox.y0 + piece.bbox.y1) / 2 > box.y1
        )
    ]
    return sorted(beyond, key=lambda piece: _gap(box, piece.bbox))


def _is_text(piece: SourceBlock) -> bool:
    """Running text: at least two rows of prose, and not the cells of a table."""
    if piece.table is not None or is_table(piece):
        return False
    rows = visual_rows(piece.lines)
    prose = [row for row in rows if any(line.horizontal and is_prose(line) for line in row)]
    if _PANEL.match(piece.lines[0].text) and len(rows) <= _MAX_PANEL_ROWS:
        return False
    return len(prose) >= 2 and 2 * len(prose) >= len(rows)


# --- helpers --------------------------------------------------------------------------------


def _text(piece: SourceBlock) -> str:
    return "\n".join(line.text for line in piece.lines)


def _overlap(first: BBox, second: BBox) -> float:
    """Sideways overlap, as a share of the narrower box."""
    shared = min(first.x1, second.x1) - max(first.x0, second.x0)
    narrower = min(first.x1 - first.x0, second.x1 - second.x0)
    return shared / narrower if narrower > 0 else 0.0


def _gap(first: BBox, second: BBox) -> float:
    return max(first.y0 - second.y1, second.y0 - first.y1, 0.0)


def _is_inside(box: BBox, outer: BBox) -> bool:
    x, y = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
    return (
        outer.x0 - _INSIDE <= x <= outer.x1 + _INSIDE
        and outer.y0 - _INSIDE <= y <= outer.y1 + _INSIDE
    )
