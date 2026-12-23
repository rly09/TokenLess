"""Parser adapters producing the canonical document model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tokenless_core.parsers.base import Parser
from tokenless_core.parsers.isolated import IsolatedParser

if TYPE_CHECKING:
    from tokenless_core.parsers.pdfium_parser import PdfiumParser

__all__ = ["IsolatedParser", "Parser", "PdfiumParser"]


def __getattr__(name: str) -> object:
    """Load PDFium only on request, so that an application normally never has it in its process."""
    if name == "PdfiumParser":
        from tokenless_core.parsers.pdfium_parser import PdfiumParser

        return PdfiumParser
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
