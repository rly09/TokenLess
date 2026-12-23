"""PyMuPDF adapter, for development comparisons only. It is not part of the package (ADR-008).

PyMuPDF is AGPL-3.0 or commercial. Install it with requirements-comparison.lock; nothing in
`packages/` may import this module or `pymupdf`.
"""

from __future__ import annotations

import contextlib
import io
import time
from importlib.metadata import version
from typing import Any

import pymupdf

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.intake import SourceFile
from tokenless_core.models import BBox, Document, Line, Page, Run, Script, SourceBlock
from tokenless_core.parsers._tables import place_tables

_STAGE = "extraction"
_FLAG_SUPERSCRIPT = 1
_FLAG_MONOSPACE = 8
_FLAG_BOLD = 16
_TEXT_FLAGS = pymupdf.TEXTFLAGS_TEXT


class PyMuPDFParser:
    @property
    def parser_id(self) -> str:
        return f"pymupdf-{version('pymupdf')}"

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        # MuPDF writes diagnostics, which can quote file content, straight to stderr.
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        deadline = time.perf_counter() + limits.max_seconds
        with _open(source.data) as pdf:
            if pdf.page_count > limits.max_pages:
                raise TokenlessError(
                    ErrorCode.PAGE_LIMIT_EXCEEDED,
                    f"The PDF has {pdf.page_count} pages; the limit is {limits.max_pages}.",
                    stage=_STAGE,
                )
            pages = []
            for index in range(pdf.page_count):
                if time.perf_counter() > deadline:
                    raise TokenlessError(
                        ErrorCode.TIME_LIMIT_EXCEEDED,
                        "Extraction exceeded the configured time limit.",
                        stage=_STAGE,
                        page=index + 1,
                    )
                pages.append(_parse_page(pdf, index))
        return Document(
            content_hash=source.content_hash,
            size_bytes=source.size_bytes,
            parser=self.parser_id,
            pages=tuple(pages),
        )


def _open(data: bytes) -> Any:  # noqa: ANN401 - PyMuPDF is untyped
    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception as error:
        raise TokenlessError(
            ErrorCode.PDF_CORRUPT, "The PDF is damaged and could not be opened.", stage=_STAGE
        ) from error
    if pdf.needs_pass:
        pdf.close()
        raise TokenlessError(
            ErrorCode.PDF_ENCRYPTED, "The PDF is password protected.", stage=_STAGE
        )
    if pdf.page_count == 0:
        pdf.close()
        raise TokenlessError(ErrorCode.PDF_CORRUPT, "The PDF has no readable pages.", stage=_STAGE)
    return pdf


def _parse_page(pdf: Any, index: int) -> Page:  # noqa: ANN401
    number = index + 1
    try:
        page = pdf[index]
        raw_text: str = page.get_text("text")
        content = page.get_text("dict", flags=_TEXT_FLAGS)
        has_images = bool(page.get_images())
        width, height = float(page.rect.width), float(page.rect.height)
    except Exception as error:
        raise TokenlessError(
            ErrorCode.PDF_CORRUPT, "A page could not be read.", stage=_STAGE, page=number
        ) from error

    blocks = _text_blocks(content, number)
    warnings: list[str] = []
    has_text = bool(raw_text.strip())
    if has_text:
        blocks = _with_tables(page, number, blocks, warnings)
    elif has_images:
        warnings.append("OCR_REQUIRED")
    if has_text and has_images:
        warnings.append("IMAGE_CONTENT_NOT_EXTRACTED")
    if "\ufffd" in raw_text:
        warnings.append("UNMAPPED_CHARACTERS")
    if any("\ue000" <= char <= "\uf8ff" for char in raw_text):
        warnings.append("PRIVATE_USE_CHARACTERS")
    return Page(
        number=number,
        width=width,
        height=height,
        raw_text=raw_text,
        blocks=tuple(blocks),
        has_text=has_text,
        has_images=has_images,
        warnings=tuple(warnings),
    )


def _text_blocks(content: dict[str, Any], page_number: int) -> list[SourceBlock]:
    blocks = []
    for block_index, raw_block in enumerate(content["blocks"]):
        if raw_block["type"] != 0:
            continue
        block_id = f"p{page_number}-b{block_index}"
        lines = tuple(
            _line(raw_line, f"{block_id}-l{line_index}")
            for line_index, raw_line in enumerate(raw_block["lines"])
            if any(span["text"].strip() for span in raw_line["spans"])
        )
        if lines:
            blocks.append(SourceBlock(block_id, page_number, BBox(*raw_block["bbox"]), lines))
    return blocks


def _line(raw: dict[str, Any], line_id: str) -> Line:
    spans = [span for span in raw["spans"] if span["text"]]
    visible = [span for span in spans if span["text"].strip()]
    main = max(visible, key=lambda span: (span["size"], len(span["text"])))
    runs: list[Run] = []
    for span in spans:
        script = _script(span, main)
        if runs and runs[-1].script == script:
            runs[-1] = Run(runs[-1].text + span["text"], script)
        else:
            runs.append(Run(span["text"], script))
    return Line(
        id=line_id,
        runs=tuple(runs),
        bbox=BBox(*raw["bbox"]),
        font_size=float(main["size"]),
        bold=all(span["flags"] & _FLAG_BOLD for span in visible),
        monospace=all(span["flags"] & _FLAG_MONOSPACE for span in visible),
        horizontal=abs(raw["dir"][0] - 1.0) < 1e-3,
    )


def _script(span: dict[str, Any], main: dict[str, Any]) -> Script:
    if not span["text"].strip() or span["size"] > 0.85 * main["size"]:
        return Script.NORMAL
    offset = span["origin"][1] - main["origin"][1]  # y grows downwards
    if offset > 0.08 * main["size"]:
        return Script.SUB
    if span["flags"] & _FLAG_SUPERSCRIPT and offset < -0.08 * main["size"]:
        return Script.SUPER
    return Script.NORMAL


def _with_tables(
    page: Any,  # noqa: ANN401
    page_number: int,
    blocks: list[SourceBlock],
    warnings: list[str],
) -> list[SourceBlock]:
    try:
        if not page.get_cdrawings():
            return blocks  # ruled tables need drawn lines, and detection is the slowest step
        # find_tables can print hints to stdout.
        with contextlib.redirect_stdout(io.StringIO()):
            found = page.find_tables().tables
            candidates = [
                (
                    BBox(*table.bbox),
                    tuple(tuple(cell or "" for cell in row) for row in table.extract()),
                )
                for table in found
            ]
    except Exception:
        warnings.append("TABLE_DETECTION_FAILED")
        return blocks

    return place_tables(blocks, candidates, page_number, warnings)
