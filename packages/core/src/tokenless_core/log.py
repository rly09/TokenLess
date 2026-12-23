"""Operational logging that cannot carry document content.

Only allow-listed fields are accepted, and string values must be short identifiers,
so a caller cannot log extracted text, file names or paths by accident.
"""

from __future__ import annotations

import logging
import re

LOGGER = logging.getLogger("tokenless")
LOGGER.addHandler(logging.NullHandler())

ALLOWED_FIELDS = frozenset(
    {
        "stage",
        "code",
        "exit_code",
        "page",
        "page_count",
        "size_bytes",
        "duration_ms",
        "count",
        "parser",
    }
)
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.\-]{1,64}\Z")


def log_event(event: str, *, level: int = logging.INFO, **fields: int | float | str) -> None:
    unknown = fields.keys() - ALLOWED_FIELDS
    if unknown:
        raise ValueError(f"Log fields not allow-listed: {sorted(unknown)}")
    for key, value in fields.items():
        if isinstance(value, str) and not _IDENTIFIER.match(value):
            raise ValueError(f"Log field {key!r} must be a short identifier")
    details = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
    LOGGER.log(level, "%s %s", event, details)
