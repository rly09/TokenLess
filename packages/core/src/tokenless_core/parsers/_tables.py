"""Table placement shared by parser adapters."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from tokenless_core.models import BBox, Line, SourceBlock

Cells = tuple[tuple[str, ...], ...]


def place_tables(
    blocks: list[SourceBlock],
    candidates: Iterable[tuple[BBox, Cells]],
    page_number: int,
    warnings: list[str],
) -> list[SourceBlock]:
    """Replace text lines with a table only if its cells hold exactly the same characters."""
    for table_index, (bbox, rows) in enumerate(candidates):
        if len(rows) < 2 or len(rows[0]) < 2:
            continue
        inside = {
            line.id for block in blocks for line in block.lines if _center_inside(line.bbox, bbox)
        }
        covered = "".join(
            line.text for block in blocks for line in block.lines if line.id in inside
        )
        if not inside or _characters(covered) != _characters("".join("".join(r) for r in rows)):
            warnings.append("TABLE_NOT_VERIFIED")
            continue
        table = SourceBlock(f"p{page_number}-t{table_index}", page_number, bbox, table=rows)
        blocks = _replace_lines(blocks, inside, table)
    return blocks


def _replace_lines(
    blocks: list[SourceBlock], removed: set[str], table: SourceBlock
) -> list[SourceBlock]:
    result: list[SourceBlock] = []
    placed = False
    for block in blocks:
        kept = tuple(line for line in block.lines if line.id not in removed)
        touched = len(kept) != len(block.lines)
        above = tuple(line for line in kept if line.bbox.y0 < table.bbox.y0)
        below = tuple(line for line in kept if line.bbox.y0 >= table.bbox.y0)
        if not touched:
            result.append(block)
            continue
        if above:
            result.append(SourceBlock(block.id, block.page_number, enclosing(above), above))
        if not placed:
            result.append(table)
            placed = True
        if below:
            result.append(SourceBlock(f"{block.id}x", block.page_number, enclosing(below), below))
    return result


def enclosing(lines: tuple[Line, ...]) -> BBox:
    return BBox(
        min(line.bbox.x0 for line in lines),
        min(line.bbox.y0 for line in lines),
        max(line.bbox.x1 for line in lines),
        max(line.bbox.y1 for line in lines),
    )


def _center_inside(inner: BBox, outer: BBox) -> bool:
    x, y = (inner.x0 + inner.x1) / 2, (inner.y0 + inner.y1) / 2
    return outer.x0 <= x <= outer.x1 and outer.y0 <= y <= outer.y1


def _characters(text: str) -> Counter[str]:
    return Counter(char for char in text if not char.isspace())
