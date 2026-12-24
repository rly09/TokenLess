from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DocumentState(StrEnum):
    QUEUED = "queued"
    INDEXING = "indexing"
    READY = "ready"  # keyword search works; `Document.semantic` tells about search by meaning
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    content_hash: str
    name: str
    size_bytes: int
    added_at: float
    state: DocumentState = DocumentState.QUEUED
    page_count: int | None = None
    passage_count: int | None = None
    index_key: str | None = None
    semantic: bool = False
    pages_without_text: tuple[int, ...] = ()
    error_code: str | None = None
    error_message: str | None = None
    collections: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Collection:
    id: str
    name: str
    document_count: int = 0


@dataclass(frozen=True, slots=True)
class Conversation:
    id: str
    title: str
    updated_at: float


@dataclass(frozen=True, slots=True)
class Evidence:
    """A passage as it was found. Contains document text."""

    number: int
    document_id: str
    document_name: str
    heading: str
    text: str
    spans: tuple[tuple[int, str], ...]  # page and text, to find the passage on the page
    nearby: bool = False  # added because it is next to a match

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(sorted({page for page, _ in self.spans}))


@dataclass(frozen=True, slots=True)
class Turn:
    """A question with the evidence for it, and an answer if a model wrote one."""

    id: str
    question: str
    created_at: float
    status: str
    method: str
    notes: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    evidence_found: int  # more than `len(evidence)` if a document was deleted since
    context_tokens: int
    answer: str | None = None
    answer_model: str | None = None
    answer_error: str | None = None
