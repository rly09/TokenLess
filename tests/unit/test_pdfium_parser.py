"""pypdfium2 adapter: corrections for PDFium behaviour, and geometry rules."""

from __future__ import annotations

from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from helpers import PARSER_CLASSES, draw_page
from phase0.parser_probes import text_probes
from tokenless_core import ingest, optimize, to_markdown
from tokenless_core.models import BBox
from tokenless_core.parsers import Parser, PdfiumParser
from tokenless_core.parsers._glyph_names import GlyphNames, name_to_text
from tokenless_core.parsers._pdfium_layout import (
    Glyph,
    Rule,
    Style,
    build_blocks,
    build_lines,
    find_tables,
)

PLAIN = Style("Times", bold=False, monospace=False)


def glyphs(text: str, x: float = 50, y: float = 100, size: float = 10) -> list[Glyph]:
    """Half-em wide characters; a space only moves the position, as in many real PDFs."""
    step = size / 2
    return [
        Glyph(
            char,
            BBox(x + index * step, y - 8, x + (index + 1) * step, y + 2),
            x + index * step,
            y,
            size,
            (1.0, 0.0),
            PLAIN,
        )
        for index, char in enumerate(text)
        if char != " "
    ]


def lines_of(items: list[Glyph]) -> list[str]:
    return [line.text for line, _ in build_lines(items, "l")]


def test_positioned_gaps_become_spaces_and_wide_gaps_new_lines() -> None:
    assert lines_of(glyphs("two words")) == ["two words"]
    assert lines_of([*glyphs("cell"), *glyphs("next", x=100)]) == ["cell", "next"]


def test_word_gap_hint_from_pdfium_is_used() -> None:
    items = glyphs("If") + glyphs("job", x=60)
    items[1] = items[1]._replace(space_after=True)
    assert lines_of(items) == ["If job"]


def test_superscript_and_subscript_stay_on_the_line() -> None:
    items = [*glyphs("x"), *glyphs("2", x=55, y=96, size=7), *glyphs("y", x=59)]
    ((line, _),) = build_lines(items, "l")
    assert [(run.text, run.script) for run in line.runs] == [
        ("x", "normal"),
        ("2", "super"),
        ("y", "normal"),
    ]
    items[1] = items[1]._replace(y=103)
    assert build_lines(items, "l")[0][0].runs[1].script == "sub"


@pytest.mark.parametrize(
    ("second", "blocks"),
    [
        (glyphs("below", y=112), 1),
        (glyphs("far below", y=120), 2),
        (glyphs("indented", x=70, y=112), 2),
        (glyphs("larger", y=112, size=14), 2),
        (glyphs("cell", x=200), 1),
    ],
)
def test_block_boundaries(second: list[Glyph], blocks: int) -> None:
    built = build_lines([*glyphs("first line"), *second], "l")
    assert len(build_blocks(built, 1)) == blocks


def grid(rows: list[float], columns: list[float]) -> list[Rule]:
    horizontal = [Rule(True, y, columns[0], columns[-1]) for y in rows]
    return horizontal + [Rule(False, x, rows[0], rows[-1]) for x in columns]


def test_closed_grid_is_a_table_and_open_grid_is_not() -> None:
    items = [*glyphs("ab", x=55, y=110), *glyphs("cd", x=105, y=130)]
    rules = grid([100, 120, 140], [50, 100, 150])
    ((bbox, cells),) = find_tables(rules, items)
    assert bbox == BBox(50, 100, 150, 140)
    assert cells == (("ab", ""), ("", "cd"))
    without_sides = [r for r in rules if r.horizontal or r.at not in (50, 150)]
    assert find_tables(without_sides, items) == [(bbox, cells)]
    without_top = [r for r in rules if not (r.horizontal and r.at == 100)]
    assert find_tables(without_top, items) == []
    assert find_tables(rules * 500, items) == []  # rule limit


def test_chart_grid_is_no_table_and_hidden_data_rows_are_split() -> None:
    rules = grid([100, 120, 160], [50, 100, 150])
    assert find_tables(rules, glyphs("ab", x=55, y=110)) == []  # nearly empty: a chart
    stacked = [
        glyph
        for row in range(3)
        for x in (55, 105)
        for glyph in glyphs("12", x=x, y=130 + 12 * row)
    ]
    header = [*glyphs("ab", x=55, y=110), *glyphs("cd", x=105, y=110)]
    ((_, cells),) = find_tables(rules, [*header, *stacked])
    assert cells == (("ab", "cd"), ("12", "12"), ("12", "12"), ("12", "12"))
    ((_, cells),) = find_tables(rules, [*header, *stacked[:8]])
    assert cells == (("ab", "cd"), ("12\n12", "12\n12"))  # two lines may be wrapped text


def test_figures_in_a_merged_cell_go_to_the_header_columns() -> None:
    header = [Rule(True, at, 50, 200) for at in (100, 120, 160)]
    sides = [Rule(False, x, 100, 160) for x in (50, 100, 200)]
    items = [*glyphs("a", x=55, y=110), *glyphs("b", x=105, y=110), *glyphs("c", x=155, y=110)]
    items += [*glyphs("d", x=55, y=140), *glyphs("12", x=105, y=140), *glyphs("34", x=155, y=140)]
    ((_, cells),) = find_tables([*header, *sides, Rule(False, 150, 100, 120)], items)
    assert cells == (("a", "b", "c"), ("d", "12", "34"))


def test_rule_above_a_total_is_not_a_cell_border() -> None:
    rules = [*grid([100, 120, 140], [50, 100, 150]), Rule(True, 130, 110, 140)]
    ((_, cells),) = find_tables(rules, [*glyphs("ab", x=55, y=110), *glyphs("cd", x=105, y=135)])
    assert cells == (("ab", ""), ("", "cd"))


@pytest.mark.parametrize("parser", PARSER_CLASSES)
def test_form_field_values_are_extracted(tmp_path: Path, parser: type[Parser]) -> None:
    path = tmp_path / "form.pdf"
    canvas = Canvas(str(path), pagesize=(600, 800), invariant=True)
    canvas.drawString(50, 700, "Total income")
    canvas.acroForm.textfield(name="income", value="48250", x=200, y=690, width=100, height=20)
    canvas.save()
    before = path.read_bytes()
    page = ingest(path, parser=parser()).pages[0]
    assert "Total income" in page.raw_text
    assert "48250" in page.raw_text
    assert path.read_bytes() == before


def test_ocr_text_layer_uses_wider_word_gap() -> None:
    items = [*glyphs("th"), *glyphs("e", x=62)]  # a gap of 0.2 em
    assert lines_of(items) == ["th e"]
    assert lines_of([item._replace(hidden=True) for item in items]) == ["the"]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("summationdisplay", "∑"),
        ("integraltext", "∫"),
        ("parenleftBigg", "("),
        ("braceleftbig7", "{"),
        ("angbracketleft", "⟨"),
        ("f_i", "fi"),
        ("Zbbb", "ℤ"),
        ("Ibbb", "𝕀"),
        ("logicaland", "∧"),
        ("parenlefttp", "⎛"),
        ("a78", None),  # a TeX bitmap font: the number is not evidence of the character
        ("g123", None),
    ],
)
def test_glyph_names(name: str, text: str | None) -> None:
    assert name_to_text(name) == text


def test_damaged_font_data_leaves_characters_unknown() -> None:
    assert GlyphNames(b"%PDF-1.4 broken").lookup(0, "CMEX10", 88) is None


def test_irregular_merged_area_is_rejected() -> None:
    rules = grid([100, 120, 140, 160], [50, 100, 150, 200])
    inner = [r for r in rules if r.at not in (120, 100) or (r.at == 100 and r.horizontal)]
    partial = [
        *inner,
        Rule(True, 120, 100, 200),  # missing above the first column
        Rule(False, 100, 100, 120),
        Rule(False, 100, 140, 160),  # missing in the middle row: an L-shaped area
    ]
    assert find_tables(partial, glyphs("a", x=55, y=110)) == []


def test_probes(tmp_path: Path) -> None:
    probes = text_probes(tmp_path, {"pypdfium2": PdfiumParser})
    results = {name: result["pypdfium2"] for name, result in probes.items()}
    for name in (
        "table_ruled",
        "table_merged_cell",
        "table_dashed_rules",
        "columns_2_interleaved",
        "landscape_lines_flow",
    ):
        assert results[name], name
    assert "offpage" not in results["hidden_text"]
    math = results["math_glyph_names"]
    # What PDFium cannot map must be visible, never a plausible wrong letter.
    assert math["correct"] + math["marked_unknown"] == math["of"]


def test_offpage_text_is_reported(tmp_path: Path) -> None:
    def draw(canvas: Canvas) -> None:
        canvas.drawString(100, 700, "visible")
        canvas.drawString(100, 2000, "hidden")

    page = draw_page(tmp_path, draw)
    assert page.raw_text == "visible"
    assert page.warnings == ("TEXT_OUTSIDE_PAGE_IGNORED",)


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_text_is_read_upright_on_any_page_rotation(tmp_path: Path, angle: int) -> None:
    def draw(canvas: Canvas) -> None:
        canvas.setPageRotation(angle)
        canvas.drawString(100, 500, "first line of text")
        canvas.drawString(100, 488, "second line of text")

    page = draw_page(tmp_path, draw)
    assert page.raw_text == "first line of text\nsecond line of text"
    assert all(line.horizontal for block in page.blocks for line in block.lines)


def test_line_end_hyphen_is_restored() -> None:
    fixtures = Path(__file__).resolve().parents[1] / "fixtures" / "phase0"
    document = ingest(fixtures / "research_two_column.pdf", parser=PdfiumParser())
    text = "\n".join(page.raw_text for page in document.pages)
    assert "\x02" not in text
    assert "-\n" in text
    assert "\x02" not in to_markdown(optimize(document))
