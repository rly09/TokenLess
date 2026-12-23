"""The four differences from PyMuPDF that ADR-008 accepts, as small generated PDFs.

They fix the intended behaviour, so that a later change cannot widen an exception unnoticed.
`tests/corpus/test_real_documents.py` checks the real documents when they are available.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from helpers import draw_page, pdf_from_objects, stream
from tokenless_core import ingest, optimize, to_markdown

INVISIBLE = 3


def bitmap_font_pdf(path: Path) -> Path:
    """Two pages. The second uses a TeX-style bitmap font: glyph `a78` says nothing about ℕ."""
    glyph = (
        b"500 0 0 0 500 700 d1 500 0 0 700 0 0 cm "
        b"BI /W 8 /H 8 /IM true /BPC 1 ID \x3c\x66\x66\x5a\x5a\x66\x66\x3c EI"
    )
    font = (
        b"<</Type/Font/Subtype/Type3/FontBBox[0 0 500 700]/FontMatrix[.001 0 0 .001 0 0]"
        b"/FirstChar 78/LastChar 78/Widths[500]/Encoding<</Type/Encoding/Differences[78/a78]>>"
        b"/CharProcs<</a78 8 0 R>>/Resources<<>>>>"
    )
    page = (
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
        b"/Resources<</Font<</F1 7 0 R/F2 9 0 R>>>>>>"
    )
    return pdf_from_objects(
        path,
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R 4 0 R]/Count 2>>",
        page % 5,
        page % 6,
        stream(b"BT /F1 10 Tf 72 700 Td (A readable page.) Tj ET"),
        stream(b"BT /F1 10 Tf 72 700 Td (Let n be in ) Tj /F2 10 Tf (N) Tj /F1 10 Tf (.) Tj ET"),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        stream(glyph),
        font,
    )


def test_1_bitmap_glyph_is_marked_unknown_and_never_guessed(tmp_path: Path) -> None:
    """arXiv 2109.03204. The code is `N`, which is right there and wrong in other fonts."""
    document = ingest(bitmap_font_pdf(tmp_path / "bitmap.pdf"))
    assert [page.warnings for page in document.pages] == [(), ("UNMAPPED_CHARACTERS",)]
    assert document.pages[1].raw_text == "Let n be in \ufffd."
    result = optimize(document)
    assert not any(page.fell_back for page in result.pages)
    assert result.pages[1].warnings == ("UNMAPPED_CHARACTERS",)
    (block,) = result.pages[1].blocks
    assert (block.page_number, block.text) == (2, "Let n be in \ufffd.")
    assert to_markdown(result).endswith("<!-- p2 -->\n\nLet n be in \ufffd.\n")


def test_2_differentials_stay_one_word(tmp_path: Path) -> None:
    """arXiv 2405.05394. `dt` is set without a gap; its HTML version writes `d t`."""

    def draw(canvas: Canvas) -> None:
        # TeX sets every letter on its own, with a thin space (1/6 em) before the differential.
        x = 100.0
        for text, font, gap in (
            ("E", "Times-Italic", 0),
            ("(", "Times-Roman", 0),
            ("t", "Times-Italic", 0),
            (")", "Times-Roman", 0),
            ("d", "Times-Italic", 1.67),
            ("t", "Times-Italic", 0),
        ):
            canvas.setFont(font, 10)
            canvas.drawString(x + gap, 700, text)
            x += canvas.stringWidth(text, font, 10) + gap

    assert draw_page(tmp_path, draw).raw_text == "E(t) dt"


def ocr_page(path: Path, text: str, gaps: list[float]) -> Path:
    """Invisible text whose letters are misplaced by `gaps` (in em), repeating."""
    parts = []
    for index, char in enumerate(text):
        inside_word = char != " " and text[index + 1 : index + 2] not in ("", " ")
        shift = round(-1000 * gaps[index % len(gaps)]) if inside_word else 0
        parts.append(f"({char}) {shift}")
    content = f"BT 3 Tr /F1 10 Tf 60 700 Td [{' '.join(parts)}] TJ ET"
    return pdf_from_objects(
        path,
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>>>>>",
        stream(content.encode()),
        b"<</Type/Font/Subtype/Type1/BaseFont/Times-Roman>>",
    )


@pytest.mark.parametrize(
    ("text", "gaps"),
    [
        # NBS J. Res. 45, 255 (1950): gaps of up to 0.2 em inside words; PyMuPDF read "t he".
        ("the principal axes of a matrix", [0.2, 0.0, 0.1, 0.15]),
        # NBS J. Res. 49, 409 (1952): wider gaps, and letters that overlap.
        ("on this method were given by", [0.25, -0.2, 0.0, -0.1, 0.1]),
    ],
    ids=["nbs-1950", "nbs-1952"],
)
def test_3_and_4_ocr_words_are_not_split(tmp_path: Path, text: str, gaps: list[float]) -> None:
    assert ingest(ocr_page(tmp_path / "ocr.pdf", text, gaps)).pages[0].raw_text == text


def test_ocr_text_without_spaces_is_still_split_into_words(tmp_path: Path) -> None:
    """The wider limit applies only where the text layer has real spaces."""

    def draw(canvas: Canvas) -> None:
        for x, word in ((60, "the"), (75.5, "principal"), (114, "axes")):  # gaps near 0.25 em
            layer = canvas.beginText(x, 700)
            layer.setFont("Times-Roman", 10)
            layer.setTextRenderMode(INVISIBLE)
            layer.textOut(word)
            canvas.drawText(layer)

    assert draw_page(tmp_path, draw).raw_text == "the principal axes"
