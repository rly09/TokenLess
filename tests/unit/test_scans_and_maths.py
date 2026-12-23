"""Pages whose content cannot be read are identified; maths is read or marked, never guessed."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from helpers import draw_page, pdf_from_objects, stream
from tokenless_core import ingest, optimize, to_markdown


def scan(canvas: Canvas, *, strips: int = 1) -> None:
    """A full-page picture of text; some scanners store it as several strips."""
    picture = Image.new("L", (300, 400), 255)
    ImageDraw.Draw(picture).text((20, 40), "Scanned text", fill=0)
    height = 400 // strips
    for index in range(strips):
        part = picture.crop((0, index * height, 300, (index + 1) * height))
        canvas.drawImage(ImageReader(part), 0, 800 - 2 * height * (index + 1), 600, 2 * height)


def test_scanned_document_lists_every_page_and_says_so(tmp_path: Path) -> None:
    path = tmp_path / "scan.pdf"
    canvas = Canvas(str(path), pagesize=(600, 800), invariant=True)
    for _ in range(3):
        scan(canvas)
        canvas.showPage()
    canvas.drawString(100, 700, "Typed appendix")
    canvas.save()
    document = ingest(path)
    assert document.pages_requiring_ocr == (1, 2, 3)
    markdown = to_markdown(optimize(document))
    for number in (1, 2, 3):
        assert f"> [Page {number} is an image; its text was not extracted.]" in markdown
    assert "[Page 4" not in markdown


@pytest.mark.parametrize("strips", [1, 4])
def test_stamp_does_not_hide_a_scan(tmp_path: Path, strips: int) -> None:
    def draw(canvas: Canvas) -> None:
        scan(canvas, strips=strips)
        canvas.drawString(50, 20, "Downloaded on 1 May 2024")

    page = draw_page(tmp_path, draw)
    assert page.raw_text == "Downloaded on 1 May 2024"
    assert page.warnings == ("IMAGE_CONTENT_NOT_EXTRACTED", "OCR_RECOMMENDED")
    note = "> [Page 1 is mostly graphics; text in them was not extracted.]"
    assert note in to_markdown(optimize(ingest(tmp_path / "test.pdf")))


def test_letters_drawn_as_outlines_are_not_a_blank_page(tmp_path: Path) -> None:
    def outlines(canvas: Canvas) -> None:
        for x in range(50, 400, 12):
            path = canvas.beginPath()
            path.moveTo(x, 700)
            path.curveTo(x + 2, 712, x + 8, 712, x + 10, 700)
            canvas.drawPath(path, fill=1)

    page = draw_page(tmp_path, outlines)
    assert not page.has_text
    assert page.warnings == ("OCR_RECOMMENDED",)


def test_pages_that_need_no_ocr_are_not_flagged(tmp_path: Path) -> None:
    def searchable(canvas: Canvas) -> None:
        scan(canvas)
        layer = canvas.beginText(40, 700)
        layer.setTextRenderMode(3)
        layer.textLine("Scanned text")
        canvas.drawText(layer)

    assert draw_page(tmp_path, searchable).warnings == ("IMAGE_CONTENT_NOT_EXTRACTED",)
    assert draw_page(tmp_path, lambda canvas: canvas.showPage()).warnings == ()
    assert draw_page(tmp_path, lambda canvas: canvas.line(50, 400, 550, 400)).warnings == ()


def test_equation_with_named_glyphs(tmp_path: Path) -> None:
    """Display operators, limits, comparison and minus signs of a TeX-style font."""
    names = "/summationdisplay/integraldisplay/lessequal/minus/a50"
    content = (
        "BT /F1 10 Tf 72 700 Td (y) Tj /F2 10 Tf (C) Tj /F1 10 Tf ( ) Tj /F2 10 Tf (A) Tj "
        "/F1 10 Tf ( x) Tj /F1 7 Tf 4 Ts (2) Tj 0 Ts /F2 10 Tf (D) Tj /F1 10 Tf (5 and ) Tj "
        "/F2 10 Tf (B) Tj /F1 10 Tf ( x and ) Tj /F2 10 Tf (E) Tj ET"
    )
    path = pdf_from_objects(
        tmp_path / "maths.pdf",
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R/F2 6 0 R>>>>>>",
        stream(content.encode()),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+TESTEX/FirstChar 65/LastChar 69"
        b"/Widths[900 900 900 900 900]/FontDescriptor 7 0 R"
        b"/Encoding<</Type/Encoding/Differences[65" + names.encode() + b"]>>>>",
        b"<</Type/FontDescriptor/FontName/ABCDEF+TESTEX/Flags 4/FontBBox[0 -200 1000 800]"
        b"/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80>>",
    )
    document = ingest(path)
    text = to_markdown(optimize(document), page_markers=False).strip()
    assert "".join(text.split()) == "y≤∑x^2−5and∫xand\ufffd"
    assert document.pages[0].warnings == ("UNMAPPED_CHARACTERS",)


def test_genuine_dingbats_are_kept(tmp_path: Path) -> None:
    """The rule for numbered glyph names must not touch real tick marks."""

    def draw(canvas: Canvas) -> None:
        canvas.setFont("ZapfDingbats", 10)
        canvas.drawString(100, 700, "\u2713")

    page = draw_page(tmp_path, draw)
    assert page.raw_text == "\u2713"
    assert page.warnings == ()
