"""What the tools do, without MCP. Every method blocks and is safe to call from several threads."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from tokenless_core import (
    ContextEngine,
    ContextResult,
    DocumentIndex,
    ErrorCode,
    EstimatedCounter,
    IndexStore,
    Status,
    TiktokenCounter,
    TokenBudget,
    TokenCounter,
    TokenlessError,
    load_embedding_model,
)
from tokenless_core.integration import EmbeddingProvider, Parser, Ranking, Vector
from tokenless_mcp.access import AllowedFolders
from tokenless_mcp.errors import ServerError, ServerErrorCode
from tokenless_mcp.jobs import Progress
from tokenless_mcp.partial import with_best_part
from tokenless_mcp.render import context_reply, search_reply
from tokenless_mcp.settings import ServerSettings

AUTO = "auto"
_ID_LENGTH = 16
_BATCH = 16  # passages embedded between two progress messages


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    """A document of this session. Paths are kept in memory only."""

    id: str
    path: Path
    index_key: str
    content_hash: str
    pages: int
    passages: int
    tokens: int
    pages_without_text: tuple[int, ...]
    pages_mostly_graphics: tuple[int, ...]
    signature: tuple[int, int] | None
    semantic: bool  # its vectors are stored
    note: str = ""


class DocumentService:
    def __init__(
        self,
        settings: ServerSettings,
        *,
        parser: Parser | None = None,
        load_embedder: Callable[[], EmbeddingProvider] | None = None,
    ) -> None:
        self.settings = settings
        self.access = AllowedFolders(settings.allowed)
        self.counter: TokenCounter = (
            TiktokenCounter(settings.token_model, settings.data_dir / "tokenizers")
            if settings.token_model
            else EstimatedCounter()
        )
        self._store = IndexStore(settings.data_dir / "index.sqlite3")
        self._engine = ContextEngine(self._store, settings.engine, parser, self._embedder)
        self._load_embedder = load_embedder or self._load_reviewed_model
        self._provider: EmbeddingProvider | None = None
        self._embedder_lock = threading.Lock()
        self._records: dict[str, DocumentRecord] = {}
        self._records_lock = threading.Lock()

    # Documents

    def ingest(self, path: Path, progress: Progress) -> DocumentRecord:
        """`path` must come from `AllowedFolders.resolve`."""
        progress.step("Reading the PDF")
        signature = _signature(path)
        index = self._engine.index(path)
        semantic, note = self._prepare_automatically(index, progress)
        record = DocumentRecord(
            id=f"doc-{index.content_hash[:_ID_LENGTH]}",
            path=path,
            index_key=index.key,
            content_hash=index.content_hash,
            pages=len(index.pages),
            passages=len(index.chunks),
            tokens=self._engine.document_tokens(index, self.counter),
            pages_without_text=_pages_with(index, "OCR_REQUIRED"),
            pages_mostly_graphics=_pages_with(index, "OCR_RECOMMENDED"),
            signature=signature,
            semantic=semantic,
            note=note,
        )
        with self._records_lock:
            self._records[record.id] = record
        return record

    def documents(self) -> list[DocumentRecord]:
        with self._records_lock:
            return list(self._records.values())

    def record(self, document_id: str) -> DocumentRecord:
        """Only documents of this session: others in the index may be from other folders."""
        with self._records_lock:
            found = self._records.get(document_id.strip())
        if found is None:
            raise _not_ingested()
        return found

    def delete(self, document_id: str) -> DocumentRecord:
        """Delete everything derived from the PDF. The PDF itself is not touched."""
        record = self.record(document_id)
        self._store.delete(record.content_hash)
        self._forget(record)
        return record

    # Questions

    def needs_vectors(self, document_id: str, method: str) -> bool:
        """Whether `prepare_vectors` must run first. It can take minutes for a long document."""
        return method in ("semantic", "hybrid") and not self.record(document_id).semantic

    def prepare_vectors(self, document_id: str, progress: Progress) -> None:
        record = self.record(document_id)
        index = self._load(record)
        if self._store.load_vectors(index.key, self._embedder().model_id) is None:
            self._embed(index, progress)
        with self._records_lock:
            if record.id in self._records:
                self._records[record.id] = replace(record, semantic=True, note="")

    def search(self, document_id: str, query: str, max_results: int, method: str) -> str:
        record = self.record(document_id)
        index = self._load(record)
        ranking = self._engine.rank(index, query, _method(record, method), max_results)
        limit = self.settings.engine.selection.min_relevance
        hits = tuple(hit for hit in ranking.hits if hit.relevance >= limit)
        found = Ranking(ranking.method, hits, ranking.missing_phrases)
        return search_reply(index, found, query, self._changed(record))

    def retrieve(self, document_id: str, question: str, token_budget: int, method: str) -> str:
        """A reply that is within the budget as a whole, not only its excerpts."""
        record = self.record(document_id)
        index = self._load(record)
        changed = self._changed(record)
        limit = _budget(token_budget).available(self.counter.count_type)
        allowance = token_budget

        def show(result: ContextResult) -> str:
            return context_reply(result, index, self.settings.max_budget, changed)

        while True:
            result = self._engine.build_context(
                index, question, self.counter, _budget(allowance), _method(record, method)
            )
            reply = show(result)
            excess = self.counter.count(reply) - limit
            left_out = self._best_left_out(result, index, question)
            if left_out is not None:
                part = with_best_part(
                    result,
                    index,
                    question,
                    left_out,
                    self.counter.count,
                    lambda found: self.counter.count(show(found)),
                    limit,
                )
                if part is not None:
                    return show(part)
            if excess <= 0 or result.status in (Status.NO_MATCH, Status.BUDGET_INSUFFICIENT):
                return reply
            allowance = max(1, allowance - excess)

    def select(
        self, document_id: str, question: str, token_budget: int
    ) -> tuple[DocumentRecord, DocumentIndex, ContextResult]:
        """The passages themselves, with the search that `auto` uses."""
        record = self.record(document_id)
        index = self._load(record)
        method = _method(record, AUTO)
        budget = _budget(token_budget)
        return (
            record,
            index,
            self._engine.build_context(index, question, self.counter, budget, method),
        )

    # Details

    def _best_left_out(
        self, result: ContextResult, index: DocumentIndex, question: str
    ) -> int | None:
        """The most relevant passage, if it did not fit."""
        omissions = result.selection.omissions
        if not omissions or omissions[0].reason != "budget":
            return None
        first = omissions[0]  # the omissions are ranked, but selected passages may come before
        if result.status is Status.BUDGET_INSUFFICIENT:
            return first.chunk
        if not first.outranks_selected:
            return None
        limit = self.settings.engine.selection.min_relevance
        hits = self._engine.rank(index, question, result.method).hits
        best = next((hit.chunk for hit in hits if hit.relevance >= limit), None)
        return best if best == first.chunk else None

    def semantic_problem(self) -> str | None:
        """Why there is no semantic search, or None if there is."""
        try:
            self._embedder()
        except TokenlessError as error:
            return error.message
        return None

    def _prepare_automatically(self, index: DocumentIndex, progress: Progress) -> tuple[bool, str]:
        try:
            model_id = self._embedder().model_id
        except TokenlessError as error:
            return False, f"Keyword search only. {error.message}"
        if index.chunks and self._store.load_vectors(index.key, model_id) is None:
            count, limit = len(index.chunks), self.settings.embed_limit
            if count > limit:
                return False, (
                    f"Keyword search only: {count} passages are more than the automatic limit of "
                    f"{limit}. method='hybrid' prepares semantic search, which can take minutes."
                )
            self._embed(index, progress)
        return True, ""

    def _embed(self, index: DocumentIndex, progress: Progress) -> None:
        """As the engine does it, but in steps, so that progress is visible and it can stop."""
        provider = self._embedder()
        texts = [chunk.search_text for chunk in index.chunks]
        vectors: list[list[Vector]] = []
        for start in range(0, len(texts), _BATCH):
            progress.step(f"Preparing semantic search: {start} of {len(texts)} passages")
            vectors.extend(provider.embed_passages(texts[start : start + _BATCH]))
        self._store.save_vectors(index.key, provider.model_id, vectors)

    def _embedder(self) -> EmbeddingProvider:
        with self._embedder_lock:
            if self._provider is None:
                self._provider = self._load_embedder()
            return self._provider

    def _load_reviewed_model(self) -> EmbeddingProvider:
        name = self.settings.embedding_model
        if name is None:
            raise TokenlessError(
                ErrorCode.EMBEDDING_UNAVAILABLE,
                "Semantic search is turned off in the configuration of the server.",
                stage="embedding",
            )
        folder = self.settings.data_dir / "models"
        if not (folder / name).is_dir():
            # With the folder, because the server may use another one than the command does.
            raise TokenlessError(
                ErrorCode.EMBEDDING_UNAVAILABLE,
                "The model for semantic search is not installed. The user can install it with "
                f"tokenless setup --tokenizer none --embedding-model {name} "
                f'--data-dir "{folder.absolute().parent}"',
                stage="embedding",
            )
        return load_embedding_model(name, folder)

    def _load(self, record: DocumentRecord) -> DocumentIndex:
        index = self._store.load(record.index_key)
        if index is None:  # deleted by another program, or replaced after the file changed
            self._forget(record)
            raise _not_ingested()
        return index

    def _forget(self, record: DocumentRecord) -> None:
        with self._records_lock:
            if self._records.get(record.id) is record:
                del self._records[record.id]

    def _changed(self, record: DocumentRecord) -> bool:
        return _signature(record.path) != record.signature


def _method(record: DocumentRecord, requested: str) -> str:
    if requested != AUTO:
        return requested
    return "hybrid" if record.semantic else "bm25"


def _budget(tokens: int) -> TokenBudget:
    # The reply is counted as a whole, so nothing is reserved for what a host adds around it.
    return TokenBudget(tokens, overhead_tokens=0)


def _pages_with(index: DocumentIndex, code: str) -> tuple[int, ...]:
    return tuple(page.number for page in index.pages if code in page.warnings)


def _signature(path: Path) -> tuple[int, int] | None:
    try:
        found = path.stat()
    except OSError:
        return None
    return found.st_mtime_ns, found.st_size


def _not_ingested() -> ServerError:
    return ServerError(
        ServerErrorCode.DOCUMENT_NOT_INGESTED,
        "No current document has this ID in this session. Call ingest_document with the path of "
        "the PDF first. It is fast if the PDF was read before.",
    )
