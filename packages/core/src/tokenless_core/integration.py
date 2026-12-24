"""Building blocks for integrations, such as the MCP server and the desktop application.

Use `tokenless_core` first: it covers indexing, questions and export. This module is for programs
that rank or render on their own, bring their own parser or model, or run a worker process.
It follows the same rules for changes as `tokenless_core` (docs/PYTHON_API.md).
"""

from tokenless_core.chunking import Chunk, Span
from tokenless_core.chunking.sentences import sentence_starts
from tokenless_core.indexing import index_key
from tokenless_core.intake import SourceFile, read_source
from tokenless_core.isolation import confined, limit_this_process
from tokenless_core.log import log_event
from tokenless_core.models import BlockType
from tokenless_core.parsers import IsolatedParser, Parser
from tokenless_core.retrieval import (
    Bm25Retriever,
    Hit,
    HybridRetriever,
    Query,
    Ranking,
    Retriever,
    SemanticRetriever,
    TermIndex,
)
from tokenless_core.retrieval.analysis import query_terms, terms
from tokenless_core.retrieval.embeddings import MODELS, EmbeddingProvider, ModelSpec, Vector
from tokenless_core.selection import (
    Omission,
    Rendered,
    Selection,
    SourceRef,
    render_context,
    render_prompt,
    select_context,
)

__all__ = [
    "MODELS",
    "BlockType",
    "Bm25Retriever",
    "Chunk",
    "EmbeddingProvider",
    "Hit",
    "HybridRetriever",
    "IsolatedParser",
    "ModelSpec",
    "Omission",
    "Parser",
    "Query",
    "Ranking",
    "Rendered",
    "Retriever",
    "Selection",
    "SemanticRetriever",
    "SourceFile",
    "SourceRef",
    "Span",
    "TermIndex",
    "Vector",
    "confined",
    "index_key",
    "limit_this_process",
    "log_event",
    "query_terms",
    "read_source",
    "render_context",
    "render_prompt",
    "select_context",
    "sentence_starts",
    "terms",
]
