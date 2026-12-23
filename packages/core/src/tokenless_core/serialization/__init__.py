"""Renderers for optimized documents. Rendering never drops blocks."""

from tokenless_core.serialization.markdown import render_blocks, to_markdown
from tokenless_core.serialization.plain import raw_text, to_plain_text

__all__ = ["raw_text", "render_blocks", "to_markdown", "to_plain_text"]
