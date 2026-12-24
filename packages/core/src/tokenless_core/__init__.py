"""TokenLess core engine: local PDF extraction, search and context within a token budget.

Everything in `__all__` is the public interface for applications. `tokenless_core.integration` has
the building blocks for programs that need more control. Every other module is internal and can
change at any time. The rules are in docs/PYTHON_API.md.
"""

from importlib.metadata import PackageNotFoundError, version

from tokenless_core.config import (
    ChunkingOptions,
    EngineConfig,
    FurnitureOptions,
    Limits,
    RetrievalOptions,
    SelectionOptions,
    default_data_dir,
    load_config,
)
from tokenless_core.engine import ContextEngine, ContextResult, ContextWarning
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.indexing import DocumentIndex, IndexStore
from tokenless_core.models import Document, OptimizedDocument
from tokenless_core.pipeline import ingest, optimize
from tokenless_core.reporting import TokenReport, build_token_report
from tokenless_core.retrieval.embeddings import load_embedding_model
from tokenless_core.selection import Status, TokenBudget
from tokenless_core.serialization import raw_text, to_markdown, to_plain_text
from tokenless_core.tokenizers import EstimatedCounter, TiktokenCounter, TokenCounter

try:
    __version__ = version("tokenless-core")
except PackageNotFoundError:  # the source folder is on the path, but nothing is installed
    __version__ = "0+unknown"

__all__ = [
    "ChunkingOptions",
    "ContextEngine",
    "ContextResult",
    "ContextWarning",
    "Document",
    "DocumentIndex",
    "EngineConfig",
    "ErrorCode",
    "EstimatedCounter",
    "FurnitureOptions",
    "IndexStore",
    "Limits",
    "OptimizedDocument",
    "RetrievalOptions",
    "SelectionOptions",
    "Status",
    "TiktokenCounter",
    "TokenBudget",
    "TokenCounter",
    "TokenReport",
    "TokenlessError",
    "__version__",
    "build_token_report",
    "default_data_dir",
    "ingest",
    "load_config",
    "load_embedding_model",
    "optimize",
    "raw_text",
    "to_markdown",
    "to_plain_text",
]
