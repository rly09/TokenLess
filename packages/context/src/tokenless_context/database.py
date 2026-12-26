"""One SQLite file for data that cannot be made again, such as packs and conversations.

Nothing in it is ever dropped, and a file of a later version is refused, not touched. Deleted
text is overwritten in the file.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from tokenless_context.errors import PackError, PackErrorCode

_BUSY_SECONDS = 10.0


class Database:
    """Safe to use from several threads and processes: every call opens its own connection."""

    def __init__(self, path: Path, schema: Sequence[str], version: int, content: str) -> None:
        """`content` names what is stored, for messages: "packs"."""
        self._path = path
        self._schema = schema
        self._version = version
        self._content = content
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.touch(mode=0o600)
        except OSError as error:
            raise _unavailable(f"The file of the {content} could not be created.") from error
        with self.connect() as connection:
            self._prepare(connection)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """One transaction, which an error undoes."""
        try:
            connection = sqlite3.connect(self._path, timeout=_BUSY_SECONDS)
            try:
                connection.execute("PRAGMA secure_delete = ON")
                with connection:
                    yield connection
            finally:
                connection.close()
        except sqlite3.Error as error:
            raise _unavailable(
                f"The file of the {self._content} could not be read or written."
            ) from error

    def _prepare(self, connection: sqlite3.Connection) -> None:
        if _version(connection) == self._version:
            return
        connection.execute("BEGIN IMMEDIATE")
        found = _version(connection)  # again, now that no other program can change it
        if found == 0:
            for statement in self._schema:
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {self._version}")
        elif found != self._version:
            raise _unavailable(
                f"The {self._content} were saved by a newer version of TokenLess. "
                "Update this one. Nothing was changed."
            )


def _version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def _unavailable(message: str) -> PackError:
    return PackError(PackErrorCode.STORE_UNAVAILABLE, message)
