"""Several indexed documents as one, so that the retrievers of the engine can rank across them.

Scores of separate indexes cannot be compared, because the rarity of a word differs. Here the
chunks are numbered through and the term statistics are joined, and the engine does the rest.
"""

from __future__ import annotations

import threading
from bisect import bisect_right
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, replace

from tokenless_core import DocumentIndex, RetrievalOptions
from tokenless_core.chunking import Chunk
from tokenless_core.retrieval import (
    Bm25Retriever,
    HybridRetriever,
    Query,
    Ranking,
    Retriever,
    SemanticRetriever,
    TermIndex,
)
from tokenless_core.retrieval.embeddings import Vector
from tokenless_desktop.errors import AppError
from tokenless_desktop.services.library import Library
from tokenless_desktop.storage import Document, DocumentState

_MAX_CORPORA = 4
AUTO = "auto"
METHODS = (AUTO, "bm25", "semantic", "hybrid")


@dataclass(frozen=True, slots=True)
class Corpus:
    documents: tuple[Document, ...]
    starts: tuple[int, ...]  # number of the first chunk of each document
    chunks: tuple[Chunk, ...]
    terms: TermIndex
    vectors: tuple[Sequence[Vector], ...] | None  # None: only keyword search

    def document(self, chunk: int) -> Document:
        return self.documents[bisect_right(self.starts, chunk) - 1]


@dataclass(frozen=True, slots=True)
class Ranked:
    corpus: Corpus
    ranking: Ranking
    notes: tuple[str, ...]


def join(parts: Sequence[tuple[Document, DocumentIndex, list[list[Vector]] | None]]) -> Corpus:
    starts: list[int] = []
    chunks: list[Chunk] = []
    lengths: list[int] = []
    postings: dict[str, dict[int, int]] = {}
    vectors: list[Sequence[Vector]] | None = []
    for _, index, found in parts:
        start = len(chunks)
        starts.append(start)
        chunks.extend(replace(chunk, order=chunk.order + start) for chunk in index.chunks)
        lengths.extend(index.terms.lengths)
        for term, counts in index.terms.postings.items():
            joined = postings.setdefault(term, {})
            joined.update((order + start, count) for order, count in counts.items())
        vectors = None if vectors is None or found is None else [*vectors, *found]
    return Corpus(
        documents=tuple(document for document, _, _ in parts),
        starts=tuple(starts),
        chunks=tuple(chunks),
        terms=TermIndex(tuple(lengths), postings),
        vectors=None if vectors is None else tuple(vectors),
    )


class CorpusRanker:
    def __init__(self, library: Library) -> None:
        self._library = library
        self._options: RetrievalOptions = library.settings.engine.retrieval
        self._cache: OrderedDict[tuple[tuple[str, ...], bool], Corpus] = OrderedDict()
        self._lock = threading.Lock()

    def rank(
        self, question: str, document_ids: Sequence[str] | None, method: str, top_k: int
    ) -> Ranked:
        """`document_ids` is None for the whole library. Documents that are not ready are named."""
        wanted = None if document_ids is None else set(document_ids)
        scope = [d for d in self._library.documents() if wanted is None or d.id in wanted]
        ready = [document for document in scope if document.state is DocumentState.READY]
        notes = []
        if len(ready) < len(scope):
            notes.append(f"{_documents(len(scope) - len(ready))} not indexed, so not searched.")
        # The marks on the documents are from an earlier run. The model may be gone since.
        if method != "bm25" and self._library.semantic_problem() is not None:
            ready = [replace(document, semantic=False) for document in ready]
        method, ready, note = _choose(method, ready)
        if note:
            notes.append(note)
        corpus = self._corpus(ready, semantic=method != "bm25")
        if skipped := len(ready) - len(corpus.documents):
            notes.append(f"{_documents(skipped)} being read again, so not searched.")
        ranking = self._retriever(corpus, method).retrieve(Query.parse(question), top_k)
        if ranking.missing_phrases:
            notes.append("A phrase in quotation marks does not occur in the text.")
        return Ranked(corpus, ranking, tuple(notes))

    def forget(self) -> None:
        """Drop the texts that are in memory, after a document was deleted."""
        with self._lock:
            self._cache.clear()

    def _corpus(self, documents: Sequence[Document], *, semantic: bool) -> Corpus:
        key = (tuple(f"{d.id}:{d.index_key}" for d in documents), semantic)
        with self._lock:
            found = self._cache.get(key)
            if found is not None:
                self._cache.move_to_end(key)
                # Names may have changed since.
                return replace(found, documents=tuple(documents))
        parts = []
        for document in documents:
            try:
                index = self._library.load_index(document)
                vectors = self._library.load_vectors(document) if semantic else None
            except AppError:
                continue  # deleted or replaced a moment ago, or its damaged index is rebuilt
            parts.append((document, index, vectors))
        corpus = join(parts)
        with self._lock:
            if len(parts) == len(documents):
                self._cache[key] = corpus
                if len(self._cache) > _MAX_CORPORA:
                    self._cache.popitem(last=False)
        return corpus

    def _retriever(self, corpus: Corpus, method: str) -> Retriever:
        lexical = Bm25Retriever(corpus.chunks, corpus.terms, self._options)
        if method == "bm25" or not corpus.vectors:
            return lexical
        semantic = SemanticRetriever(corpus.vectors, self._library.embedder())
        if method == "semantic":
            return semantic
        options = self._options
        parts = ((lexical, options.lexical_weight), (semantic, options.semantic_weight))
        return HybridRetriever(parts, options.rrf_k)


def _choose(method: str, documents: list[Document]) -> tuple[str, list[Document], str]:
    prepared = [document for document in documents if document.semantic]
    missing = len(documents) - len(prepared)
    if method == "bm25" or (method == AUTO and not documents):
        return "bm25", documents, ""
    if method == AUTO:
        if not missing:
            return "hybrid", documents, ""
        return "bm25", documents, ""
    if not prepared:
        return "bm25", documents, "Search by meaning is not available, so keywords were used."
    note = f"{_documents(missing)} not prepared for search by meaning, so not searched."
    return method, prepared, note if missing else ""


def _documents(count: int) -> str:
    return "1 document is" if count == 1 else f"{count} documents are"
