"""The context engine: index a PDF once, then answer each question with selected passages."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from tokenless_core.config import EngineConfig
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.indexing import DocumentIndex, IndexStore, build_index, index_key
from tokenless_core.intake import read_source
from tokenless_core.log import log_event
from tokenless_core.parsers import IsolatedParser, Parser
from tokenless_core.pipeline import ingest_source, optimize
from tokenless_core.retrieval import (
    Bm25Retriever,
    HybridRetriever,
    Query,
    Ranking,
    Retriever,
    SemanticRetriever,
)
from tokenless_core.retrieval.embeddings import EmbeddingProvider
from tokenless_core.selection import Selection, Status, TokenBudget, select_context
from tokenless_core.tokenizers import TokenCounter

METHODS = ("bm25", "semantic", "hybrid")


@dataclass(frozen=True, slots=True)
class ContextWarning:
    code: str
    message: str
    pages: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class ContextResult:
    """The answer to `ContextEngine.build_context`. `selection` contains document text."""

    status: Status
    method: str
    selection: Selection
    tokenizer_id: str
    count_type: str
    context_tokens: int
    prompt_tokens: int  # context, instructions, question and page marks
    document_tokens: int  # everything the parser extracted, with the same tokenizer
    budget_tokens: int
    warnings: tuple[ContextWarning, ...]

    @property
    def context(self) -> str:
        return self.selection.rendered.text

    @property
    def prompt(self) -> str:
        return self.selection.prompt

    @property
    def pages(self) -> tuple[int, ...]:
        return self.selection.rendered.pages

    @property
    def reduction_percent(self) -> float:
        """Context compared with the extracted text. Not a saving on a provider's bill."""
        if not self.document_tokens or not self.context:
            return 0.0
        return 100 * (self.document_tokens - self.context_tokens) / self.document_tokens

    def to_dict(self) -> dict[str, object]:
        chosen = self.selection
        return {
            "status": self.status.value,
            "method": self.method,
            "context": self.context,
            "pages": self.pages,
            "sources": [
                {"page": s.page_number, "block": s.block_id, "start": s.start, "end": s.end}
                for s in chosen.rendered.sources
            ],
            "omitted": [asdict(item) for item in chosen.omissions],
            "duplicates": [asdict(item) for item in chosen.rendered.duplicates],
            "tokens": {
                "tokenizer": self.tokenizer_id,
                "count_type": self.count_type,
                "document": self.document_tokens,
                "context": self.context_tokens,
                "prompt": self.prompt_tokens,
                "budget": self.budget_tokens,
                "budget_needed": chosen.budget_needed,
                "reduction_percent": round(self.reduction_percent, 2),
            },
            "term_coverage": round(chosen.coverage, 3),
            "missing_terms": chosen.missing_terms,
            "whole_document": chosen.whole_document,
            "warnings": [asdict(item) for item in self.warnings],
        }


class ContextEngine:
    """`embedder` is called once, at the first question that needs a semantic ranking."""

    def __init__(
        self,
        store: IndexStore,
        config: EngineConfig | None = None,
        parser: Parser | None = None,
        embedder: Callable[[], EmbeddingProvider] | None = None,
    ) -> None:
        self._store = store
        self._config = config or EngineConfig()
        self._parser = parser or IsolatedParser()
        self._load_embedder = embedder
        self._provider: EmbeddingProvider | None = None

    def index(self, path: Path) -> DocumentIndex:
        """Return the index of a PDF. The file is parsed only if no current index exists."""
        started = time.monotonic()
        source = read_source(path, self._config.limits)
        key = index_key(source.content_hash, self._parser.parser_id, self._config)
        found = self._store.load(key)
        index = found
        if index is None:
            document = ingest_source(source, self._config.limits, self._parser)
            index = build_index(
                optimize(document, self._config), self._config, self._parser.parser_id
            )
            self._store.save(index)
        self._store.remember_source(path, key)
        log_event(
            "index_built" if found is None else "index_reused",
            page_count=len(index.pages),
            count=len(index.chunks),
            duration_ms=round((time.monotonic() - started) * 1000),
        )
        return index

    def delete(self, path: Path) -> int:
        """Delete what was derived from a PDF. Returns the number of indexes deleted."""
        return self._store.delete(read_source(path, self._config.limits).content_hash)

    def rank(
        self, index: DocumentIndex, question: str, method: str = "bm25", top_k: int | None = None
    ) -> Ranking:
        """Chunks in order of relevance, without a budget."""
        retriever = self._retriever(index, method)
        return retriever.retrieve(Query.parse(question), top_k or self._config.retrieval.top_k)

    def build_context(
        self,
        index: DocumentIndex,
        question: str,
        counter: TokenCounter,
        budget: TokenBudget,
        method: str = "bm25",
    ) -> ContextResult:
        if not question.strip():
            raise TokenlessError(
                ErrorCode.INVALID_CONFIG, "The question is empty.", stage="retrieval"
            )
        ranking = self.rank(index, question, method)
        selection = select_context(
            index.chunks,
            index.terms,
            ranking,
            Query.parse(question),
            index.content_hash,
            counter,
            budget,
            self._config.selection,
        )
        return ContextResult(
            status=selection.status,
            method=method,
            selection=selection,
            tokenizer_id=counter.tokenizer_id,
            count_type=counter.count_type,
            context_tokens=counter.count(selection.rendered.text),
            prompt_tokens=selection.prompt_tokens,
            document_tokens=self.document_tokens(index, counter),
            budget_tokens=budget.max_prompt_tokens,
            warnings=self._warnings(index, ranking, selection),
        )

    def document_tokens(self, index: DocumentIndex, counter: TokenCounter) -> int:
        """Tokens of the complete extracted text, counted once for each tokenizer."""
        tokens = self._store.load_token_count(index.key, counter.tokenizer_id)
        if tokens is None:
            tokens = counter.count(index.raw_text)
            self._store.save_token_count(index.key, counter.tokenizer_id, tokens)
        return tokens

    def _retriever(self, index: DocumentIndex, method: str) -> Retriever:
        options = self._config.retrieval
        if method not in METHODS:
            raise TokenlessError(
                ErrorCode.INVALID_CONFIG,
                f"The retrieval method must be one of {', '.join(METHODS)}.",
                stage="retrieval",
            )
        lexical = Bm25Retriever(index.chunks, index.terms, options)
        if method == "bm25":
            return lexical
        semantic = self._semantic(index)
        if method == "semantic":
            return semantic
        parts = ((lexical, options.lexical_weight), (semantic, options.semantic_weight))
        return HybridRetriever(parts, options.rrf_k)

    def _semantic(self, index: DocumentIndex) -> SemanticRetriever:
        if self._provider is None:
            if self._load_embedder is None:
                raise TokenlessError(
                    ErrorCode.EMBEDDING_UNAVAILABLE,
                    "This method needs an embedding model. BM25 works without one.",
                    stage="embedding",
                )
            self._provider = self._load_embedder()
        model_id = self._provider.model_id
        vectors = self._store.load_vectors(index.key, model_id) if index.chunks else []
        if vectors is None:
            vectors = self._provider.embed_passages([c.search_text for c in index.chunks])
            self._store.save_vectors(index.key, model_id, vectors)
        return SemanticRetriever(vectors, self._provider)

    def _warnings(
        self, index: DocumentIndex, ranking: Ranking, selection: Selection
    ) -> tuple[ContextWarning, ...]:
        found = []
        if ranking.missing_phrases:
            count = len(ranking.missing_phrases)
            found.append(
                ContextWarning(
                    "PHRASE_NOT_FOUND", f"{count} quoted phrase(s) do not occur in the text."
                )
            )
        if selection.chunks and selection.coverage < self._config.selection.min_confidence:
            found.append(
                ContextWarning(
                    "LOW_RETRIEVAL_CONFIDENCE",
                    "Important words of the question are not in the selected text. "
                    "The document may not contain the answer.",
                )
            )
        for code, message in (
            ("OCR_REQUIRED", "These pages are images. Their text was not searched."),
            ("OCR_RECOMMENDED", "These pages are mostly graphics. Text in them was not searched."),
        ):
            pages = tuple(page.number for page in index.pages if code in page.warnings)
            if pages:
                found.append(ContextWarning(code, message, pages))
        return tuple(found)
