"""Columns, notes, captions and interrupted paragraphs, on pages built without a PDF."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from helpers import document, line, page
from tokenless_core import optimize
from tokenless_core.models import (
    BBox,
    BlockType,
    Drawing,
    Line,
    OptimizedPage,
    Page,
    Run,
    Script,
    SourceBlock,
)
from tokenless_core.normalization.paragraphs import split_paragraphs
from tokenless_core.normalization.reading_order import order_blocks
from tokenless_core.pipeline import is_accounted_for

FULL = "words that fill the whole width of a column"  # 43 characters


def column(x: float, count: int, *, top: float = 100, word: str = "", width: float = 160) -> Page:
    """Helper result: one block per column; `word` makes the lines of a column recognisable."""
    lines = [
        line(f"{word}{index} {FULL}", x=x, y=top + index * 12, width=width)
        for index in range(count)
    ]
    return page(1, lines)


def merged(*parts: Page) -> Page:
    blocks = [list(block.lines) for part in parts for block in part.blocks]
    return page(1, *blocks)


def interleaved(*columns: Page) -> Page:
    """The same lines, drawn row by row, as one block per line."""
    rows = zip(*(part.blocks[0].lines for part in columns), strict=True)
    return page(1, *([item] for row in rows for item in row))


def first_words(source: Page) -> str:
    texts = [item.text.split()[0][0] for block in order_blocks(source) for item in block.lines]
    return "".join(texts)


def with_reference(text: str, marker: str, *, x: float, y: float, size: float = 10) -> Line:
    base = line(text, x=x, y=y, size=size)
    return replace(base, runs=(Run(text, Script.NORMAL), Run(marker, Script.SUPER)))


def with_marker(marker: str, text: str, *, x: float, y: float, size: float = 10) -> Line:
    base = line(text, x=x, y=y, size=size)
    return replace(base, runs=(Run(marker, Script.SUPER), Run(text, Script.NORMAL)))


def only_page(source: Page) -> OptimizedPage:
    result = optimize(document(source)).pages[0]
    assert not result.fell_back
    return result


def texts(result: OptimizedPage, kind: BlockType) -> list[str]:
    return [block.text for block in result.blocks if block.type is kind]


# Columns


@pytest.mark.parametrize("starts", [(40, 220), (40, 220, 400)])
def test_columns_drawn_row_by_row_are_read_one_after_the_other(starts: tuple[float, ...]) -> None:
    columns = [column(x, 12, word=name) for x, name in zip(starts, "abc", strict=False)]
    assert first_words(interleaved(*columns)) == "".join(name * 12 for name in "abc"[: len(starts)])


def ragged(x: float, count: int, word: str) -> Page:
    """Entries of an index: few lines fill the column."""
    widths = [150, 100, 80, 95, 110, 90]
    lines = [
        line(f"{word}{n} entry of the index {n}", x=x, y=100 + n * 12, width=widths[n % 6])
        for n in range(count)
    ]
    return page(1, lines)


def test_ragged_columns_keep_the_order_in_which_they_are_drawn() -> None:
    """The first gutter is found, the second is not: the lines of an index are too short."""
    first = column(40, 24, word="a")
    second, third = ragged(220, 24, "b"), ragged(400, 24, "c")
    full = column(220, 10, top=400, word="d")  # makes the first gutter certain
    source = merged(first, column(40, 10, top=400, word="a"), second, full, third)
    assert first_words(source) == "a" * 34 + "b" * 24 + "d" * 10 + "c" * 24


def test_too_few_lines_are_no_column() -> None:
    source = interleaved(column(40, 5, word="a"), column(220, 5, word="b"))
    assert order_blocks(source) == source.blocks


def test_a_table_of_text_cells_is_read_row_by_row() -> None:
    blocks = []
    for row in range(8):
        top = 80 + row * 50
        blocks += [
            [line(f"a {FULL}", x=40, y=top + n * 12, width=160) for n in range(2)],
            [line(f"b {FULL}", x=320, y=top + n * 12, width=200) for n in range(3)],
        ]
    assert first_words(page(1, *blocks)) == "aabbb" * 8


def test_a_wide_line_divides_the_columns() -> None:
    top = [column(40, 10, word="a"), column(220, 10, word="b")]
    wide = page(1, [line("W " + FULL * 2, x=40, y=240, width=440)])
    below = [column(40, 10, top=270, word="c"), column(220, 10, top=270, word="d")]
    source = merged(interleaved(*top), wide, interleaved(*below))
    assert first_words(source) == "a" * 10 + "b" * 10 + "W" + "c" * 10 + "d" * 10


def test_a_figure_over_two_columns_does_not_cut_the_third() -> None:
    columns = [
        column(40, 36, top=130, word="a"),
        column(220, 20, top=130, word="b"),
        column(400, 26, top=58, word="c"),
    ]
    # The upper figure is beside the third column, and the lower one beside the first.
    figures = (BBox(40, 58, 380, 120), BBox(220, 380, 560, 560))
    drawings = tuple(Drawing(box, ruled=False) for box in figures)
    source = replace(merged(*columns), drawings=drawings)
    assert first_words(source) == "a" * 36 + "b" * 20 + "c" * 26


def test_a_footer_close_to_the_text_stays_below_all_columns() -> None:
    columns = [column(40, 12, word="a"), column(220, 12, word="b")]
    cells = [(40, 80, "F Publication of 2025"), (125, 40, "F Chapter"), (170, 120, "F Expenses")]
    footer = page(1, [line(text, x=x, y=246, width=width) for x, width, text in cells])
    assert first_words(merged(*columns, footer)) == "a" * 12 + "b" * 12 + "FFF"


def test_a_wide_caption_does_not_hide_the_columns_above_it() -> None:
    columns = [column(40, 30, word="a"), column(220, 14, word="b"), column(400, 14, word="c")]
    caption = [line("D " + FULL * 2, x=220, y=300 + n * 12, width=340) for n in range(6)]
    order = first_words(merged(*columns, page(1, caption)))
    assert order == "a" * 30 + "b" * 14 + "c" * 14 + "D" * 6


def test_a_short_heading_below_both_columns_does_not_join_the_left_one() -> None:
    top = [column(40, 10, word="a", width=250), column(310, 10, word="b", width=250)]
    heading = page(1, [line("Heading", x=40, y=240, bold=True)])
    below = [column(x, 12, top=270, word=n) for x, n in ((40, "c"), (220, "d"), (400, "e"))]
    source = merged(interleaved(*top), heading, interleaved(*below))
    order = first_words(source)
    assert order == "a" * 10 + "b" * 10 + "H" + "c" * 12 + "d" * 12 + "e" * 12


def test_the_halves_of_a_spread_are_read_one_after_the_other() -> None:
    left, right = column(40, 10, word="a"), column(700, 10, word="b")
    assert first_words(replace(interleaved(left, right), width=1200)) == "a" * 10 + "b" * 10


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.integers(0, 560),
            st.integers(0, 780),
            st.sampled_from(["1 a", "Table 1: b", "Fig. 2", FULL, FULL + ".", "x", "Heading"]),
            st.sampled_from([7, 10, 14]),
            st.booleans(),
        ),
        min_size=1,
        max_size=60,
    ),
    st.lists(st.tuples(st.integers(0, 500), st.integers(0, 700)), max_size=4),
)
def test_every_line_is_kept_once_whatever_the_layout(
    items: list[tuple[int, int, str, int, bool]], figures: list[tuple[int, int]]
) -> None:
    lines = [
        with_marker("1", text, x=x, y=y, size=size)
        if raised
        else line(text, x=x, y=y, size=size, name=f"n{index}")
        for index, (x, y, text, size, raised) in enumerate(items)
    ]
    lines = [replace(item, id=f"l{index}") for index, item in enumerate(lines)]
    source = page(1, *([item] for item in lines))
    drawings = tuple(Drawing(BBox(x, y, x + 90, y + 80), ruled=False) for x, y in figures)
    rules = tuple(BBox(x, y, x + 60, y) for x, y in figures)
    source = replace(source, drawings=drawings, separators=rules)
    result = optimize(document(source))
    assert not result.pages[0].fell_back
    used = Counter(item for block in result.pages[0].blocks for item in block.source_ids)
    assert used == Counter(item.id for item in lines)
    outputs = (block.text for block in result.pages[0].blocks)
    assert is_accounted_for(source.raw_text, outputs, result.transformations)
    known = {block.id for block in result.pages[0].blocks}
    for note in result.pages[0].footnotes:
        assert {note.block_id, *note.reference_ids} <= known
    for caption in result.pages[0].captions:
        assert {caption.block_id, *caption.target_ids} <= known


# Notes


BODY = [line(f"{n} {FULL}", x=40, y=100 + n * 12, width=200) for n in range(12)]


def test_a_note_leaves_the_text_and_names_its_reference() -> None:
    reference = with_reference("The claim was tested", "1", x=40, y=244)
    note = [with_marker("1", "See the annex.", x=40, y=740, size=7)]
    after = [line("The text goes on.", x=320, y=100)]
    result = only_page(page(1, [*BODY, reference], note, after))
    assert texts(result, BlockType.FOOTNOTE) == ["^1See the annex."]
    assert result.blocks[-1].type is BlockType.FOOTNOTE
    (link,) = result.footnotes
    assert (link.marker, link.reference_line_ids) == ("1", (reference.id,))
    assert link.reference_ids == (result.blocks[0].id,)


def test_a_rule_is_evidence_and_a_missing_reference_is_reported() -> None:
    note = [line("3 See the annex of the report.", x=40, y=700, size=7)]
    source = replace(page(1, BODY, note), separators=(BBox(40, 692, 100, 692),))
    (link,) = only_page(source).footnotes
    assert (link.marker, link.reference_ids) == ("3", ())


def test_small_numbered_text_without_evidence_is_no_note() -> None:
    result = only_page(page(1, BODY, [line("3 See the annex.", x=40, y=700, size=7)]))
    assert result.footnotes == ()


@pytest.mark.parametrize("before", ["area of 12 m", "about 10", "where x"])
def test_an_exponent_is_no_reference(before: str) -> None:
    power = with_reference(before, "2", x=40, y=244)
    note = [with_marker("2", "Not a note about powers.", x=40, y=740, size=7)]
    assert only_page(page(1, [*BODY, power], note)).footnotes == ()


def test_large_text_below_means_that_it_is_no_foot_of_a_column() -> None:
    reference = with_reference("The claim was tested", "1", x=40, y=244)
    small = [with_marker("1", "Small text in the middle.", x=40, y=400, size=7)]
    below = [line(FULL, x=40, y=430 + 12 * n, width=200) for n in range(3)]
    assert only_page(page(1, [*BODY, reference], small, below)).footnotes == ()


def test_a_note_below_a_table_stays_there() -> None:
    table = SourceBlock("t", 1, BBox(40, 300, 400, 360), table=(("Sum a", "4"), ("Rest", "5")))
    note = [with_marker("a", "Without the islands.", x=40, y=364, size=7)]
    source = page(1, BODY, note, [line(FULL, x=40, y=420, width=200)])
    raw = source.raw_text + "Sum a4Rest5"
    blocks = (source.blocks[0], table, *source.blocks[1:])
    result = only_page(replace(source, blocks=blocks, raw_text=raw))
    kinds = [block.type for block in result.blocks]
    assert kinds == ["paragraph", "table", "footnote", "paragraph"]
    assert result.footnotes[0].reference_ids == (result.blocks[1].id,)


# Captions


def figure(top: float) -> Drawing:
    return Drawing(BBox(40, top, 240, top + 100), ruled=False)


def test_a_caption_names_the_figure_and_the_text_in_it() -> None:
    label = [line("axis", x=60, y=360)]
    caption = [line("Fig. 1. A curve.", x=40, y=410)]
    source = replace(page(1, BODY, label, caption), drawings=(figure(300),))
    result = only_page(source)
    (link,) = result.captions
    assert (link.label, link.kind, link.target_bbox) == ("Fig. 1", "figure", figure(300).bbox)
    assert [b.text for b in result.blocks if b.id in link.target_ids] == ["axis"]


@pytest.mark.parametrize(
    "text",
    ["Figure 1 shows the curve.", "Fig. 2(a) is wider.", "Table 3 further lists the sites."],
)
def test_a_sentence_about_a_figure_is_no_caption(text: str) -> None:
    source = replace(page(1, BODY, [line(text, x=40, y=410)]), drawings=(figure(300),))
    assert only_page(source).captions == ()


def test_a_caption_without_a_figure_says_so() -> None:
    result = only_page(page(1, BODY, [line("Figure 1: A curve.", x=40, y=410)]))
    assert result.captions[0].target_bbox is None


def test_two_captions_do_not_share_a_figure() -> None:
    captions = [[line(f"Fig. {n}. Curve.", x=40, y=y)] for n, y in ((1, 410), (2, 560))]
    source = replace(page(1, BODY, *captions), drawings=(figure(300), figure(440)))
    boxes = [link.target_bbox for link in only_page(source).captions]
    assert boxes == [figure(300).bbox, figure(440).bbox]


def test_a_label_on_its_own_line_is_joined_with_the_title() -> None:
    rows = [line(cell, x=x, y=y) for y in (440, 455) for x, cell in ((40, "a"), (200, "7"))]
    parts = [line("TABLE II", x=100, y=410)], [line("Sites and staff", x=85, y=422)], rows
    result = only_page(page(1, BODY, *parts))
    assert texts(result, BlockType.CAPTION) == ["TABLE II Sites and staff"]
    assert result.captions[0].target_ids == (result.blocks[-1].id,)


def test_other_columns_do_not_come_between_a_caption_and_its_table() -> None:
    columns = [column(x, 10, word=name) for x, name in ((40, "a"), (220, "b"), (400, "c"))]
    caption = page(1, [line("Table 1. Sites.", x=40, y=235)])
    table = SourceBlock("t", 1, BBox(40, 255, 560, 300), table=(("Site", "4"), ("Rest", "5")))
    source = merged(columns[0], caption, *columns[1:])
    source = replace(
        source, blocks=(*source.blocks, table), raw_text=source.raw_text + "Site4Rest5"
    )
    kinds = [block.type for block in only_page(source).blocks]
    assert kinds == ["paragraph", "caption", "table"]  # the columns are one long paragraph


# Interrupted paragraphs


def split_paragraph(end: str, start: str) -> list[str]:
    """A paragraph that a column break may cut: the texts of the resulting blocks."""
    left = [line(FULL, x=40, y=100 + n * 12, width=200) for n in range(12)]
    left.append(line(end, x=40, y=244, width=200))
    right = [line(start, x=320, y=100, width=200)]
    right += [line(FULL, x=320, y=112 + n * 12, width=200) for n in range(12)]
    return [block.text.replace("\n", " ") for block in only_page(page(1, left, right)).blocks]


@pytest.mark.parametrize(
    ("end", "start", "blocks"),
    [
        ("which was the reason that the", "station had to be closed", 1),
        ("a report by the National Weather", "Service of the year before", 1),
        ("which was the reason to close.", "station names are in the annex", 2),
        ("which was the reason that the", "The next section describes it", 2),
        ("which was the reason that the", "1. The first item of a list", 2),
    ],
)
def test_only_unfinished_sentences_continue_in_the_next_column(
    end: str, start: str, blocks: int
) -> None:
    result = split_paragraph(end, start)
    assert len(result) == blocks
    if blocks == 1:
        assert f"{end} {start}" in result[0]


def test_a_paragraph_continues_behind_a_figure() -> None:
    first = [*BODY, line("which was the reason that the", x=40, y=244, width=200)]
    caption = [line("Fig. 1. A curve.", x=40, y=410, size=8)]
    rest = [line("station had to be closed early.", x=40, y=440, width=200)]
    result = only_page(replace(page(1, first, caption, rest), drawings=(figure(300),)))
    assert [block.type for block in result.blocks] == ["paragraph", "caption"]


def test_body_text_in_a_second_size_is_no_heading() -> None:
    small = [line(f"{n} {FULL}", x=40, y=100 + n * 10, size=8) for n in range(30)]
    larger = [line(f"{n} {FULL}", x=40, y=500 + n * 12, size=10) for n in range(5)]
    last = [line("One line in the larger size", x=40, y=600, size=10)]
    result = only_page(page(1, small, larger, last))
    assert texts(result, BlockType.HEADING) == []


def test_a_bold_title_in_the_size_of_running_text_is_a_heading() -> None:
    """As in the Federal Register: rules in 9 pt with bold titles, and most text in 8 pt."""
    small = [line(f"{n} {FULL}", x=40, y=100 + n * 10, size=8) for n in range(30)]
    larger = [line(f"{n} {FULL}", x=40, y=500 + n * 12, size=10) for n in range(5)]
    label = [line("ADDRESSES:", x=40, y=440, size=10, bold=True)]
    title = [
        line("Request To Update the Service Information", x=40, y=460, size=10, bold=True),
        line("to the Latest Revision", x=40, y=472, size=10, bold=True),
    ]
    plain = [line("One line in the larger size", x=40, y=600, size=10)]
    result = only_page(page(1, small, label, title, larger, plain))
    assert texts(result, BlockType.HEADING) == [
        "ADDRESSES:",
        "Request To Update the Service Information to the Latest Revision",
    ]
    assert {block.heading_level for block in result.blocks if block.type is BlockType.HEADING} == {
        1
    }


def test_long_bold_titles_do_not_make_their_size_running_text() -> None:
    """As in IRS Publication 15-T: a title of four lines outweighs the short ones."""
    body = [line(f"{n} {FULL}", x=40, y=300 + n * 12) for n in range(20)]
    long = [
        line(f"A long title {n} {FULL}", x=40, y=100 + n * 20, size=17, bold=True) for n in range(4)
    ]
    numbered = [
        line("6. Alternative Methods", x=40, y=220, size=17, bold=True),
        line("for Figuring Withholding", x=40, y=240, size=17, bold=True),
    ]
    result = only_page(page(1, long, numbered, body))
    assert "6. Alternative Methods for Figuring Withholding" in texts(result, BlockType.HEADING)


# Paragraphs with small indents


def parts(rows: list[tuple[str, float, float]], *, size: float = 10) -> list[int]:
    """Number of lines in each paragraph; a row is a text, its indent in em and its width."""
    lines = [
        line(text, x=40 + indent * size, y=100 + n * 12, width=width, size=size, name=f"n{n}")
        for n, (text, indent, width) in enumerate(rows)
    ]
    return [len(piece.lines) for piece in split_paragraphs(page(1, lines).blocks)]


OPEN = (f"and {FULL}", 0.0, 200.0)
END = ("which ends the sentence here.", 0.0, 120.0)


def start(indent: float, text: str = f"The {FULL}", width: float = 200) -> tuple[str, float, float]:
    return text, indent, width - indent * 10


@pytest.mark.parametrize("indent", [0.6, 0.75, 0.9, 1.0])
def test_a_small_indent_after_a_sentence_starts_a_paragraph(indent: float) -> None:
    assert parts([OPEN, OPEN, END, start(indent), OPEN, END]) == [3, 3]


def test_a_paragraph_may_start_on_the_last_line_of_a_column() -> None:
    assert parts([OPEN, OPEN, END, start(1)]) == [3, 1]


def test_a_ragged_line_counts_as_full_if_the_next_word_did_not_fit() -> None:
    long_word = ("internationalization of " + FULL, 0.0, 200.0)
    assert parts([OPEN, OPEN, END, start(1, width=170), long_word, END]) == [3, 3]
    assert parts([OPEN, OPEN, END, start(1, width=120), OPEN, END]) == [6]


@pytest.mark.parametrize(
    "rows",
    [
        [OPEN, OPEN, OPEN, start(1), OPEN, END],  # in mid-sentence
        [OPEN, OPEN, END, start(1, f"the {FULL}"), OPEN, END],  # lower case
        [OPEN, OPEN, END, start(0.3), OPEN, END],  # an inaccurate position
        [OPEN, OPEN, END, start(1), start(1), start(1), OPEN, OPEN],  # an indented passage
    ],
)
def test_weak_evidence_does_not_divide_a_paragraph(rows: list[tuple[str, float, float]]) -> None:
    assert parts(rows) == [len(rows)]


def test_references_with_hanging_indents_stay_whole() -> None:
    entry = (f"Author A. {FULL}.", 0.0, 200.0)
    rest = (f"Journal of {FULL}.", 1.0, 190.0)
    assert parts([entry, rest] * 6) == [12]


def test_a_larger_bold_heading_leaves_the_text_below_it() -> None:
    def pieces(text: str, following: str) -> list[str]:
        heading = line(text, x=40, y=84, size=11, bold=True, width=60)
        body = [line(f"{following} {FULL}", x=40, y=100 + n * 12, width=200) for n in range(5)]
        blocks = split_paragraphs(page(1, [heading, *body]).blocks)
        return [piece.lines[0].text.split()[0] for piece in blocks]

    assert pieces("Bias", "First") == ["Bias", "First"]
    assert pieces("95%", "percentage") == ["95%"], "a large number belongs to its label"


def test_a_table_is_not_divided() -> None:
    rows = []
    for n in range(9):
        indent = 8 if n % 3 == 2 else 0
        rows.append(line("The total of all regions", x=40 + indent, y=100 + n * 12, width=100))
        rows += [line("n.a.", x=x, y=100 + n * 12, width=20) for x in (180, 260)]
    assert len(split_paragraphs(page(1, rows).blocks)) == 1
