"""TokenLess core engine: local PDF extraction and conservative optimization."""

from tokenless_core.config import EngineConfig, FurnitureOptions, Limits, load_config
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.models import Document, OptimizedDocument
from tokenless_core.pipeline import ingest, optimize
from tokenless_core.reporting import TokenReport, build_token_report
from tokenless_core.serialization import raw_text, to_markdown, to_plain_text

__all__ = [
    "Document",
    "EngineConfig",
    "ErrorCode",
    "FurnitureOptions",
    "Limits",
    "OptimizedDocument",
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
