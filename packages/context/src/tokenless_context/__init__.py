"""Portable context packs: what is known about a task, with its evidence, for any AI tool.

Everything in `__all__` is the public interface (docs/CONTEXT_PACKS.md). It uses no network and no
AI model. Search, budgets and token counts come from `tokenless_core`.
"""

from importlib.metadata import PackageNotFoundError, version

from tokenless_context.caution import Caution, cautions
from tokenless_context.codec import digest, dumps, loads, to_dict
from tokenless_context.errors import PackError, PackErrorCode
from tokenless_context.evidence import QuoteCheck, add_document_evidence, check_evidence
from tokenless_context.files import read_pack, write_new
from tokenless_context.form import REQUEST, FormReply, add_reply, parse_reply
from tokenless_context.model import (
    FORMAT,
    KINDS,
    STATUSES,
    VERSION,
    Code,
    Entry,
    Evidence,
    Origin,
    Pack,
    PackBuilder,
    Quote,
    Source,
)
from tokenless_context.render import (
    LeftOut,
    RenderedPack,
    render_pack,
    render_selected,
    to_markdown,
)
from tokenless_context.search import PackHit, PackIndex
from tokenless_context.store import (
    DEFAULT_SPACE,
    FILE_NAME,
    Imported,
    OnConflict,
    PackStore,
    PackSummary,
    check_space,
)

try:
    __version__ = version("tokenless-context")
except PackageNotFoundError:  # the source folder is on the path, but nothing is installed
    __version__ = "0+unknown"

__all__ = [
    "DEFAULT_SPACE",
    "FILE_NAME",
    "FORMAT",
    "KINDS",
    "REQUEST",
    "STATUSES",
    "VERSION",
    "Caution",
    "Code",
    "Entry",
    "Evidence",
    "FormReply",
    "Imported",
    "LeftOut",
    "OnConflict",
    "Origin",
    "Pack",
    "PackBuilder",
    "PackError",
    "PackErrorCode",
    "PackHit",
    "PackIndex",
    "PackStore",
    "PackSummary",
    "Quote",
    "QuoteCheck",
    "RenderedPack",
    "Source",
    "__version__",
    "add_document_evidence",
    "add_reply",
    "cautions",
    "check_evidence",
    "check_space",
    "digest",
    "dumps",
    "loads",
    "parse_reply",
    "read_pack",
    "render_pack",
    "render_selected",
    "to_dict",
    "to_markdown",
    "write_new",
]
