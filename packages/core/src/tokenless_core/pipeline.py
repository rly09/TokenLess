"""Stage orchestration: intake -> parse -> normalize. Serialization and counting are separate."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from tokenless_core.config import EngineConfig, Limits
from tokenless_core.intake import SourceFile, read_source
from tokenless_core.log import log_event
from tokenless_core.models import (
    BBox,
    Block,
    BlockType,
    Document,
    OptimizedDocument,
    OptimizedPage,
    Page,
    Transformation,
)
from tokenless_core.normalization.blocks import DocumentStyle, analyse_style, normalize_page
from tokenless_core.normalization.furniture import detect_furniture
from tokenless_core.normalization.reading_order import order_blocks
from tokenless_core.normalization.structure import analyse_structure
from tokenless_core.parsers import IsolatedParser, Parser

OPTIMIZER_VERSION = "0.0.5"


def ingest(path: Path, limits: Limits | None = None, parser: Parser | None = None) -> Document:
    """Validate and extract a PDF. The file is opened read-only and never modified.

    By default the PDF is parsed in a separate process with enforced limits. A `parser` given here
    runs as it is: pass `PdfiumParser()` only for files you trust, because it runs in this process.
    """
    active_limits = limits or Limits()
    return ingest_source(read_source(path, active_limits), active_limits, parser)


def ingest_source(source: SourceFile, limits: Limits, parser: Parser | None = None) -> Document:
    """Extract a file that was already read, so that its hash and content cannot differ."""
    active_parser = parser or IsolatedParser()
    started = time.monotonic()
    document = active_parser.parse(source, limits)
    log_event(
        "document_ingested",
        page_count=len(document.pages),
        size_bytes=document.size_bytes,
        duration_ms=round((time.monotonic() - started) * 1000),
        parser=document.parser,
    )
    return document


def optimize(document: Document, config: EngineConfig | None = None) -> OptimizedDocument:
    """Apply conservative normalization, verifying every page against the parser output."""
    active = config or EngineConfig()
    furniture = detect_furniture(document, active.furniture)
    style = analyse_style(document)
    pages = []
    audit: list[Transformation] = []
    for page in document.pages:
        removed = [t for t in furniture.transformations if t.page_number == page.number]
        optimized, edits = _optimize_page(page, furniture.line_ids, removed, style)
        pages.append(optimized)
        audit.extend(edits)
    return OptimizedDocument(
        source=document,
        pages=tuple(pages),
        transformations=tuple(audit),
        running_text=furniture.running_text,
        optimizer_version=OPTIMIZER_VERSION,
        config_fingerprint=active.fingerprint(),
    )


def _optimize_page(
    page: Page, skip: frozenset[str], removed: list[Transformation], style: DocumentStyle
) -> tuple[OptimizedPage, list[Transformation]]:
    structure = analyse_structure(page, order_blocks(page, skip), skip, style)
    blocks, edits = normalize_page(page, structure.pieces, skip, style, structure.kinds)
    audit = [*removed, *edits]
    if is_accounted_for(page.raw_text, (block.text for block in blocks), audit):
        footnotes, captions = structure.links(blocks)
        return (
            OptimizedPage(page.number, tuple(blocks), page.warnings, footnotes, captions),
            audit,
        )
    log_event("integrity_fallback", page=page.number)
    raw_block = Block(
        id=f"p{page.number}-raw",
        page_number=page.number,
        type=BlockType.PARAGRAPH,
        text=page.raw_text.strip(),
        bbox=BBox(0.0, 0.0, page.width, page.height),
        source_ids=(),
    )
    warnings = (*page.warnings, "INTEGRITY_FALLBACK")
    return OptimizedPage(page.number, (raw_block,), warnings, fell_back=True), []


def is_accounted_for(
    raw_text: str, output: Iterable[str], transformations: Iterable[Transformation]
) -> bool:
    """Check raw + inserted - removed == output over non-whitespace characters.

    This proves no character was lost or added without a record. It does not prove that
    the order is right; reading order is covered by fixture tests.
    """
    expected = _characters(raw_text)
    for item in transformations:
        expected.update(_characters(item.inserted))
        expected.subtract(_characters(item.removed))
    actual: Counter[str] = Counter()
    for text in output:
        actual.update(_characters(text))
    return {k: v for k, v in expected.items() if v} == dict(actual)


def _characters(text: str) -> Counter[str]:
    return Counter(char for char in text if not char.isspace())
