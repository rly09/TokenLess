"""What is known about one document after it was parsed once."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from tokenless_core.chunking import CHUNKER_VERSION, Chunk, Span, chunk_document
from tokenless_core.config import EngineConfig
from tokenless_core.models import BlockType, OptimizedDocument
from tokenless_core.pipeline import OPTIMIZER_VERSION
from tokenless_core.retrieval import ANALYSIS_VERSION, TermIndex


@dataclass(frozen=True, slots=True)
class PageRecord:
    number: int
    raw_text: str  # parser output, for the full-document baseline and for inspection
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DocumentIndex:
    key: str
    content_hash: str
    parser: str
    pages: tuple[PageRecord, ...]
    chunks: tuple[Chunk, ...]
    terms: TermIndex

    @property
    def raw_text(self) -> str:
        """The baseline: everything the parser extracted, as in `serialization.raw_text`."""
        return "\n".join(page.raw_text for page in self.pages)

    def to_json(self) -> str:
        return json.dumps(
            {
                "key": self.key,
                "content_hash": self.content_hash,
                "parser": self.parser,
                "pages": self.pages_as_lists(),
                "chunks": [[c.order, c.heading_path, c.spans, c.notes] for c in self.chunks],
                "lengths": self.terms.lengths,
                "postings": {t: list(p.items()) for t, p in self.terms.postings.items()},
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def pages_as_lists(self) -> list[tuple[int, str, tuple[str, ...]]]:
        return [(page.number, page.raw_text, page.warnings) for page in self.pages]

    @classmethod
    def from_json(cls, text: str) -> DocumentIndex:
        data = json.loads(text)
        return cls(
            key=data["key"],
            content_hash=data["content_hash"],
            parser=data["parser"],
            pages=tuple(PageRecord(n, raw, tuple(found)) for n, raw, found in data["pages"]),
            chunks=tuple(
                Chunk(order, tuple(path), _spans(spans), _spans(notes))
                for order, path, spans, notes in data["chunks"]
            ),
            terms=TermIndex(
                tuple(data["lengths"]), {t: dict(found) for t, found in data["postings"].items()}
            ),
        )


def _spans(values: list[list[Any]]) -> tuple[Span, ...]:
    return tuple(Span(v[0], v[1], BlockType(v[2]), *v[3:]) for v in values)


def index_key(content_hash: str, parser_id: str, config: EngineConfig) -> str:
    """Changes with the file, the settings and the version of every step that shapes an index."""
    parts = (
        content_hash,
        parser_id,
        OPTIMIZER_VERSION,
        CHUNKER_VERSION,
        ANALYSIS_VERSION,
        config.index_fingerprint(),
    )
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def build_index(document: OptimizedDocument, config: EngineConfig, parser_id: str) -> DocumentIndex:
    chunks = chunk_document(document, config.chunking)
    source = document.source
    return DocumentIndex(
        key=index_key(source.content_hash, parser_id, config),
        content_hash=source.content_hash,
        parser=source.parser,
        pages=tuple(PageRecord(p.number, p.raw_text, p.warnings) for p in source.pages),
        chunks=chunks,
        terms=TermIndex.build(chunks),
    )
