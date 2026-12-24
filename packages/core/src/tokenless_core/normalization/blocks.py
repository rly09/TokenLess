"""Turn ordered parser blocks into typed, normalized blocks with an audit trail."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from math import ceil

from tokenless_core.models import (
    BBox,
    Block,
    BlockType,
    Document,
    Line,
    LossClass,
    Page,
    Script,
    SourceBlock,
    Transformation,
)
from tokenless_core.normalization.characters import clean_characters, collapse_spaces
from tokenless_core.normalization.geometry import enclosing, visual_rows
from tokenless_core.normalization.reading_order import is_prose

BULLETS = frozenset("•◦‣▪■●○–*-")
_ITEM = re.compile(r"(?:[•◦‣▪■●○]|[-–*]\s|\(?\d{1,3}[.)]\s|\(?[a-zA-Z][.)]\s)")
_BROKEN_WORD = re.compile(r"([^\W\d_]+)-$")
_FIRST_WORD = re.compile(r"([^\W\d_]+)")
_WORDS = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
_SOFT_HYPHEN = "\u00ad"
_COLUMN_START = 3.0  # em: indented lines belong to the column too
_MIN_COLUMN = 8  # lines
_MIN_PARAGRAPH = 4  # lines; headings are shorter
_CELL_SEPARATOR = " | "


@dataclass(frozen=True, slots=True)
class DocumentStyle:
    """Document-wide evidence used for local decisions."""

    body_size: float
    heading_sizes: tuple[float, ...]  # largest first
    text_sizes: frozenset[float]  # heading sizes that running text has too: only bold is a heading
    words: frozenset[str]


@dataclass(slots=True)
class _Edits:
    """Collects exact character edits for one block."""

    page_number: int
    records: list[Transformation] = field(default_factory=list)

    def add(
        self,
        kind: str,
        sources: Iterable[Line],
        *,
        loss_class: LossClass = LossClass.LOSSLESS,
        removed: str = "",
        inserted: str = "",
    ) -> None:
        ids = tuple(line.id for line in sources)
        self.records.append(
            Transformation(kind, loss_class, self.page_number, ids, removed, inserted)
        )


def analyse_style(document: Document) -> DocumentStyle:
    sizes: Counter[float] = Counter()
    in_paragraphs: Counter[float] = Counter()
    with_titles: set[float] = set()
    words: set[str] = set()
    for page in document.pages:
        for block in page.blocks:
            if _is_bold_title(block.lines):
                with_titles.add(_rounded(block.lines[0].font_size))
            for line in block.lines:
                size = _rounded(line.font_size)
                sizes[size] += len(line.text)
                # Bold text is left out: a long title, or titles close together, are no paragraph.
                if len(block.lines) >= _MIN_PARAGRAPH and not line.bold:
                    in_paragraphs[size] += len(line.text)
                # Expand ligatures first, or "speci\ufb01ed" is no evidence for "specified".
                text = clean_characters(line.text).text
                words.update(word.lower() for word in _WORDS.findall(text))
    body = sizes.most_common(1)[0][0] if sizes else 10.0
    larger = [size for size in sizes if size >= 1.12 * body]
    # A document can have body text in two sizes. A size that is mostly used in long blocks is one.
    # Its headings can only be told from it if they are bold.
    running = frozenset(size for size in larger if 2 * in_paragraphs[size] >= sizes[size])
    headings = sorted((s for s in larger if s not in running or s in with_titles), reverse=True)
    return DocumentStyle(body, tuple(headings), running, frozenset(words))


def normalize_page(
    page: Page,
    ordered: Sequence[SourceBlock],
    skip: frozenset[str],
    style: DocumentStyle,
    kinds: Mapping[str, BlockType] | None = None,
) -> tuple[list[Block], list[Transformation]]:
    """`kinds` gives the type of pieces that were recognised by their place on the page."""
    known = kinds or {}
    blocks: list[Block] = []
    edits: list[Transformation] = []
    margins = _right_margins(ordered)
    for source in ordered:
        block_id = f"p{page.number}-n{len(blocks) + 1}"
        if source.table is not None:
            block, records = _table_block(source, source.table, block_id)
        else:
            lines = [line for line in source.lines if line.id not in skip]
            if not lines:
                continue
            kind = known.get(source.id)
            block, records = _text_block(lines, page.number, block_id, style, margins, kind)
        blocks.append(block)
        edits.extend(records)
    return blocks, edits


def _table_block(
    source: SourceBlock, table: tuple[tuple[str, ...], ...], block_id: str
) -> tuple[Block, list[Transformation]]:
    records = []
    rows = []
    for row in table:
        cells = []
        for cell in row:
            cleaned = clean_characters(cell)
            if cleaned.removed or cleaned.inserted:
                records.append(
                    Transformation(
                        "clean_characters",
                        LossClass.LOSSLESS,
                        source.page_number,
                        (source.id,),
                        cleaned.removed,
                        cleaned.inserted,
                    )
                )
            cells.append(collapse_spaces(cleaned.text.replace("\n", " ")))
        rows.append(tuple(cells))
    text = "\n".join("\t".join(row) for row in rows)
    block = Block(
        id=block_id,
        page_number=source.page_number,
        type=BlockType.TABLE,
        text=text,
        bbox=source.bbox,
        source_ids=(source.id,),
        table=tuple(rows),
    )
    return block, records


def _text_block(
    lines: list[Line],
    page_number: int,
    block_id: str,
    style: DocumentStyle,
    margins: dict[str, float],
    known: BlockType | None,
) -> tuple[Block, list[Transformation]]:
    edits = _Edits(page_number)
    rows = visual_rows(lines)
    kind, level = (known, 0) if known else classify(lines, rows, style)
    if kind is BlockType.CODE:
        text = _code_text(rows, edits)
    elif kind is BlockType.ROWS:
        rendered = [_CELL_SEPARATOR.join(_line_text(cell, edits) for cell in row) for row in rows]
        separators = "|" * sum(len(row) - 1 for row in rows)
        edits.add("mark_aligned_cells", lines, inserted=separators)
        text = "\n".join(rendered)
    else:
        single_line = kind in (BlockType.HEADING, BlockType.CAPTION)
        text = _flowing_text(rows, edits, style, margins, single_line=single_line)
    box: BBox = enclosing(lines)
    ids = tuple(line.id for line in lines)
    return Block(block_id, page_number, kind, text, box, ids, level), edits.records


def classify(
    lines: list[Line], rows: list[list[Line]], style: DocumentStyle
) -> tuple[BlockType, int]:
    if all(line.monospace for line in lines):
        return BlockType.CODE, 0
    if _is_aligned(rows):
        return BlockType.ROWS, 0
    text = " ".join(line.text for line in lines).strip()
    size = _rounded(max(line.font_size for line in lines))
    is_short = len(rows) <= 3 and len(text) <= 200 and any(char.isalpha() for char in text)
    if (
        is_short
        and size in style.heading_sizes
        and len({_rounded(x.font_size) for x in lines}) == 1
        and (size not in style.text_sizes or all(line.bold for line in lines))
    ):
        return BlockType.HEADING, min(style.heading_sizes.index(size) + 1, 4)
    is_bold_title = all(line.bold for line in lines) and len(rows) == 1 and text[-1:] not in ".,;:"
    if is_short and is_bold_title and size >= 0.98 * style.body_size:
        return BlockType.HEADING, min(len(style.heading_sizes) + 1, 4)
    if _ITEM.match(text):
        return BlockType.LIST, 0
    return BlockType.PARAGRAPH, 0


def _is_bold_title(lines: Sequence[Line]) -> bool:
    return (
        0 < len(lines) < _MIN_PARAGRAPH
        and all(line.bold for line in lines)
        and any(char.isalpha() for line in lines for char in line.text)
        and len({_rounded(line.font_size) for line in lines}) == 1
    )


def _is_aligned(rows: list[list[Line]]) -> bool:
    """Detect unruled tables: rows whose cells are separated by wide gaps."""
    wide_rows = 0
    widest = 0
    for row in rows:
        gaps = [
            right.bbox.x0 - left.bbox.x1 > 1.5 * left.font_size for left, right in pairwise(row)
        ]
        cells = sum(gaps) + 1
        if cells > 1 and not (cells == 2 and row[0].text.strip() in BULLETS):
            wide_rows += 1
            widest = max(widest, cells)
    return wide_rows >= 2 or widest >= 3


def _line_text(line: Line, edits: _Edits) -> str:
    parts = []
    marks = []
    for run in line.runs:
        stripped = run.text.strip()
        if run.script is Script.NORMAL or not stripped:
            parts.append(run.text)
            continue
        mark = "^" if run.script is Script.SUPER else "_"
        wrapped = f"{mark}{stripped}" if len(stripped) == 1 else f"{mark}{{{stripped}}}"
        marks.append(wrapped.replace(stripped, "", 1))
        parts.append(run.text.replace(stripped, wrapped, 1))
    if marks:
        edits.add("mark_sub_superscript", (line,), inserted="".join(marks))
    cleaned = clean_characters("".join(parts))
    if cleaned.removed or cleaned.inserted:
        edits.add("clean_characters", (line,), removed=cleaned.removed, inserted=cleaned.inserted)
    return collapse_spaces(cleaned.text)


def _code_text(rows: list[list[Line]], edits: _Edits) -> str:
    """Keep line breaks and indentation; both carry meaning in code."""
    left = min(line.bbox.x0 for row in rows for line in row)
    output = []
    for row in rows:
        first = row[0]
        raw = clean_characters("  ".join(line.text.rstrip() for line in row))
        if raw.removed or raw.inserted:
            edits.add("clean_characters", row, removed=raw.removed, inserted=raw.inserted)
        width = (first.bbox.x1 - first.bbox.x0) / max(len(first.text), 1)
        indent = round((first.bbox.x0 - left) / width) if width > 0 else 0
        output.append(" " * indent + raw.text.replace("\n", " "))
    return "\n".join(output)


def _flowing_text(
    rows: list[list[Line]],
    edits: _Edits,
    style: DocumentStyle,
    margins: dict[str, float],
    *,
    single_line: bool,
) -> str:
    text = ""
    previous: Line | None = None
    for row in rows:
        current = " ".join(_line_text(line, edits) for line in row)
        if previous is None:
            text = current
        elif not single_line and not _is_wrap(previous, row[0], current, margins):
            text += "\n" + current
        else:
            text = _join(text, current, (previous, row[0]), edits, style)
        previous = row[-1]
    if text.count(_SOFT_HYPHEN):
        edits.add(
            "remove_soft_hyphen",
            [line for row in rows for line in row],
            removed=_SOFT_HYPHEN * text.count(_SOFT_HYPHEN),
        )
        text = text.replace(_SOFT_HYPHEN, "")
    return text


def _is_wrap(previous: Line, following: Line, text: str, margins: dict[str, float]) -> bool:
    """A break is a soft wrap only if the next word would not have fitted on the line."""
    if _ITEM.match(text) or not previous.horizontal or not following.horizontal:
        return False
    if previous.text.rstrip().endswith(("-", _SOFT_HYPHEN)):
        return True
    first_word = text.split(" ", 1)[0]
    char_width = (following.bbox.x1 - following.bbox.x0) / max(len(following.text), 1)
    needed = char_width * (len(first_word) + 1)
    return previous.bbox.x1 + needed >= margins[previous.id] - 0.5 * char_width


def _join(
    text: str, following: str, lines: tuple[Line, Line], edits: _Edits, style: DocumentStyle
) -> str:
    if text.endswith(_SOFT_HYPHEN):
        return text + following  # the marker itself is removed and recorded later
    broken = _BROKEN_WORD.search(text)
    start = _FIRST_WORD.match(following)
    if broken is None or start is None:
        # "10-\n20" and "x -\ny": keep the hyphen, never guess.
        glue = "" if re.search(r"\w-$", text) else " "
        return text + glue + following
    joined = (broken.group(1) + start.group(1)).lower()
    hyphenated = f"{broken.group(1)}-{start.group(1)}".lower()
    if joined in style.words and hyphenated not in style.words:
        edits.add("join_hyphenated_word", lines, loss_class=LossClass.REVERSIBLE, removed="-")
        return text[:-1] + following
    # No evidence that the hyphen is typographic ("non-\nlinear"), so it stays.
    return text + following


def _right_margins(blocks: Sequence[SourceBlock]) -> dict[str, float]:
    """Right edge of the text column that each line belongs to.

    For prose, a column is the prose that begins near the same place. Otherwise, and if there is
    little of it, all lines that overlap horizontally count. The 90th percentile keeps a single
    overhanging line from moving the margin.
    """
    lines = [line for block in blocks for line in block.lines]
    prose = {line.id for line in lines if is_prose(line)}
    margins = {}
    for line in lines:
        beside = [
            other
            for other in lines
            if other.bbox.x0 < line.bbox.x1 and other.bbox.x1 > line.bbox.x0
        ]
        if line.id in prose:
            near = _COLUMN_START * line.font_size
            column = [
                other
                for other in beside
                if other.id in prose and abs(other.bbox.x0 - line.bbox.x0) <= near
            ]
            beside = column if len(column) >= _MIN_COLUMN else beside
        edges = sorted(other.bbox.x1 for other in beside)
        percentile = edges[ceil(0.9 * (len(edges) - 1))] if edges else line.bbox.x1
        margins[line.id] = max(percentile, line.bbox.x1)
    return margins


def _rounded(size: float) -> float:
    return round(size * 2) / 2
