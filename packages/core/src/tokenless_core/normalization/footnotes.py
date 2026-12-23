"""Find footnotes, give each note a block of its own, and connect it to its reference.

A note is small print at the foot of a column that starts with a marker. The marker alone proves
nothing (lists and table rows start with numbers too), so there must also be a rule above the
notes, or a raised reference to the marker in the text. Without evidence nothing changes.

Only references on the same page are sought. A note without one is kept, and its link says so.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import groupby
from typing import NamedTuple

from tokenless_core.models import BBox, Line, Page, Script, SourceBlock
from tokenless_core.normalization.geometry import enclosing, share_row
from tokenless_core.normalization.reading_order import figure_boxes, is_table

_SYMBOLS = "*\u2217\u2020\u2021\u00a7\u00b6"
_RAISED_DIGITS = str.maketrans(
    "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789"
)
_RAISED = re.compile(r"[\u2070\u00b9\u00b2\u00b3\u2074-\u2079]+")
_MARKER = re.compile(rf"\d{{1,3}}|[a-z]|[{_SYMBOLS}]{{1,3}}")
_PLAIN = re.compile(rf"(\d{{1,3}}|[{_SYMBOLS}]{{1,3}})(?:\s+(?=\S)|(?=[A-Z\u201c\"][a-z ]))")
_LONE = re.compile(rf"\d{{1,3}}|[{_SYMBOLS}]{{1,3}}")
_UNIT = re.compile(r"(?:^|[\s\d/(\u00b7])(?:[A-Za-z]|[kcm\u00b5n]m|kg|ft|in|Hz)$")
_YEAR = re.compile(r"(?:^|\D)(?:1[89]|20)\d\d$")
_SMALL = 0.95  # of the size of the body text
_RULE_GAP = 3.0  # em between the rule and the first line of the notes
_INDENT = 2.5  # em: notes of one zone start at about the same place
_MARKER_GAP = 3.0  # em between a marker and its note
_SAME_COLUMN = 40.0  # points
_LOWEST_RULE = 0.5  # of the page height: a rule above this is no sign of notes
_NOTE_GAP = 1.5  # em between the lines of notes, at most
_MIN_LETTERS = 4
_FOOTER = 0.92  # of the page height: page numbers may stand below the notes
_MAX_STEP = 3  # a missing number, for example because its marker was not recognised


class Note(NamedTuple):
    marker: str
    piece_id: str
    reference_line_ids: tuple[str, ...]


class _Start(NamedTuple):
    marker: str
    raised: bool


class _Zone(NamedTuple):
    lines: tuple[Line, ...]  # from the top down
    starts: dict[str, str]  # line id -> marker


def find_footnotes(
    page: Page, pieces: Sequence[SourceBlock], body_size: float
) -> tuple[list[SourceBlock], list[Note]]:
    """The pieces with one piece per note at the end, and the notes."""
    lines = [line for piece in pieces for line in piece.lines if line.horizontal]
    references = _references(lines)
    pieces, notes = _table_notes(page, pieces, references, body_size)
    below_tables = {note.piece_id for note in notes}
    taken = {line.id for piece in pieces if piece.id in below_tables for line in piece.lines}
    zones = _zones(page, pieces, lines, references, body_size, taken)
    if not zones:
        return list(pieces), notes
    owner = {line.id: piece.id for piece in pieces for line in piece.lines}
    in_zone = {line.id for zone in zones for line in zone.lines}
    body = []
    for piece in pieces:
        kept = tuple(line for line in piece.lines if line.id not in in_zone)
        if piece.table is not None or len(kept) == len(piece.lines):
            body.append(piece)
        elif kept:
            body.append(SourceBlock(piece.id, piece.page_number, enclosing(kept), kept))
    added: list[SourceBlock] = []
    for zone in zones:
        for marker, own in _divide(zone):
            name = f"{owner[own[0].id]}f{len(added)}"
            added.append(SourceBlock(name, page.number, enclosing(own), own))
            found = tuple(i for i in references.get(marker, ()) if i not in in_zone)
            notes.append(Note(marker, name, found))
    return body + added, notes


# --- markers --------------------------------------------------------------------------------


def _start(line: Line, lines: Sequence[Line]) -> _Start | None:
    """The marker at the start of a line, if there is one."""
    runs = [run for run in line.runs if run.text.strip()]
    if not runs:
        return None
    first = runs[0].text.strip()
    if runs[0].script is Script.SUPER:
        marker = first.rstrip(".)")
        return _Start(_plain(marker), True) if _MARKER.fullmatch(marker) and runs[1:] else None
    if (raised := _RAISED.match(first)) is not None:
        return _Start(_plain(raised[0]), True)
    text = line.text.strip()
    if (match := _PLAIN.match(text)) is not None:
        return _Start(_plain(match[1]), False)
    if _LONE.fullmatch(text) and any(
        other is not line and share_row(line, other) and other.bbox.x0 >= line.bbox.x1 - 1
        for other in lines
    ):
        return _Start(_plain(text), False)
    return None


def _plain(marker: str) -> str:
    return marker.translate(_RAISED_DIGITS).replace("\u2217", "*")


def _references(lines: Sequence[Line]) -> dict[str, list[str]]:
    """Raised markers after a word, by marker. Exponents are left out."""
    found: dict[str, list[str]] = {}
    for line in lines:
        before = ""
        for run in line.runs:
            text = run.text.strip()
            markers = []
            if run.script is Script.SUPER and before.strip() and not _is_base(before):
                markers = re.split(r"\s*,\s*", text)
            elif run.script is Script.NORMAL:
                markers = [
                    match[0]
                    for match in re.finditer(rf"{_RAISED.pattern}|(?<=\S)[{_SYMBOLS[2:]}]", text)
                    if not _is_base(before + text[: match.start()])
                    and (before + text[: match.start()]).strip()
                ]
            for marker in markers:
                if _MARKER.fullmatch(marker) or _RAISED.fullmatch(marker):
                    found.setdefault(_plain(marker), []).append(line.id)
            before += run.text
    return {marker: list(dict.fromkeys(ids)) for marker, ids in found.items()}


def _is_base(before: str) -> bool:
    """What stands before an exponent: a digit, a single letter, or a unit."""
    text = before.rstrip()
    if text != before and not text[-1:].isalnum():
        return False
    return not _YEAR.search(text) and (text[-1:].isdigit() or _UNIT.search(text) is not None)


# --- zones ----------------------------------------------------------------------------------


def _zones(
    page: Page,
    pieces: Sequence[SourceBlock],
    lines: Sequence[Line],
    references: dict[str, list[str]],
    body_size: float,
    taken: set[str],
) -> list[_Zone]:
    """The foot of each column, from the first note down."""
    in_table = {line.id for piece in pieces if is_table(piece) for line in piece.lines}
    tables = [piece.bbox for piece in pieces if piece.table is not None]
    small = [line for line in lines if line.font_size <= _SMALL * body_size]
    figures = figure_boxes(page, lines)
    zones: list[_Zone] = []
    used = set(taken)
    for line in sorted(small, key=lambda line: (line.bbox.y0, line.bbox.x0)):
        if line.id in used or line.id in in_table:
            continue
        start = _start(line, small)
        if start is None or any(_contains(box, line.bbox) for box in figures):
            continue
        rule = _rule_above(page, line, lines)
        if rule and not start.raised and not _is_likely_note(page, line):
            rule = None
        known = any(
            i not in used and i != line.id and _is_before(i, line, lines, body_size)
            for i in references.get(start.marker, ())
        )
        if not known and rule is None:
            continue
        free = [other for other in lines if other.id not in used]
        zone = _zone(page, line, start, rule, free, tables, body_size, references, figures)
        if zone is not None:
            zones.append(zone)
            used.update(member.id for member in zone.lines)
    # Side by side, the left column comes first, as in the text.
    return sorted(zones, key=lambda zone: round(zone.lines[0].bbox.x0 / _SAME_COLUMN))


def _is_likely_note(page: Page, line: Line) -> bool:
    """A plain number below a rule can also start a list of references, a table row or a footer."""
    in_lower_half = _LOWEST_RULE * page.height <= line.bbox.y0 <= _FOOTER * page.height
    wording = line.text.lstrip().lstrip("0123456789" + _SYMBOLS).lstrip()
    return in_lower_half and not wording[:1].islower()


def _is_before(line_id: str, note: Line, lines: Sequence[Line], body_size: float) -> bool:
    """A reference stands in larger text, not in another note."""
    line = next(line for line in lines if line.id == line_id)
    return line.font_size > note.font_size * 1.03 or line.font_size > _SMALL * body_size


def _rule_above(page: Page, line: Line, lines: Sequence[Line]) -> BBox | None:
    """A short rule above the line, with nothing but small print between them."""
    for rule in page.separators:
        distance = line.bbox.y0 - rule.y1
        near = -2.0 <= distance <= _RULE_GAP * line.font_size
        at_left = abs(rule.x0 - line.bbox.x0) <= _INDENT * line.font_size
        if near and at_left and rule.x1 - rule.x0 <= 0.6 * page.width:
            between = [x for x in lines if rule.y1 < _middle(x.bbox) < line.bbox.y0 - 1]
            if not any(_shares_column(x.bbox, line.bbox) for x in between):
                return rule
    return None


def _zone(
    page: Page,
    first: Line,
    start: _Start,
    rule: BBox | None,
    lines: Sequence[Line],
    tables: Sequence[BBox],
    body_size: float,
    references: dict[str, list[str]],
    figures: Sequence[BBox],
) -> _Zone | None:
    """Everything below the first note in its column, or nothing if that is not all small print."""
    column = first.bbox
    for line in sorted(lines, key=lambda line: line.bbox.x0):
        # The marker may be a line of its own. Text of the next column is further away.
        near = 0 <= line.bbox.x0 - column.x1 + 1 <= _MARKER_GAP * first.font_size
        if near and share_row(line, first):
            column = column._replace(x1=line.bbox.x1)
    if any(box.y0 > first.bbox.y0 and _shares_column(box, column) for box in tables):
        return None
    members = []
    ended = False
    for line in sorted(lines, key=lambda line: (line.bbox.y0, line.bbox.x0)):
        if _middle(line.bbox) < first.bbox.y0 or not _shares_column(line.bbox, column):
            continue
        if line.font_size > _SMALL * body_size or _is_footer(page, line, first):
            if line.bbox.y0 < _FOOTER * page.height and line.font_size > _SMALL * body_size:
                return None
            continue
        if line.id != first.id and any(_contains(box, line.bbox) for box in figures):
            if line.bbox.y0 >= _FOOTER * page.height:
                continue
            return None
        # Small print after a blank space is something else, unless it is the next note.
        gap = line.bbox.y0 - column.y1
        ended = ended or (gap > _NOTE_GAP * first.font_size and _start(line, lines) is None)
        if ended:
            continue
        column = column._replace(y1=max(column.y1, line.bbox.y1))
        members.append(line)
        column = column._replace(x0=min(column.x0, line.bbox.x0), x1=max(column.x1, line.bbox.x1))
    if not _is_wording("".join(line.text for line in members)):
        return None
    starts = {first.id: start.marker}
    previous = start
    for line in members:
        if line.id == first.id:
            continue
        following = _start(line, members)
        if following is None or abs(line.bbox.x0 - first.bbox.x0) > _INDENT * first.font_size:
            continue
        if following.raised < previous.raised:
            continue
        if _follows(previous.marker, following.marker) or (
            following.raised and following.marker in references
        ):
            starts[line.id] = following.marker
            previous = following
    return _Zone(tuple(members), starts)


def _is_wording(text: str) -> bool:
    """Notes are words. The numbers along an axis can look like a row of markers."""
    letters = sum(char.isalpha() for char in text)
    return letters >= _MIN_LETTERS and 2.5 * letters >= sum(not char.isspace() for char in text)


def _is_footer(page: Page, line: Line, first: Line) -> bool:
    """A page number or running title below the notes."""
    if line.bbox.y0 < _FOOTER * page.height or line.id == first.id:
        return False
    lone_number = line.text.strip().isdigit() and abs(line.bbox.x0 - first.bbox.x0) > line.font_size
    return lone_number or abs(line.font_size - first.font_size) > 0.15 * first.font_size


def _follows(marker: str, following: str) -> bool:
    if marker.isdigit() and following.isdigit():
        return 0 < int(following) - int(marker) <= _MAX_STEP
    if marker.isalpha() and following.isalpha():
        return 0 < ord(following) - ord(marker) <= _MAX_STEP
    return marker != following and not following.isalpha()


def _divide(zone: _Zone) -> list[tuple[str, tuple[Line, ...]]]:
    """One group of lines per note. Lines are in reading order: by row, then left to right."""
    rows: list[list[Line]] = []
    for line in zone.lines:
        if rows and share_row(rows[-1][0], line):
            rows[-1].append(line)
        else:
            rows.append([line])
    ordered = [line for row in rows for line in sorted(row, key=lambda line: line.bbox.x0)]
    number = 0
    keyed = []
    for line in ordered:
        number += line.id in zone.starts
        keyed.append((number, line))
    result = []
    for _, group in groupby(keyed, key=lambda item: item[0]):
        own = tuple(line for _, line in group)
        result.append((zone.starts.get(own[0].id, ""), own))
    return result


# --- notes below tables ---------------------------------------------------------------------


def _table_notes(
    page: Page,
    pieces: Sequence[SourceBlock],
    references: dict[str, list[str]],
    body_size: float,
) -> tuple[list[SourceBlock], list[Note]]:
    """Notes right below a table. They stay there, because they belong to the table."""
    result: list[SourceBlock] = []
    notes: list[Note] = []
    for piece in pieces:
        start = None if is_table(piece) else _start(piece.lines[0], piece.lines)
        first = piece.lines[0] if piece.lines else None
        if start is None or first is None or not first.horizontal:
            result.append(piece)
            continue
        table = _table_above(page, pieces, piece, first.font_size)
        found = _table_references(table, start.marker, references) if table else ()
        small = first.font_size <= _SMALL * body_size
        elsewhere = start.marker in references
        if table is None or not small or not (found or (start.raised and not elsewhere)):
            result.append(piece)
            continue
        lines = _until_gap(piece.lines)
        starts = {first.id: start.marker}
        for line in lines[1:]:
            following = _start(line, piece.lines)
            at_left = abs(line.bbox.x0 - first.bbox.x0) <= _INDENT * first.font_size
            if following and at_left and following.raised == start.raised:
                starts[line.id] = following.marker
        for number, (marker, own) in enumerate(_divide(_Zone(lines, starts))):
            name = f"{piece.id}t{number}"
            result.append(SourceBlock(name, piece.page_number, enclosing(own), own))
            notes.append(Note(marker, name, _table_references(table, marker, references)))
        if rest := piece.lines[len(lines) :]:
            result.append(SourceBlock(f"{piece.id}r", piece.page_number, enclosing(rest), rest))
    return result, notes


def _until_gap(lines: tuple[Line, ...]) -> tuple[Line, ...]:
    """The lines before a blank space, which separates a page footer from the notes."""
    for index in range(1, len(lines)):
        above, line = lines[index - 1].bbox, lines[index]
        if line.bbox.y0 - above.y1 > _NOTE_GAP * line.font_size:
            return lines[:index]
    return lines


def _table_above(
    page: Page, pieces: Sequence[SourceBlock], note: SourceBlock, size: float
) -> list[SourceBlock] | None:
    """The pieces of the table that ends just above the note."""
    above = [
        piece
        for piece in pieces
        if piece.id != note.id
        and _middle(piece.bbox) < note.bbox.y0
        and _shares_column(piece.bbox, note.bbox)
    ]
    near = [piece for piece in above if note.bbox.y0 - piece.bbox.y1 <= _RULE_GAP * size]
    if any(is_table(piece) for piece in near):
        return [piece for piece in above if is_table(piece)]
    for drawing in page.drawings:
        if drawing.ruled and abs(note.bbox.y0 - drawing.bbox.y1) <= _RULE_GAP * size:
            box = drawing.bbox
            return [p for p in pieces if box.y0 <= _middle(p.bbox) <= box.y1 and p.id != note.id]
    return None


def _table_references(
    table: Sequence[SourceBlock], marker: str, references: dict[str, list[str]]
) -> tuple[str, ...]:
    inside = {line.id for piece in table for line in piece.lines}
    found = [i for i in references.get(marker, ()) if i in inside]
    # The cells of a verified table are plain text, so a raised number is only known by the word
    # before it. The link names the table, not the cell.
    if marker:
        label = re.compile(rf"[^\W\d_]{{2}}\)?\s?{re.escape(marker)}\s*$")
        found += [
            piece.id
            for piece in table
            if piece.table is not None
            and any(label.search(cell) for row in piece.table for cell in row)
        ]
    return tuple(found)


def _middle(box: BBox) -> float:
    return (box.y0 + box.y1) / 2


def _contains(outer: BBox, inner: BBox) -> bool:
    x = (inner.x0 + inner.x1) / 2
    return outer.x0 <= x <= outer.x1 and outer.y0 <= _middle(inner) <= outer.y1


def _shares_column(first: BBox, second: BBox) -> bool:
    return min(first.x1, second.x1) - max(first.x0, second.x0) > 0
