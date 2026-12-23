"""Grouping of drawn shapes into regions, also for shapes that a hostile file chooses."""

from __future__ import annotations

import time

from hypothesis import given, settings
from hypothesis import strategies as st

from tokenless_core.models import BBox, Drawing
from tokenless_core.parsers._drawings import MAX_DRAWINGS, group_drawings

WIDTH, HEIGHT = 600.0, 800.0


def group(*shapes: tuple[BBox, bool]) -> tuple[Drawing, ...]:
    return group_drawings(shapes, WIDTH, HEIGHT)


def test_touching_shapes_are_one_drawing_and_distant_ones_are_two() -> None:
    axis, curve = BBox(100, 100, 200, 101), BBox(102, 40, 190, 98)
    other = BBox(100, 300, 200, 380)
    assert group((axis, True), (curve, False), (other, True)) == (
        Drawing(BBox(100, 40, 200, 101), ruled=False),
        Drawing(other, ruled=True),
    )


def test_small_marks_and_backgrounds_are_no_drawings() -> None:
    bullet, underline = BBox(50, 50, 55, 55), BBox(50, 90, 250, 91)
    background = BBox(0, 0, WIDTH, HEIGHT)
    assert group((bullet, False), (underline, True), (background, False)) == ()


def test_shapes_outside_the_page_are_cut() -> None:
    assert group((BBox(500, 700, 9e9, 9e9), False)) == (
        Drawing(BBox(500, 700, WIDTH, HEIGHT), ruled=False),
    )
    assert group((BBox(-90, -90, -10, -10), False)) == ()


def test_a_page_without_size_has_no_drawings() -> None:
    assert group_drawings([(BBox(0, 0, 50, 50), False)], 0.0, HEIGHT) == ()


def test_too_many_drawings_are_left_out() -> None:
    shapes = [
        (BBox(x, y, x + 13, y + 13), False) for x in range(0, 6000, 30) for y in range(0, 6000, 30)
    ]
    assert len(shapes) > MAX_DRAWINGS
    assert group_drawings(shapes, 6000, 6000) == ()


def test_many_large_shapes_take_little_time() -> None:
    shapes = [(BBox(i % 50, i % 70, 300 + i % 50, 400 + i % 70), False) for i in range(50_000)]
    start = time.perf_counter()
    assert len(group(*shapes)) == 1
    assert time.perf_counter() - start < 5


COORDINATE = st.floats(-1e6, 1e6)


@settings(max_examples=100, deadline=None)
@given(
    st.lists(st.tuples(COORDINATE, COORDINATE, COORDINATE, COORDINATE), max_size=30),
    st.sampled_from([1.0, 600.0, 14_400.0]),
)
def test_drawings_stay_on_the_page(
    corners: list[tuple[float, float, float, float]], side: float
) -> None:
    shapes = [(BBox(min(a, c), min(b, d), max(a, c), max(b, d)), False) for a, b, c, d in corners]
    for drawing in group_drawings(shapes, side, side):
        box = drawing.bbox
        assert 0 <= box.x0 <= box.x1 <= side
        assert 0 <= box.y0 <= box.y1 <= side
