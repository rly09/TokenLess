"""Which files the server may read. A model chooses the paths, so nothing is allowed by default."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from tokenless_core import ErrorCode, TokenlessError
from tokenless_mcp.errors import ServerError, ServerErrorCode


class AllowedFolders:
    def __init__(self, folders: Sequence[Path]) -> None:
        if not folders:
            raise _invalid("Name at least one folder with --allow. No file is readable otherwise.")
        self._given = tuple(_absolute(folder) for folder in folders)
        try:
            self._real = tuple(folder.resolve(strict=True) for folder in self._given)
        except (OSError, RuntimeError) as error:
            raise _invalid("A folder given with --allow does not exist.") from error
        if not all(folder.is_dir() for folder in self._real):
            raise _invalid("--allow needs folders, not files.")

    @property
    def folders(self) -> tuple[Path, ...]:
        return self._real

    def resolve(self, requested: str) -> Path:
        """The real path of an allowed file. A relative path is looked up in each folder.

        The name is compared first, so a path elsewhere is refused without touching the disk: the
        answer does not tell whether it exists, and Windows does not contact a network share.
        """
        if not requested.strip() or "\0" in requested:
            raise _refused()
        try:
            path = Path(requested).expanduser()
        except RuntimeError as error:  # no such user
            raise _refused() from error
        candidates = [_absolute(folder / path) for folder in self._given]
        allowed = [p for p in dict.fromkeys(candidates) if _inside(p, (*self._given, *self._real))]
        if not allowed:
            raise _refused()
        found = []
        for candidate in allowed:
            try:
                real = candidate.resolve()
            except (OSError, RuntimeError):  # a loop of links
                continue
            if _inside(real, self._real):  # a link may point outside
                found.append(real)
        if not found:
            raise _refused()
        return next((path for path in found if path.is_file()), found[0])


def _absolute(path: Path) -> Path:
    """Without `..`, and without looking at the disk."""
    return Path(os.path.abspath(path.expanduser()))  # noqa: PTH100 - resolve() reads the disk


def _inside(path: Path, folders: Sequence[Path]) -> bool:
    return any(path.is_relative_to(folder) for folder in folders)


def _refused() -> ServerError:
    return ServerError(
        ServerErrorCode.PATH_NOT_ALLOWED,
        "This path is outside the folders that the user allowed. Ask the user to add the folder "
        "with --allow in the configuration of the TokenLess server.",
    )


def _invalid(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.INVALID_CONFIG, message, stage="configuration")
