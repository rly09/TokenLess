"""Small constructors for canonical models, so rules can be tested without PDFs."""

from __future__ import annotations

import importlib
import importlib.util
import io
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
from reportlab.pdfgen.canvas import Canvas

from tokenless_core import ingest
from tokenless_core.models import BBox, Document, Line, Page, Run, Script, SourceBlock
from tokenless_core.parsers import IsolatedParser, Parser, PdfiumParser
from tokenless_core.retrieval.embeddings import Vector

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "phase0"
GOLDEN = REPO_ROOT / "tests" / "golden"
TOKENIZER_DIR = REPO_ROOT / ".cache" / "tokenizers"
LOCKED_PDF = REPO_ROOT / "tests" / "fixtures" / "locked_aes256.pdf"
FIXTURE_NAMES = sorted(path.stem for path in FIXTURES.glob("*.pdf"))

HAS_PYMUPDF = importlib.util.find_spec("pymupdf") is not None


def _reference_parser() -> Any:  # noqa: ANN401
    """PyMuPDF is a development-only comparison and is not installed by default (ADR-008)."""
    return importlib.import_module("pymupdf_reference").PyMuPDFParser if HAS_PYMUPDF else None


# For tests that hold for both parsers. The PyMuPDF half is skipped when it is not installed.
PARSER_CLASSES = [
    pytest.param(
        _reference_parser(),
        id="pymupdf",
        marks=pytest.mark.skipif(not HAS_PYMUPDF, reason="requirements-comparison.lock"),
    ),
    pytest.param(PdfiumParser, id="pypdfium2"),
]


def installed_parsers() -> list[Parser]:
    reference = _reference_parser()
    return [IsolatedParser(), PdfiumParser(), *([reference()] if reference else [])]


def line(
    text: str,
    *,
    x: float = 50,
    y: float = 200,
    width: float | None = None,
    size: float = 10,
    mono: bool = False,
    bold: bool = False,
    name: str | None = None,
) -> Line:
    right = x + (width if width is not None else len(text) * size * 0.5)
    return Line(
        id=name or f"l-{x}-{y}-{text}",
        runs=(Run(text, Script.NORMAL),),
        bbox=BBox(x, y, right, y + size),
        font_size=size,
        bold=bold,
        monospace=mono,
        horizontal=True,
    )


def page(number: int, *blocks: list[Line]) -> Page:
    source = tuple(
        SourceBlock(f"p{number}-b{index}", number, lines[0].bbox, tuple(lines))
        for index, lines in enumerate(blocks)
    )
    raw = "\n".join(item.text for lines in blocks for item in lines)
    return Page(number, 600, 800, raw, source, has_text=True, has_images=False)


def document(*pages: Page) -> Document:
    return Document(content_hash="0" * 64, size_bytes=1, parser="test", pages=pages)


def pdf_with_text(path: Path, *texts: str) -> Path:
    canvas = Canvas(str(path), pagesize=(595, 842), invariant=True)
    for text in texts:
        canvas.drawString(72, 742, text)
        canvas.showPage()
    canvas.save()
    return path


def draw_page(tmp_path: Path, draw: Callable[[Canvas], None]) -> Page:
    """Draw one PDF page and read it with the default parser."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(600, 800), invariant=True)
    draw(canvas)
    canvas.save()
    path = tmp_path / "test.pdf"
    path.write_bytes(buffer.getvalue())
    return ingest(path).pages[0]


def pdf_from_objects(path: Path, *objects: bytes) -> Path:
    """Write a PDF from raw objects, for fonts that ReportLab cannot make. Object 1 is the root."""
    output = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    size = len(objects) + 1
    head = b"xref\n0 %d\n0000000000 65535 f \n" % size
    trailer = b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (size, len(output))
    path.write_bytes(output + head + table + trailer)
    return path


def stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<</Length %d%s>>stream\n%s\nendstream" % (len(data), entries, data)


class FakeEmbedder:
    """One dimension for each known word."""

    model_id = "fake/1"
    words = ("cat", "dog", "tax")
    dimensions = 3

    def _vector(self, text: str) -> Vector:
        found = [float(word in text.lower()) for word in self.words]
        size = sum(x * x for x in found) ** 0.5 or 1.0
        return [x / size for x in found]

    def embed_passages(self, texts: Sequence[str]) -> list[list[Vector]]:
        return [[self._vector(text)] for text in texts]

    def embed_query(self, text: str) -> Vector:
        return self._vector(text)
