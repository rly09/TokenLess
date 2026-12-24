"""Pack files: read with limits, and never written over anything."""

from __future__ import annotations

import os
from pathlib import Path

from tokenless_context.codec import MAX_BYTES, loads
from tokenless_context.errors import PackError, PackErrorCode
from tokenless_context.model import Pack


def read_pack(path: Path) -> Pack:
    return loads(read_limited(path))


def read_limited(path: Path) -> bytes:
    try:
        if not path.is_file():  # also a pipe or device, which might never end
            raise PackError(PackErrorCode.FILE_UNREADABLE, "The path is not a readable file.")
        with path.open("rb") as file:
            data = file.read(MAX_BYTES + 1)
    except OSError as error:
        raise PackError(PackErrorCode.FILE_UNREADABLE, "The file could not be read.") from error
    if len(data) > MAX_BYTES:
        raise PackError(
            PackErrorCode.PACK_TOO_LARGE, f"The file is larger than {MAX_BYTES // 1024**2} MiB."
        )
    return data


def write_new(path: Path, text: str) -> None:
    """Create a file that only its owner can read. An existing file or link is never replaced."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise PackError(
            PackErrorCode.FILE_EXISTS, "The output file exists already. Choose another name."
        ) from None
    except OSError as error:
        raise PackError(PackErrorCode.FILE_UNREADABLE, "The file could not be created.") from error
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(text.encode("utf-8"))
    except OSError as error:
        path.unlink(missing_ok=True)
        raise PackError(PackErrorCode.FILE_UNREADABLE, "The file could not be written.") from error
