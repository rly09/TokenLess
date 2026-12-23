"""Capability probes for both PDF libraries (from research/): python -m phase0.parser_probes

Each probe is a small generated PDF with a known answer. Output is JSON on stdout.
"""

from __future__ import annotations

import io
import json
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageStat
from reportlab.lib.colors import white
from reportlab.pdfgen.canvas import Canvas

from phase0.fixtures import FIXTURE_DIR
from tokenless_core import ingest, optimize, to_markdown
from tokenless_core.parsers import Parser

_MATH = {
    "alpha": "α", "summation": "∑", "integral": "∫", "lessequal": "≤", "element": "∈",
    "minus": "−", "arrowright": "→", "infinity": "∞", "partialdiff": "∂", "notequal": "≠",
    "angbracketleft": "⟨", "angbracketright": "⟩", "similar": "∼", "logicaland": "∧",
    "logicalor": "∨", "universal": "∀", "existential": "∃", "union": "∪", "intersection": "∩",
    "propersubset": "⊂", "gradient": "∇", "radical": "√", "arrowdblright": "⇒", "emptyset": "∅",
    "negationslash": "\u0338", "lessorequalslant": "⩽", "epsilon1": "ϵ", "phi1": "ϕ",
    "floorleft": "⌊", "floorright": "⌋", "bardbl": "‖", "asteriskmath": "∗", "prime": "′",
    "openbullet": "◦", "circlemultiply": "⊗", "circleplus": "⊕", "arrowboth": "↔", "ell": "ℓ",
}  # fmt: skip


def _canvas_pdf(draw: Callable[[Canvas], None], size: tuple[float, float] = (612, 792)) -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=size, invariant=True)
    draw(canvas)
    canvas.save()
    return buffer.getvalue()


def _glyph_name_pdf() -> bytes:
    """A font that names its glyphs but has no ToUnicode map, as in many LaTeX files."""
    codes = "".join(f"{33 + index:02X}" for index in range(len(_MATH)))
    names = " ".join(f"/{name}" for name in _MATH)
    widths = " ".join(["900"] * len(_MATH))
    content = f"BT /F1 8 Tf 20 100 Td <{codes}> Tj ET"
    objects = [
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 200]/Contents 4 0 R"
        "/Resources<</Font<</F1 5 0 R>>>>>>",
        f"<</Length {len(content)}>>stream\n{content}\nendstream",
        f"<</Type/Font/Subtype/Type1/BaseFont/CMSY10/FirstChar 33/LastChar {32 + len(_MATH)}"
        f"/Widths[{widths}]/Encoding<</Type/Encoding/Differences[33 {names}]>>"
        "/FontDescriptor 6 0 R>>",
        "<</Type/FontDescriptor/FontName/CMSY10/Flags 4/FontBBox[0 -200 1000 800]"
        "/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80>>",
    ]
    output = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n{body}\nendobj\n".encode()
    table = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    count = len(objects) + 1
    trailer = f"xref\n0 {count}\n0000000000 65535 f \n{table}trailer<</Size {count}/Root 1 0 R>>"
    return output + f"{trailer}\nstartxref\n{len(output)}\n%%EOF".encode()


def _grid(canvas: Canvas, merged: bool = False, dashed: bool = False, outer: bool = True) -> None:
    xs, ys = (100, 200, 300, 400), (700, 680, 660, 640)
    if dashed:
        canvas.setDash(3, 2)
    for index, y in enumerate(ys):
        if outer or 0 < index < len(ys) - 1:
            canvas.line(xs[1] if merged and index == 1 else xs[0], y, xs[-1], y)
    for index, x in enumerate(xs):
        if outer or 0 < index < len(xs) - 1:
            canvas.line(x, ys[0], x, ys[-1])
    for row in range(3):
        for column in range(3):
            if not (merged and row == 1 and column == 0):
                canvas.drawString(xs[column] + 5, ys[row] - 14, f"r{row}c{column}")


def _columns(count: int) -> Callable[[Canvas], None]:
    def draw(canvas: Canvas) -> None:
        width = 500 / count
        canvas.setFont("Times-Roman", 8)
        for row in range(20):  # row by row: the worst case for content order
            for column in range(count):
                text = f"col{column} line{row} " + "word " * int(width / 24)
                canvas.drawString(50 + column * width, 700 - 11 * row, text.strip())

    return draw


def _in_column_order(markdown: str, count: int) -> bool:
    found = [
        (int(token[3:]), int(following[4:]))
        for token, following in zip(markdown.split(), markdown.split()[1:], strict=False)
        if token.startswith("col") and following.startswith("line")
    ]
    return found == [(column, row) for column in range(count) for row in range(20)]


def _landscape(canvas: Canvas) -> None:
    """Rotate=90 with text drawn so that it is upright on screen, the usual landscape page."""
    canvas.setPageRotation(90)
    canvas.rotate(90)
    for row in range(6):
        line = f"Upright line {row} of a landscape page keeps flowing without a break and so"
        canvas.drawString(60, -100 - 14 * row, line)


def _hidden(canvas: Canvas) -> None:
    canvas.drawString(100, 700, "visible text")
    canvas.drawString(100, 2000, "offpage text")
    text = canvas.beginText(100, 600)
    text.setTextRenderMode(3)
    text.textLine("invisible text")
    canvas.drawText(text)
    canvas.setFillColor(white)
    canvas.drawString(100, 500, "white text")


def text_probes(folder: Path, parsers: Mapping[str, type[Parser]]) -> dict[str, Any]:
    cases: dict[str, tuple[bytes, Callable[[str], Any]]] = {
        "table_ruled": (_canvas_pdf(_grid), lambda md: "|r0c0|r0c1|r0c2|" in md),
        "table_merged_cell": (
            _canvas_pdf(lambda c: _grid(c, merged=True)),
            lambda md: md.count("|r") > 2,
        ),
        "table_dashed_rules": (
            _canvas_pdf(lambda c: _grid(c, dashed=True)),
            lambda md: "|r0c0|r0c1|" in md,
        ),
        "table_no_outer_border": (
            _canvas_pdf(lambda c: _grid(c, outer=False)),
            lambda md: "|r0c0|r0c1|" in md,
        ),
        "columns_2_interleaved": (_canvas_pdf(_columns(2)), lambda md: _in_column_order(md, 2)),
        "columns_3_interleaved": (_canvas_pdf(_columns(3)), lambda md: _in_column_order(md, 3)),
        "landscape_lines_flow": (_canvas_pdf(_landscape), lambda md: "and so Upright line 1" in md),
        "hidden_text": (
            _canvas_pdf(_hidden),
            lambda md: [k for k in ("offpage", "invisible", "white") if f"{k} text" in md],
        ),
        "math_glyph_names": (_glyph_name_pdf(), _math_result),
    }
    results: dict[str, Any] = {}
    for name, (data, check) in cases.items():
        path = folder / f"{name}.pdf"
        path.write_bytes(data)
        results[name] = {
            key: check(to_markdown(optimize(ingest(path, parser=factory()))))
            for key, factory in parsers.items()
        }
    return results


def _math_result(markdown: str) -> dict[str, Any]:
    text = "".join(markdown.split())
    return {
        "correct": sum(char in text for char in _MATH.values()),
        "of": len(_MATH),
        "marked_unknown": text.count("\ufffd"),
        "missing": [name for name, char in _MATH.items() if char not in text],
    }


def metadata_probe(folder: Path) -> dict[str, Any]:
    import pymupdf  # comparison only: requirements-comparison.lock

    def draw(canvas: Canvas) -> None:
        canvas.setTitle("Probe title")
        canvas.setAuthor("Probe author")
        canvas.drawString(100, 700, "one")
        canvas.bookmarkPage("a")
        canvas.addOutlineEntry("First chapter", "a", 0)
        canvas.linkURL("https://example.org", (100, 690, 200, 710))
        canvas.showPage()

    path = folder / "metadata.pdf"
    path.write_bytes(_canvas_pdf(draw))
    with pymupdf.open(path) as document:
        first = {
            "title": document.metadata["title"],
            "author": document.metadata["author"],
            "outline": [entry[:3] for entry in document.get_toc()],
            "links": [link.get("uri") for link in document[0].get_links()],
        }
    pdf = pdfium.PdfDocument(path)
    info = pdf.get_metadata_dict()
    second = {
        "title": info["Title"],
        "author": info["Author"],
        "outline": [
            [item.level + 1, item.get_title(), item.get_dest().get_index() + 1]
            for item in pdf.get_toc()
        ],
        "page_label": pdf.get_page_label(0),
    }
    pdf.close()
    return {"pymupdf": first, "pypdfium2": second}


def rendering_probe(dpi: int = 150) -> dict[str, Any]:
    """Render every fixture page with both libraries and compare the images."""
    import pymupdf  # comparison only: requirements-comparison.lock

    times = {"pymupdf": 0.0, "pypdfium2": 0.0}
    differences = []
    for path in sorted(FIXTURE_DIR.glob("*.pdf")):
        pdf = pdfium.PdfDocument(path)
        with pymupdf.open(path) as document:
            for index in range(len(pdf)):
                started = time.perf_counter()
                pixmap = document[index].get_pixmap(dpi=dpi)
                times["pymupdf"] += time.perf_counter() - started
                started = time.perf_counter()
                bitmap = pdf[index].render(scale=dpi / 72)
                times["pypdfium2"] += time.perf_counter() - started
                a = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                b = bitmap.to_pil().convert("RGB").resize(a.size)
                change = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
                differences.append(100 * change / 255)
        pdf.close()
    return {
        "pages": len(differences),
        "ms_per_page": {k: round(1000 * v / len(differences), 1) for k, v in times.items()},
        "mean_pixel_difference_percent": round(sum(differences) / len(differences), 2),
        "worst_page_percent": round(max(differences), 2),
    }


def main() -> None:
    from phase0.compare_parsers import PARSERS  # imports PyMuPDF

    with TemporaryDirectory() as name:
        folder = Path(name)
        report = {
            "text": text_probes(folder, PARSERS),
            "metadata": metadata_probe(folder),
            "rendering": rendering_probe(),
        }
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
