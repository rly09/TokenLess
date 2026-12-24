"""Persistent local document index."""

from tokenless_core.indexing.document import DocumentIndex, PageRecord, build_index, index_key
from tokenless_core.indexing.store import IndexStore

__all__ = ["DocumentIndex", "IndexStore", "PageRecord", "build_index", "index_key"]
