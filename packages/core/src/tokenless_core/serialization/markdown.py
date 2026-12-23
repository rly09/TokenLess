"""Compact Markdown with page markers.

Page numbers in markers are positions in the PDF file. The authoritative provenance is
`Block.page_number` / `Block.source_ids`; document text could imitate a marker.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from tokenless_core.models import Block, BlockType, OptimizedDocument

_BULLET = re.compile(r"^[•◦‣▪■●○]\s*", re.MULTILINE)
_LINE_SYNTAX = re.compile(r"^(#{1,6}\s|```|~~~|>)", re.MULTILINE)
_FENCE_RUN = re.compile(r"`{3,}")


def to_markdown(document: OptimizedDocument, *, page_markers: bool = True) -> str:
    parts = [f"> {note}" for note in document.running_text]
    for page in document.pages:
        if page_markers:
            parts.append(f"<!-- p{page.number} -->")
        if page.blocks:
            parts.append(render_blocks(page.blocks))
        if "OCR_REQUIRED" in page.warnings:
            parts.append(f"> [Page {page.number} is an image; its text was not extracted.]")
        elif "OCR_RECOMMENDED" in page.warnings:
            parts.append(
                f"> [Page {page.number} is mostly graphics; text in them was not extracted.]"
            )
    return "\n\n".join(parts) + "\n"


def render_blocks(blocks: Sequence[Block]) -> str:
    """Join blocks with blank lines, keeping the rows of one unruled table together."""
    text = ""
    previous: Block | None = None
    for block in blocks:
        if previous is not None:
            rows = previous.type is BlockType.ROWS and block.type is BlockType.ROWS
            text += "\n" if rows else "\n\n"
        text += render_block(block)
        previous = block
    return text


def render_block(block: Block) -> str:
    if block.type is BlockType.TABLE and block.table is not None:
        return _table(block.table)
    if block.type is BlockType.CODE:
        longest = max((len(run) for run in _FENCE_RUN.findall(block.text)), default=2)
        fence = "`" * (longest + 1)
        return f"{fence}\n{block.text}\n{fence}"
    if block.type is BlockType.HEADING:
        return f"{'#' * block.heading_level} {block.text}"
    text = _LINE_SYNTAX.sub(r"\\\1", block.text)
    return _BULLET.sub("- ", text)


def _table(rows: tuple[tuple[str, ...], ...]) -> str:
    rendered = ["|" + "|".join(cell.replace("|", "\\|") for cell in row) + "|" for row in rows]
    rendered.insert(1, "|" + "-|" * len(rows[0]))
    return "\n".join(rendered)
