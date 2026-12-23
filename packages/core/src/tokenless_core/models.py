"""Canonical document model shared by every stage. All types are immutable."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import NamedTuple


class BBox(NamedTuple):
    x0: float
    y0: float
    x1: float
    y1: float


class BlockType(StrEnum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST = "list"
    TABLE = "table"  # ruled table with verified cell content
    ROWS = "rows"  # aligned text without rules; column meaning is not asserted
    CODE = "code"
    CAPTION = "caption"
    FOOTNOTE = "footnote"  # also a note below a table


class LossClass(StrEnum):
    LOSSLESS = "lossless"
    REVERSIBLE = "reversible"
    LOSSY = "lossy"


class Script(StrEnum):
    NORMAL = "normal"
    SUPER = "super"
    SUB = "sub"


class Run(NamedTuple):
    """Consecutive characters on a line that share a baseline."""

    text: str
    script: Script


@dataclass(frozen=True, slots=True)
class Line:
    id: str
    runs: tuple[Run, ...]
    bbox: BBox
    font_size: float
    bold: bool
    monospace: bool
    horizontal: bool

    @property
    def text(self) -> str:
        return "".join(run.text for run in self.runs)


@dataclass(frozen=True, slots=True)
class SourceBlock:
    """A parser block: either text lines or a verified table."""

    id: str
    page_number: int
    bbox: BBox
    lines: tuple[Line, ...] = ()
    table: tuple[tuple[str, ...], ...] | None = None


class Drawing(NamedTuple):
    """A connected group of images and drawn shapes."""

    bbox: BBox
    ruled: bool  # only straight lines and boxes: a table, a frame, or a simple chart


@dataclass(frozen=True, slots=True)
class Page:
    number: int  # 1-indexed position in the file, not the printed page label
    width: float
    height: float
    raw_text: str
    blocks: tuple[SourceBlock, ...]
    has_text: bool
    has_images: bool
    warnings: tuple[str, ...] = ()
    drawings: tuple[Drawing, ...] = ()
    separators: tuple[BBox, ...] = ()  # horizontal rules, such as the one above footnotes

    @property
    def requires_ocr(self) -> bool:
        return not self.has_text and self.has_images


@dataclass(frozen=True, slots=True)
class Document:
    content_hash: str
    size_bytes: int
    parser: str
    pages: tuple[Page, ...]

    @property
    def pages_requiring_ocr(self) -> tuple[int, ...]:
        """Pages that are images without any text. Their content is missing from every output."""
        return tuple(page.number for page in self.pages if page.requires_ocr)


@dataclass(frozen=True, slots=True)
class Transformation:
    """Audit record.

    `removed` and `inserted` are exact, so for every page the non-whitespace characters
    satisfy: source + inserted - removed == output. They contain document text and must
    never be logged.
    """

    type: str
    loss_class: LossClass
    page_number: int
    source_ids: tuple[str, ...]
    removed: str = ""
    inserted: str = ""


@dataclass(frozen=True, slots=True)
class Block:
    """A normalized block with provenance to parser lines or blocks."""

    id: str
    page_number: int
    type: BlockType
    text: str
    bbox: BBox
    source_ids: tuple[str, ...]
    heading_level: int = 0
    table: tuple[tuple[str, ...], ...] | None = None


@dataclass(frozen=True, slots=True)
class FootnoteLink:
    """Connects a note to the blocks that refer to it on the same page."""

    marker: str  # empty for the rest of a note that began on an earlier page
    block_id: str
    reference_ids: tuple[str, ...]  # blocks; empty if no reference was found
    reference_line_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CaptionLink:
    """Connects a caption to the figure or table that it describes on the same page."""

    label: str  # as printed, for example "Fig. 3" or "TABLE II"
    kind: str  # "figure" or "table"
    block_id: str
    target_bbox: BBox | None  # None if no figure or table was found nearby
    target_ids: tuple[str, ...]  # blocks: the table, or the text inside the figure


@dataclass(frozen=True, slots=True)
class OptimizedPage:
    number: int
    blocks: tuple[Block, ...]
    warnings: tuple[str, ...]
    footnotes: tuple[FootnoteLink, ...] = ()
    captions: tuple[CaptionLink, ...] = ()
    # True when the integrity check failed and the raw parser text was kept instead.
    fell_back: bool = False


@dataclass(frozen=True, slots=True)
class OptimizedDocument:
    source: Document
    pages: tuple[OptimizedPage, ...]
    transformations: tuple[Transformation, ...]
    # One copy of each running header/footer that carried words.
    running_text: tuple[str, ...]
    optimizer_version: str
    config_fingerprint: str
