"""Quotes from PDFs: taken from the engine's result, and checked against the PDF again later."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from tokenless_context.errors import PackError, PackErrorCode
from tokenless_context.model import Evidence, Pack, PackBuilder, Quote
from tokenless_core import ContextResult, DocumentIndex
from tokenless_core.integration import Chunk, Span


@dataclass(frozen=True, slots=True)
class QuoteCheck:
    evidence: str
    page: int | None
    found: bool


def add_document_evidence(
    builder: PackBuilder, index: DocumentIndex, result: ContextResult, title: str
) -> list[str]:
    """Add the passages that the engine selected, one piece of evidence for each. Returns IDs."""
    source = builder.add_source(
        "document",
        title,
        sha256=index.content_hash,
        pages=len(index.pages),
        parser=index.parser,
    )
    added = []
    for order in result.selection.chunks:
        chunk = index.chunks[order]
        quotes = [
            Quote(_joined(group), group[0].page_number, group[0].block_id)
            for part in (chunk.spans, chunk.notes)
            for group in _by_block(part)
        ]
        quotes = [quote for quote in quotes if quote.text.strip()]
        if quotes:
            section = [_one_line(title) for title in chunk.heading_path]
            added.append(builder.add_evidence(source, quotes, [name for name in section if name]))
    return added


def check_evidence(pack: Pack, index: DocumentIndex) -> list[QuoteCheck]:
    """Whether each quote from this PDF is on the page that it names. Spaces are not compared."""
    sources = {source.id for source in pack.sources if source.sha256 == index.content_hash}
    if not sources:
        raise PackError(
            PackErrorCode.EVIDENCE_NOT_FOUND, "No source of the pack is this file, byte for byte."
        )
    pages = _page_texts(index)
    return [
        QuoteCheck(
            item.id,
            quote.page,
            quote.page is not None and _plain(quote.text) in pages.get(quote.page, ""),
        )
        for item in pack.evidence
        if item.source in sources
        for quote in item.quotes
    ]


def quoted_from_others(pack: Pack, index: DocumentIndex) -> list[Evidence]:
    """Evidence that this PDF cannot confirm."""
    sources = {source.id for source in pack.sources if source.sha256 == index.content_hash}
    return [item for item in pack.evidence if item.source not in sources]


def _by_block(spans: Iterable[Span]) -> Iterator[list[Span]]:
    """Neighbouring parts of one block. A repeated table header is a quote of its own."""
    group: list[Span] = []
    for span in spans:
        if group and (span.block_id, span.repeated) != (group[-1].block_id, group[-1].repeated):
            yield group
            group = []
        group.append(span)
    if group:
        yield group


def _joined(spans: Iterable[Span]) -> str:
    return Chunk(0, (), tuple(spans)).text


def _page_texts(index: DocumentIndex) -> dict[int, str]:
    blocks: dict[tuple[int, str], dict[int, Span]] = {}
    for chunk in index.chunks:
        for span in (*chunk.spans, *chunk.notes):
            parts = blocks.setdefault((span.page_number, span.block_id), {})
            known = parts.get(span.start)
            if known is None or span.end > known.end:
                parts[span.start] = span
    pages: dict[int, list[str]] = {}
    for (page, _), parts in blocks.items():
        pages.setdefault(page, []).append(_plain(_joined(parts[start] for start in sorted(parts))))
    return {page: "\n".join(texts) for page, texts in pages.items()}


def _plain(text: str) -> str:
    return " ".join(text.split())


def _one_line(text: str) -> str:
    return _plain("".join(c if c.isprintable() else " " for c in text))[:300]
