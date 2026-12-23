from __future__ import annotations

from tokenless_core.models import Document, OptimizedDocument


def raw_text(document: Document) -> str:
    """The baseline: unmodified parser text, with no page markers or cleanup."""
    return "\n".join(page.raw_text for page in document.pages)


def to_plain_text(document: OptimizedDocument, *, page_markers: bool = True) -> str:
    parts = list(document.running_text)
    for page in document.pages:
        if page_markers:
            parts.append(f"<!-- p{page.number} -->")
        parts.extend(block.text for block in page.blocks)
    return "\n\n".join(parts) + "\n"
