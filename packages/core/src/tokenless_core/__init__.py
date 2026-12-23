"""TokenLess core engine: local PDF extraction and conservative optimization."""

from tokenless_core.config import (
    ChunkingOptions,
    EngineConfig,
    FurnitureOptions,
    Limits,
    RetrievalOptions,
    SelectionOptions,
    load_config,
)
from tokenless_core.engine import ContextEngine, ContextResult
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.indexing import DocumentIndex, IndexStore
from tokenless_core.models import Document, OptimizedDocument
from tokenless_core.pipeline import ingest, optimize
from tokenless_core.reporting import TokenReport, build_token_report
from tokenless_core.selection import Status, TokenBudget
from tokenless_core.serialization import raw_text, to_markdown, to_plain_text

__all__ = [
    "ChunkingOptions",
    "ContextEngine",
    "ContextResult",
    "Document",
    "DocumentIndex",
    "EngineConfig",
    "ErrorCode",
    "FurnitureOptions",
    "IndexStore",
    "Limits",
    "OptimizedDocument",
    "RetrievalOptions",
    "SelectionOptions",
    "Status",
    "TokenBudget",
    "TokenReport",
    "TokenlessError",
    "build_token_report",
    "ingest",
    "load_config",
    "optimize",
    "raw_text",
    "to_markdown",
    "to_plain_text",
]
