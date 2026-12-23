from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode, TokenlessError

_STAGE = "validation"
_HEADER_WINDOW = 1024  # PDF readers accept the marker anywhere in the first 1024 bytes


@dataclass(frozen=True, slots=True)
class SourceFile:
    data: bytes
    content_hash: str

    @property
    def size_bytes(self) -> int:
        return len(self.data)


def read_source(path: Path, limits: Limits) -> SourceFile:
    """Read once, read-only. Later stages see only these bytes, never the file."""
    if not path.is_file():
        raise TokenlessError(
            ErrorCode.FILE_NOT_FOUND, "The path is not a readable file.", stage=_STAGE
        )
    try:
        with path.open("rb") as handle:
            data = handle.read(limits.max_file_bytes + 1)
    except OSError as error:
        raise TokenlessError(
            ErrorCode.FILE_NOT_FOUND, "The file could not be read.", stage=_STAGE, retryable=True
        ) from error
    if len(data) > limits.max_file_bytes:
        raise TokenlessError(
            ErrorCode.FILE_TOO_LARGE,
            f"The file is larger than the limit of {limits.max_file_bytes} bytes.",
            stage=_STAGE,
        )
    if b"%PDF-" not in data[:_HEADER_WINDOW]:
        raise TokenlessError(
            ErrorCode.UNSUPPORTED_FILE_TYPE, "The file is not a PDF.", stage=_STAGE
        )
    return SourceFile(data=data, content_hash=hashlib.sha256(data).hexdigest())
