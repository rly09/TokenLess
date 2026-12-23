from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from tokenless_core.models import BlockType


class Span(NamedTuple):
    """Part of one block. `start` and `end` are offsets in the Markdown of that block."""

    block_id: str
    page_number: int
    kind: BlockType
    start: int
    end: int
    text: str
    # A caption or table header that another chunk also has, repeated to keep a part readable.
    repeated: bool = False


@dataclass(frozen=True, slots=True)
class Chunk:
    order: int  # position in the document; neighbours differ by one
    heading_path: tuple[str, ...]
    spans: tuple[Span, ...]
    notes: tuple[Span, ...] = ()  # footnotes that the text refers to

    @property
    def id(self) -> str:
        return f"c{self.order}"

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(sorted({span.page_number for span in (*self.spans, *self.notes)}))

    @property
    def search_text(self) -> str:
        """What retrieval sees: the section names, the text and its notes."""
        path = [title for title in self.heading_path if title not in self.text]
        return "\n".join([*path, self.text, *(note.text for note in self.notes)])

    @property
    def text(self) -> str:
        return join_spans(self.spans)


def join_spans(spans: tuple[Span, ...] | list[Span]) -> str:
    """Join spans as the Markdown renderer joins blocks."""
    text = ""
    previous: Span | None = None
    for span in spans:
        if previous is not None:
            text += separator(previous, span)
        text += span.text
        previous = span
    return text


def separator(previous: Span, span: Span) -> str:
    if span.block_id == previous.block_id:
        if span.start <= previous.end:
            return ""
        tabular = span.kind in (BlockType.TABLE, BlockType.CODE)
        return "\n" if tabular else " "
    both_rows = previous.kind is BlockType.ROWS and span.kind is BlockType.ROWS
    return "\n" if both_rows else "\n\n"
