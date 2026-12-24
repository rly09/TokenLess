"""Import, index and delete documents.

Originals are only read. The library works on its own copy, so that citations stay correct if
the original is moved, changed or deleted.
"""

from __future__ import annotations

import shutil
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import CancelledError
from dataclasses import dataclass
from pathlib import Path

from tokenless_core import ContextEngine, DocumentIndex, ErrorCode, IndexStore, TokenlessError
from tokenless_core.indexing import index_key
from tokenless_core.intake import read_source
from tokenless_core.log import log_event
from tokenless_core.parsers import IsolatedParser, Parser
from tokenless_core.retrieval.embeddings import EmbeddingProvider, Vector, load_embedding_model
from tokenless_desktop.errors import AppError, AppErrorCode, invalid, not_found
from tokenless_desktop.services.jobs import WorkQueue
from tokenless_desktop.settings import AppSettings
from tokenless_desktop.storage import Collection, Document, DocumentState, LibraryStore
from tokenless_desktop.storage.lock import FolderLock

_BATCH = 16  # passages embedded between two progress updates
_MAX_NAME = 200
EMBEDDING_FAILED = "embedding_failed"


@dataclass(frozen=True, slots=True)
class Activity:
    """What is being done with a document now, or what failed. Kept in memory only."""

    stage: str  # "reading", "embedding" or EMBEDDING_FAILED
    done: int = 0
    total: int = 0


class Library:
    def __init__(
        self,
        settings: AppSettings,
        *,
        parser: Parser | None = None,
        load_embedder: Callable[[], EmbeddingProvider] | None = None,
        release_file: Callable[[Path], None] = lambda path: None,
    ) -> None:
        self.settings = settings
        # First, because the steps below would disturb an application that is already running.
        self._folder_lock = _lock(settings.data_dir)
        try:
            self.store = LibraryStore(settings.library_path)
            self.indexes = IndexStore(settings.index_path)
            settings.documents_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.rmtree(settings.incoming_dir, ignore_errors=True)  # imports that were cut off
            settings.incoming_dir.mkdir(mode=0o700)
        except OSError as error:
            self._folder_lock.release()
            raise _storage_failed() from error
        except (AppError, TokenlessError):
            self._folder_lock.release()
            raise
        parser = parser or IsolatedParser()
        self._parser_id = parser.parser_id
        self._engine = ContextEngine(self.indexes, settings.engine, parser)
        self._load_embedder = load_embedder or self._load_reviewed_model
        self._release_file = release_file
        self._provider: EmbeddingProvider | None = None
        self._provider_problem: str | None = None
        self._provider_lock = threading.Lock()
        self._activity: dict[str, Activity] = {}
        # Held while a result is stored or a document is deleted, so that neither undoes the other.
        self._change = threading.Lock()
        self._reading = WorkQueue("tokenless-read", settings.parsers)
        self._embedding = WorkQueue("tokenless-embed", 1)

    def resume(self) -> None:
        """Continue what the last run did not finish, and rebuild indexes of older versions."""
        for document in reversed(self.store.documents()):
            expected = index_key(document.content_hash, self._parser_id, self.settings.engine)
            ready = document.state is DocumentState.READY and document.index_key == expected
            if ready:
                if not document.semantic:
                    self._submit_embedding(document.id)
            elif document.state is not DocumentState.FAILED:
                self._submit_reading(document.id)

    def close(self) -> None:
        self._reading.stop()
        self._embedding.stop()
        self._folder_lock.release()

    # Documents

    def documents(self) -> list[Document]:
        return self.store.documents()

    def document(self, document_id: str) -> Document:
        found = self.store.document(document_id)
        if found is None:
            raise not_found("document")
        return found

    def activity(self, document_id: str) -> Activity | None:
        return self._activity.get(document_id)

    def path(self, document: Document) -> Path:
        return self.settings.documents_dir / f"{document.id}.pdf"

    def incoming_file(self) -> Path:
        """A new path for an upload. `add` takes the file over."""
        return self.settings.incoming_dir / f"{uuid.uuid4().hex}.pdf"

    def add(
        self, incoming: Path, name: str, collection_id: str | None = None
    ) -> tuple[Document, bool]:
        """Take a file from `incoming_file`. Returns the document and whether it is new.

        If the document is known but its copy is missing, the file becomes the new copy.
        """
        restored = False
        try:
            source = read_source(incoming, self.settings.engine.limits)
            document = Document(
                id=uuid.uuid4().hex,
                content_hash=source.content_hash,
                name=_clean_name(name),
                size_bytes=source.size_bytes,
                added_at=time.time(),
            )
            with self._change:
                known = self.store.document_with_content(source.content_hash)
                if known is None:
                    # The entry comes first: a crash then leaves a visible document without a
                    # file, never a hidden file without a document.
                    self.store.add_document(document)
                    try:
                        incoming.replace(self.path(document))
                    except OSError as error:
                        self.store.delete_document(document.id)
                        raise _storage_failed() from error
                elif restored := not self.path(known).exists():
                    try:
                        incoming.replace(self.path(known))
                    except OSError as error:
                        raise _storage_failed() from error
        finally:
            incoming.unlink(missing_ok=True)
        added = known or document
        if known is None or (restored and known.state is not DocumentState.READY):
            self._submit_reading(added.id)
        if collection_id is not None:
            self.store.set_member(collection_id, added.id, member=True)
        return self.document(added.id), known is None

    def retry(self, document_id: str) -> None:
        document = self.document(document_id)
        if document.state is DocumentState.FAILED:
            self.indexes.delete(document.content_hash)  # it may be the damaged part
            self._submit_reading(document_id)
        elif self._has_failed_embedding(document_id):
            self._submit_embedding(document_id)

    def rename(self, document_id: str, name: str) -> None:
        if not self.store.update_document(document_id, name=_clean_name(name)):
            raise not_found("document")

    def delete(self, document_id: str) -> None:
        """Delete the copy, the index, the vectors and the evidence. Never the original."""
        with self._change:
            document = self.document(document_id)
            path = self.path(document)
            self._release_file(path)
            try:
                path.unlink(missing_ok=True)
            except OSError as error:
                raise _storage_failed() from error
            self.indexes.delete(document.content_hash)
            # Last, so that the document stays visible if one of the steps before fails.
            self.store.delete_document(document_id)
            if self._has_failed_embedding(document_id):
                self._activity.pop(document_id, None)
        log_event("document_deleted")

    def delete_everything(self) -> int:
        """All documents with their data, all collections and all conversations."""
        documents = self.store.documents()
        for document in documents:
            self.delete(document.id)
        for conversation in self.store.conversations():
            self.store.delete_conversation(conversation.id)
        for collection in self.store.collections():
            self.store.delete_collection(collection.id)
        return len(documents)

    def storage_bytes(self) -> dict[str, int]:
        copies = sum(_size(path) for path in self.settings.documents_dir.glob("*.pdf"))
        return {
            "documents": copies,
            "index": _size(self.settings.index_path),
            "library": _size(self.settings.library_path),
        }

    # Collections

    def collections(self) -> list[Collection]:
        return self.store.collections()

    def add_collection(self, name: str) -> str:
        collection_id = uuid.uuid4().hex
        self.store.save_collection(collection_id, _clean_name(name))
        return collection_id

    def rename_collection(self, collection_id: str, name: str) -> None:
        self._require_collection(collection_id)
        self.store.save_collection(collection_id, _clean_name(name))

    def delete_collection(self, collection_id: str) -> None:
        if not self.store.delete_collection(collection_id):
            raise not_found("collection")

    def set_member(self, collection_id: str, document_id: str, *, member: bool) -> None:
        self._require_collection(collection_id)
        self.document(document_id)
        self.store.set_member(collection_id, document_id, member=member)

    def _require_collection(self, collection_id: str) -> None:
        if all(collection.id != collection_id for collection in self.store.collections()):
            raise not_found("collection")

    # Indexing

    def load_index(self, document: Document) -> DocumentIndex:
        """Raises NOT_READY if there is no usable index. It is then built again."""
        try:
            index = self.indexes.load(document.index_key) if document.index_key else None
        except TokenlessError as error:
            raise self._rebuild(document, error) from error
        if index is None:
            if document.state is DocumentState.READY:  # a new engine version dropped its index
                self._submit_reading(document.id)
            raise AppError(AppErrorCode.NOT_READY, "This document is not indexed yet.")
        return index

    def load_vectors(self, document: Document) -> list[list[Vector]]:
        vectors = None
        if document.index_key:
            model_id = self.embedder().model_id
            try:
                vectors = self.indexes.load_vectors(document.index_key, model_id)
            except TokenlessError as error:
                raise self._rebuild(document, error) from error
        if vectors is None:
            raise AppError(AppErrorCode.NOT_READY, "Search by meaning is not prepared yet.")
        return vectors

    def _rebuild(self, document: Document, error: TokenlessError) -> Exception:
        """Replace the damaged index of one document. Returns the error to raise."""
        if isinstance(error.__cause__, sqlite3.Error):
            return error  # the whole file is locked or damaged, not one entry
        with self._change:
            if self.store.document(document.id) is not None:
                self.indexes.delete(document.content_hash)
                self._submit_reading(document.id)
        log_event("damaged_index_replaced")
        return AppError(AppErrorCode.NOT_READY, "This document is being read again.")

    def embedder(self) -> EmbeddingProvider:
        """Loaded once. Raises the same error every time if it is not installed."""
        with self._provider_lock:
            if self._provider is None:
                try:
                    self._provider = self._load_embedder()
                except TokenlessError as error:
                    self._provider_problem = error.message
                    raise
                self._provider_problem = None
            return self._provider

    def semantic_problem(self) -> str | None:
        """Why there is no search by meaning, or None if there is."""
        try:
            self.embedder()
        except TokenlessError:
            return self._provider_problem
        return None

    def _submit_reading(self, document_id: str) -> None:
        self.store.update_document(
            document_id,
            state=DocumentState.QUEUED.value,
            error_code=None,
            error_message=None,
            semantic=False,
        )
        self._reading.submit(document_id, lambda: self._read(document_id))

    def _has_failed_embedding(self, document_id: str) -> bool:
        activity = self._activity.get(document_id)
        return activity is not None and activity.stage == EMBEDDING_FAILED

    def _submit_embedding(self, document_id: str) -> None:
        if self._has_failed_embedding(document_id):
            self._activity.pop(document_id, None)
        self._embedding.submit(document_id, lambda: self._embed(document_id))

    def _read(self, document_id: str) -> None:
        document = self.store.document(document_id)
        if document is None:
            return
        self.store.update_document(document_id, state=DocumentState.INDEXING.value)
        self._activity[document_id] = Activity("reading")
        try:
            index = self._engine.index(self.path(document))
            changes: dict[str, object] = {
                "state": DocumentState.READY.value,
                "page_count": len(index.pages),
                "passage_count": len(index.chunks),
                "index_key": index.key,
                "semantic": False,
                "pages_without_text": [
                    page.number for page in index.pages if "OCR_REQUIRED" in page.warnings
                ],
            }
        except TokenlessError as error:
            changes = _failure(error.code.value, error.message)
        except Exception as error:  # never leave a document in the state "indexing"
            log_event("indexing_failed", code=type(error).__name__)
            changes = _failure("UNEXPECTED", "An unexpected error occurred while indexing.")
        finally:
            self._activity.pop(document_id, None)
        with self._change:
            if self.store.update_document(document_id, **changes):
                if changes["state"] == DocumentState.READY.value:
                    self._submit_embedding(document_id)
            elif self.store.document_with_content(document.content_hash) is None:
                self.indexes.delete(document.content_hash)  # it was deleted while it was read

    def _embed(self, document_id: str) -> None:
        """In steps, so that progress is visible and it stops if the document is deleted."""
        document = self.store.document(document_id)
        if document is None or document.state is not DocumentState.READY:
            return
        try:
            provider = self.embedder()
        except TokenlessError:
            return  # keyword search works without it
        failed = False
        try:
            index = self.load_index(document)
            if index.chunks and self.indexes.load_vectors(index.key, provider.model_id) is None:
                texts = [chunk.search_text for chunk in index.chunks]
                vectors: list[list[Vector]] = []
                for start in range(0, len(texts), _BATCH):
                    self._embedding.check()
                    if self.store.document(document_id) is None:
                        return
                    self._activity[document_id] = Activity("embedding", start, len(texts))
                    vectors.extend(provider.embed_passages(texts[start : start + _BATCH]))
                with self._change:
                    if self.store.document(document_id) is None:
                        return
                    self.indexes.save_vectors(index.key, provider.model_id, vectors)
            self.store.update_document(document_id, semantic=True)
        except CancelledError:  # the application stops
            raise
        except Exception as error:  # a full disk, for example: say so, and offer another try
            log_event("embedding_failed", code=type(error).__name__)
            # An index that is being built again is not a failure.
            failed = not (isinstance(error, AppError) and error.code is AppErrorCode.NOT_READY)
        finally:
            with self._change:
                if failed and self.store.document(document_id) is not None:
                    self._activity[document_id] = Activity(EMBEDDING_FAILED)
                else:
                    self._activity.pop(document_id, None)

    def _load_reviewed_model(self) -> EmbeddingProvider:
        name = self.settings.embedding_model
        if name is None or not (self.settings.models_dir / name).is_dir():
            raise TokenlessError(
                ErrorCode.EMBEDDING_UNAVAILABLE,
                "The model for search by meaning is not installed.",
                stage="embedding",
            )
        return load_embedding_model(name, self.settings.models_dir)


def _lock(folder: Path) -> FolderLock:
    try:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        return FolderLock(folder / "running.lock")
    except BlockingIOError as error:
        raise AppError(
            AppErrorCode.ALREADY_RUNNING,
            "TokenLess is already running with this library. Use its open window, or close it.",
        ) from error
    except OSError as error:
        raise _storage_failed() from error


def _failure(code: str, message: str) -> dict[str, object]:
    return {"state": DocumentState.FAILED.value, "error_code": code, "error_message": message}


def _clean_name(name: str) -> str:
    """A name to show. It is never used as a path."""
    printable = "".join(char if char.isprintable() else " " for char in name)
    cleaned = " ".join(printable.split())[:_MAX_NAME]
    if not cleaned:
        raise invalid("The name must not be empty.")
    return cleaned


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _storage_failed() -> AppError:
    return AppError(
        AppErrorCode.STORAGE_FAILED,
        "The file could not be stored or removed. Check the free space and the permissions.",
    )
