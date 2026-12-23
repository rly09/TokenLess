from __future__ import annotations

from collections.abc import Iterable, Sequence

from tokenless_core.models import BBox, Line


def enclosing(lines: Iterable[Line]) -> BBox:
    return union([line.bbox for line in lines])


def share_row(first: Line, second: Line) -> bool:
    """True when two lines sit on the same visual row."""
    overlap = min(first.bbox.y1, second.bbox.y1) - max(first.bbox.y0, second.bbox.y0)
    smaller = min(first.bbox.y1 - first.bbox.y0, second.bbox.y1 - second.bbox.y0)
    return smaller > 0 and overlap >= 0.6 * smaller


def visual_rows(lines: Sequence[Line]) -> list[list[Line]]:
    """Group consecutive lines that share a row and run left to right."""
    rows: list[list[Line]] = []
    for line in lines:
        if rows and share_row(rows[-1][-1], line) and line.bbox.x0 >= rows[-1][-1].bbox.x0:
            rows[-1].append(line)
        else:
            rows.append([line])
    return rows


def union(boxes: Sequence[BBox]) -> BBox:
    return BBox(
        min(box.x0 for box in boxes),
        min(box.y0 for box in boxes),
        max(box.x1 for box in boxes),
        max(box.y1 for box in boxes),
    )
