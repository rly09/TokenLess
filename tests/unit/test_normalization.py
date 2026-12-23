from __future__ import annotations

from collections import Counter

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import document, line, page
from tokenless_core import EngineConfig, optimize
from tokenless_core.config import FurnitureOptions
from tokenless_core.models import (
    BBox,
    Block,
    BlockType,
    Document,
    Line,
    LossClass,
    Page,
    Run,
    Script,
)
from tokenless_core.normalization.characters import clean_characters, collapse_spaces
from tokenless_core.normalization.furniture import detect_furniture
from tokenless_core.pipeline import is_accounted_for
from tokenless_core.serialization import render_blocks

WIDE = 500.0


def only_block(*lines: Line, extra: list[Line] | None = None) -> Block:
    """Optimize one page; `extra` supplies words or margins as separate context."""
    blocks = [list(lines)] + ([extra] if extra else [])
    result = optimize(document(page(1, *blocks)))
    assert not result.pages[0].fell_back
    return result.pages[0].blocks[0]


# --- characters -------------------------------------------------------------------------


def test_ligatures_are_expanded_but_meaningful_symbols_survive() -> None:
    assert clean_characters("e\ufb03cient \ufb01eld").text == "efficient field"
    # NFKC would turn these into "102", "12" and "um".
    for text in ("10\u00b2", "\u00bd", "\u00b5m", "\u2260", "\u2212 5"):
        assert clean_characters(text).text == text


@given(st.text())
def test_character_edits_are_fully_recorded(text: str) -> None:
    result = clean_characters(text)
    visible = Counter(char for char in text if not char.isspace())
    visible.update(char for char in result.inserted if not char.isspace())
    visible.subtract(char for char in result.removed if not char.isspace())
    after = Counter(char for char in result.text if not char.isspace())
    assert {k: v for k, v in visible.items() if v} == dict(after)


@given(st.text())
def test_cleanup_is_idempotent(text: str) -> None:
    once = collapse_spaces(clean_characters(text).text)
    assert collapse_spaces(clean_characters(once).text) == once


# --- line wrapping ----------------------------------------------------------------------


def test_soft_wraps_join_and_short_lines_do_not() -> None:
    joined = only_block(
        line("The value did not", y=200, width=WIDE), line("exceed 5 mg.", y=212, width=60)
    )
    assert joined.text == "The value did not exceed 5 mg."
    commands = only_block(
        line("ls -l /bin", y=200, width=50),
        line("make all", y=212, width=40),
        extra=[line("a long line that sets the margin", y=300, width=WIDE)],
    )
    assert commands.text == "ls -l /bin\nmake all"


def test_hyphen_is_removed_only_with_evidence() -> None:
    parts = (line("a trans-", y=200, width=WIDE), line("formation", y=212, width=50))
    evidence = [line("transformation", y=300)]
    assert only_block(*parts, extra=evidence).text == "a transformation"
    assert only_block(*parts).text == "a trans-formation"
    ligature = (line("is spec-", y=200, width=WIDE), line("i\ufb01ed", y=212, width=50))
    assert only_block(*ligature, extra=[line("speci\ufb01ed", y=300)]).text == "is specified"


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("range 10-", "20 mg", "range 10-20 mg"),
        ("strictly non-", "linear", "strictly non-linear"),
        ("a value of x -", "y holds", "a value of x - y holds"),
    ],
)
def test_ambiguous_hyphens_are_kept(first: str, second: str, expected: str) -> None:
    lines = (line(first, y=200, width=WIDE), line(second, y=212, width=50))
    context = [line("non-linear", y=300)]
    assert only_block(*lines, extra=context).text == expected


def test_list_items_do_not_merge() -> None:
    block = only_block(
        line("\u2022 first item", y=200, width=WIDE), line("\u2022 second item", y=212, width=WIDE)
    )
    assert block.type is BlockType.LIST
    assert render_blocks([block]) == "- first item\n- second item"


# --- block types ------------------------------------------------------------------------


def test_code_keeps_lines_and_indentation() -> None:
    block = only_block(
        line("if x:", x=50, y=200, width=30, mono=True),
        line("return 1", x=74, y=212, width=48, mono=True),
    )
    assert block.type is BlockType.CODE
    assert block.text == "if x:\n    return 1"


def test_aligned_cells_stay_on_their_row() -> None:
    block = only_block(
        line("Dose", x=50, y=200, width=30),
        line("5 mg", x=200, y=200, width=30),
        line("Limit", x=50, y=212, width=30),
        line("-2.5", x=200, y=212, width=30),
    )
    assert block.type is BlockType.ROWS
    assert block.text == "Dose | 5 mg\nLimit | -2.5"


def test_scripts_are_marked() -> None:
    runs = (
        Run("10", Script.NORMAL),
        Run("-3", Script.SUPER),
        Run(" x", Script.NORMAL),
        Run("i", Script.SUB),
    )
    item = Line("s", runs, BBox(50, 200, 90, 210), 10, False, False, True)
    assert only_block(item).text == "10^{-3} x_i"


# --- running headers and footers ----------------------------------------------------------


def furniture_pages(texts: list[str], *, y: float = 30, body_y: float = 200) -> Document:
    pages = [
        page(
            number,
            [line(text, y=y, name=f"h{number}")],
            [line(f"body {number}", y=body_y, name=f"b{number}")],
        )
        for number, text in enumerate(texts, start=1)
    ]
    return document(*pages)


def removed(doc: Document) -> set[str]:
    return set(detect_furniture(doc, FurnitureOptions()).line_ids)


def test_running_header_is_removed_once_kept_and_audited() -> None:
    result = optimize(furniture_pages(["CONFIDENTIAL draft"] * 4))
    assert result.running_text == ("Repeated on pages, first on p1: CONFIDENTIAL draft",)
    assert [block.text for p in result.pages for block in p.blocks] == [
        "body 1",
        "body 2",
        "body 3",
        "body 4",
    ]
    assert len(result.transformations) == 4
    assert all(t.loss_class is LossClass.REVERSIBLE for t in result.transformations)
    assert all(t.removed == "CONFIDENTIAL draft" for t in result.transformations)


def test_page_numbers_are_removed_and_label_offset_is_kept() -> None:
    assert removed(furniture_pages(["- 1 -", "- 2 -", "- 3 -"])) == {"h1", "h2", "h3"}
    offset = detect_furniture(furniture_pages(["14", "15", "16"]), FurnitureOptions())
    assert offset.running_text == ("Printed page number = PDF page +13",)


@pytest.mark.parametrize(
    "doc",
    [
        pytest.param(furniture_pages(["Total 10", "Total 25", "Total 13"]), id="changing-values"),
        pytest.param(furniture_pages(["Same", "Same"]), id="too-few-pages"),
        pytest.param(furniture_pages(["Same"] * 3 + ["x", "y", "z", "w"]), id="too-few-repeats"),
        pytest.param(furniture_pages(["Warning"] * 4, y=300, body_y=500), id="inside-body"),
        pytest.param(furniture_pages(["Dose | Lot"] * 4, y=60, body_y=74), id="touches-body"),
    ],
)
def test_ambiguous_repeats_are_kept(doc: Document) -> None:
    assert removed(doc) == set()


def test_repeated_lines_cannot_vouch_for_each_other() -> None:
    """A repeated table header and first row, followed by body rows that differ."""
    pages = [
        page(
            number,
            [line("Dose Lot", y=50, name=f"h{number}")],
            [line(f"Sample {number}", y=62, name=f"r{number}")],
            [line(f"value {number * number}", y=74, name=f"v{number}")],
        )
        for number in range(1, 6)
    ]
    assert removed(document(*pages)) == set()


def test_blank_pages_do_not_block_removal() -> None:
    pages = [
        page(number, [line("Title", y=30, name=f"h{number}")], [line(f"text {number}", y=300)])
        for number in range(1, 5)
    ]
    pages.append(page(5, [line("Title", y=30, name="h5")]))
    assert removed(document(*pages)) == {"h1", "h2", "h3", "h4", "h5"}


def test_odd_page_headers() -> None:
    texts = [f"Title{'' if number % 2 else chr(96 + number)}" for number in range(1, 9)]
    assert removed(furniture_pages(texts)) == {"h1", "h3", "h5", "h7"}


def test_removal_can_be_disabled() -> None:
    config = EngineConfig(furniture=FurnitureOptions(enabled=False))
    assert optimize(furniture_pages(["Header"] * 4), config).transformations == ()


# --- integrity ----------------------------------------------------------------------------


def test_unexplained_loss_falls_back_to_raw_text() -> None:
    good = page(1, [line("kept text")])
    broken = Page(1, 600, 800, "kept text NOT extracted", good.blocks, True, False)
    result = optimize(document(broken)).pages[0]
    assert result.fell_back
    assert result.blocks[0].text == "kept text NOT extracted"
    assert "INTEGRITY_FALLBACK" in result.warnings


def test_accounting_detects_loss_and_addition() -> None:
    assert is_accounted_for("a b", ["ab"], [])
    assert not is_accounted_for("a b", ["a"], [])
    assert not is_accounted_for("a", ["a", "b"], [])


words = st.text(st.characters(categories=["L", "N", "P", "S"]), min_size=1, max_size=12)


@given(st.lists(st.lists(words, min_size=1, max_size=6), min_size=1, max_size=8))
def test_arbitrary_text_is_preserved(rows: list[list[str]]) -> None:
    lines = [line(" ".join(row), y=100 + 12 * i, name=str(i)) for i, row in enumerate(rows)]
    result = optimize(document(page(1, lines)))
    assert not result.pages[0].fell_back
    assert is_accounted_for(
        result.source.pages[0].raw_text,
        [block.text for block in result.pages[0].blocks],
        result.transformations,
    )
