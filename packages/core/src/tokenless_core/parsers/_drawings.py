"""Group the images and drawn shapes of a page into regions, such as one chart or one table grid."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import product

from tokenless_core.models import BBox, Drawing

MAX_DRAWINGS = 500  # per page; also the limit that the parent process accepts
_CELL = 6.0  # points: shapes in the same or in neighbouring cells belong together
_MAX_CELLS = 200  # per side, so that huge pages stay cheap
_BACKGROUND = 0.5  # share of the page: a larger image or box lies behind the text
_WHOLE_PAGE = 0.8  # share of the page: frames and clipped drawings; the figure is unknown
_MIN_SIDE = 12.0  # points: smaller groups are bullets, icons and underlines


def group_drawings(
    shapes: Iterable[tuple[BBox, bool]], width: float, height: float
) -> tuple[Drawing, ...]:
    """Connected groups, from top to bottom. The flag of a shape says that it is a straight line
    or a plain box.

    The page is divided into cells and touching cells are joined. The cost depends on the page
    size and grows only linearly with the number of shapes, which a hostile file may choose.
    """
    if width <= 0 or height <= 0:
        return ()
    cell = max(_CELL, width / _MAX_CELLS, height / _MAX_CELLS)
    boxes = [
        (box, ruled)
        for shape, ruled in shapes
        if (box := _clip(shape, width, height)) is not None
        and _area(box) < _BACKGROUND * width * height
    ]
    group_of: dict[tuple[int, int], int] = {}
    filled = _filled_cells([box for box, _ in boxes], cell)
    for start in filled:
        if start in group_of:
            continue
        group_of[start] = number = len(group_of)
        queue = [start]
        for column, row in queue:  # grows while iterating
            for step in product((-1, 0, 1), repeat=2):
                key = (column + step[0], row + step[1])
                if key in filled and key not in group_of:
                    group_of[key] = number
                    queue.append(key)
    members: dict[int, list[tuple[BBox, bool]]] = {}
    for box, ruled in boxes:
        members.setdefault(group_of[_first_cell(box, cell)], []).append((box, ruled))
    groups = [
        Drawing(_union([box for box, _ in items]), all(ruled for _, ruled in items))
        for items in members.values()
    ]
    large = [
        item
        for item in groups
        if min(item.bbox.x1 - item.bbox.x0, item.bbox.y1 - item.bbox.y0) >= _MIN_SIDE
        and _area(item.bbox) < _WHOLE_PAGE * width * height
    ]
    if len(large) > MAX_DRAWINGS:
        return ()  # a drawing in many pieces; no single one is "the figure"
    return tuple(sorted(large, key=lambda item: (item.bbox.y0, item.bbox.x0, item.bbox)))


def _area(box: BBox) -> float:
    return (box.x1 - box.x0) * (box.y1 - box.y0)


def _clip(box: BBox, width: float, height: float) -> BBox | None:
    clipped = BBox(max(box.x0, 0.0), max(box.y0, 0.0), min(box.x1, width), min(box.y1, height))
    return clipped if clipped.x0 <= clipped.x1 and clipped.y0 <= clipped.y1 else None


def _first_cell(box: BBox, cell: float) -> tuple[int, int]:
    return int(box.x0 // cell), int(box.y0 // cell)


def _filled_cells(boxes: Sequence[BBox], cell: float) -> set[tuple[int, int]]:
    """Cells touched by any box. Each box changes four corners; running sums fill the inside."""
    corners: Counter[tuple[int, int]] = Counter()
    for box in boxes:
        (x0, y0), (x1, y1) = _first_cell(box, cell), (int(box.x1 // cell), int(box.y1 // cell))
        corners[x0, y0] += 1
        corners[x1 + 1, y0] -= 1
        corners[x0, y1 + 1] -= 1
        corners[x1 + 1, y1 + 1] += 1
    filled = set()
    size = _MAX_CELLS + 2
    above = [0] * size
    for row in range(size):
        running = 0
        for column in range(size):
            running += corners[column, row]
            above[column] += running
            if above[column] > 0:
                filled.add((column, row))
    return filled


def _union(boxes: Sequence[BBox]) -> BBox:
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return BBox(min(x0), min(y0), max(x1), max(y1))
