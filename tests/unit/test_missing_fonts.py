"""Extraction must not depend on the fonts installed on the computer.

The first CI run found this: symbols of a font that is not embedded vanished on Linux and Windows.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from helpers import pdf_from_objects, stream
from tokenless_core import ingest

# Restarts PDFium with an empty font folder, as on a minimal server, and prints the first page.
_WITHOUT_FONTS = """
import ctypes, json, sys
from pathlib import Path
import pypdfium2.raw as raw
from tokenless_core import ingest, optimize
from tokenless_core.parsers import PdfiumParser

raw.FPDF_DestroyLibrary()
folders = (ctypes.c_char_p * 2)(sys.argv[2].encode(), None)
config = raw.FPDF_LIBRARY_CONFIG()
config.version = 2
config.m_pUserFontPaths = ctypes.cast(folders, type(config.m_pUserFontPaths))
raw.FPDF_InitLibraryWithConfig(config)
document = ingest(Path(sys.argv[1]), parser=PdfiumParser())  # here, not in a new process
page = document.pages[0]
fell_back = optimize(document).pages[0].fell_back
print(json.dumps([page.raw_text, list(page.warnings), fell_back]))
"""


def without_fonts(path: Path, tmp_path: Path) -> tuple[str, list[str]]:
    empty = tmp_path / "no-fonts"
    empty.mkdir()
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", _WITHOUT_FONTS, str(path), str(empty)],
        capture_output=True,
        text=True,
        check=True,
    )
    result: list[Any] = json.loads(done.stdout)
    assert result[2] is False
    return result[0], result[1]


def symbol_page(path: Path, content: str) -> Path:
    """F1 is Helvetica. F2 is a maths font and F3 a Chinese font; neither is embedded."""
    return pdf_from_objects(
        path,
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R/F2 6 0 R/F3 8 0 R>>>>>>",
        stream(content.encode("ascii")),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+TESTEX/FirstChar 65/LastChar 69"
        b"/Widths[900 900 900 900 900]/FontDescriptor 7 0 R/Encoding<</Type/Encoding"
        b"/Differences[65/summationdisplay/integraldisplay/lessequal/alpha/a50]>>>>",
        b"<</Type/FontDescriptor/FontName/ABCDEF+TESTEX/Flags 4/FontBBox[0 -200 1000 800]"
        b"/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80>>",
        b"<</Type/Font/Subtype/Type0/BaseFont/STSong-Light/Encoding/GB-EUC-H"
        b"/DescendantFonts[9 0 R]>>",
        b"<</Type/Font/Subtype/CIDFontType0/BaseFont/STSong-Light/CIDSystemInfo"
        b"<</Registry(Adobe)/Ordering(GB1)/Supplement 2>>/FontDescriptor<</Type/FontDescriptor"
        b"/FontName/STSong-Light/Flags 6/FontBBox[-25 -254 1000 880]/ItalicAngle 0/Ascent 880"
        b"/Descent -120/CapHeight 880/StemV 93>>>>",
    )


@pytest.mark.parametrize(
    ("content", "text", "warnings"),
    [
        (
            "BT /F1 10 Tf 72 700 Td (x) Tj /F2 10 Tf (C) Tj /F1 10 Tf (y) Tj ET",
            "x\u2264y",
            [],
        ),
        (  # a name that PDFium does not know, recovered from the font
            "BT /F2 10 Tf 72 700 Td (A) Tj /F1 10 Tf (x) Tj ET",
            "\u2211x",
            [],
        ),
        (  # a glyph that nothing identifies is marked, on every computer
            "BT /F1 10 Tf 72 700 Td (x) Tj /F2 10 Tf (E) Tj /F1 10 Tf (y) Tj ET",
            "x\ufffdy",
            ["UNMAPPED_CHARACTERS"],
        ),
        (  # sideways: the object has no height instead of no width
            "BT /F1 10 Tf 0 1 -1 0 72 300 Tm (x) Tj /F2 10 Tf (C) Tj /F1 10 Tf (y) Tj ET",
            "x\u2264y",
            [],
        ),
        ("BT /F3 10 Tf 72 700 Td <B0A1> Tj ET", "\u554a", []),
        ("BT /F1 10 Tf 72 700 Td (one) Tj ( ) Tj (two) Tj ET", "one two", []),
        (  # hidden source of a formula, as some tools add it: size zero, seen by nobody
            "BT /F1 10 Tf 72 700 Td (x) Tj 3 Tr /F1 0.001 Tf (<latexi>AB8Xic) Tj ET",
            "x",
            [],
        ),
    ],
    ids=["known", "recovered", "unknown", "sideways", "chinese", "lone-space", "no-size"],
)
def test_single_symbols_do_not_need_installed_fonts(
    tmp_path: Path, content: str, text: str, warnings: list[str]
) -> None:
    path = symbol_page(tmp_path / "symbols.pdf", content)
    before = path.read_bytes()
    page = ingest(path).pages[0]
    assert (page.raw_text, list(page.warnings)) == (text, warnings)
    assert without_fonts(path, tmp_path) == (text, warnings)
    assert path.read_bytes() == before
