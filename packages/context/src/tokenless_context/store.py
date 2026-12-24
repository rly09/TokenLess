"""Packs on this computer, in one SQLite file of their own.

The document index is deleted when its format changes, because a PDF can be read again. A pack
cannot, so nothing here is ever dropped. A file of a later version is refused, not touched.
A pack belongs to one space, such as "work". Spaces are local and not part of the pack.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from tokenless_context.codec import dumps, loads, to_dict
from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.model import Pack, copy_of

FILE_NAME = "context.sqlite3"
DEFAULT_SPACE = "default"
_SCHEMA_VERSION = 1
_BUSY_SECONDS = 10.0
_SPACE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_PREFIX = re.compile(r"[0-9a-f-]{4,36}")
_SCHEMA = """
CREATE TABLE packs (
    id TEXT PRIMARY KEY,
    space TEXT NOT NULL,
    revision INTEGER NOT NULL,
    title TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    body TEXT NOT NULL
)
"""


@dataclass(frozen=True, slots=True)
class PackSummary:
    id: str
    space: str
    revision: int
    title: str
    updated_at: str


class OnConflict(StrEnum):
    """What an import does if another version of the pack is already stored."""

    REFUSE = "refuse"
    COPY = "copy"
    REPLACE = "replace"


@dataclass(frozen=True, slots=True)
class Imported:
    pack: Pack
    outcome: str  # "added", "unchanged", "copied" or "replaced"


class PackStore:
    """Safe to use from several threads and processes: every call opens its own connection."""

    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.touch(mode=0o600)
        except OSError as error:
            raise _unavailable("The file of the packs could not be created.") from error
        with self._connect() as connection:
            self._prepare(connection)

    def create(self, pack: Pack, space: str = DEFAULT_SPACE) -> None:
        with self._connect() as connection:
            _insert(connection, pack, check_space(space))

    def update(self, pack: Pack) -> None:
        """Save the next revision. Refused if someone else saved one in the meantime."""
        with self._connect() as connection:
            changed = connection.execute(
                "UPDATE packs SET revision = ?, title = ?, updated_at = ?, body = ? "
                "WHERE id = ? AND revision = ?",
                (*_columns(pack), pack.id, pack.revision - 1),
            )
            if changed.rowcount == 1:
                return
            known = _row(connection, pack.id) is not None
        if known:
            raise PackError(
                PackErrorCode.PACK_CHANGED,
                "The pack was changed in the meantime. Load it again and repeat the change.",
            )
        raise not_found()

    def import_pack(
        self,
        pack: Pack,
        space: str = DEFAULT_SPACE,
        on_conflict: OnConflict = OnConflict.REFUSE,
    ) -> Imported:
        """Add a pack from a file. A different version that is stored already is kept by default."""
        check_space(space)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = _row(connection, pack.id)
            if row is None:
                _insert(connection, pack, space)
                return Imported(pack, "added")
            if to_dict(_read(row[1]))["digest"] == to_dict(pack)["digest"]:
                return Imported(pack, "unchanged")
            if on_conflict is OnConflict.COPY:
                copy = copy_of(pack)
                _insert(connection, copy, space)
                return Imported(copy, "copied")
            if on_conflict is OnConflict.REPLACE:
                connection.execute(
                    "UPDATE packs SET revision = ?, title = ?, updated_at = ?, body = ? "
                    "WHERE id = ?",
                    (*_columns(pack), pack.id),
                )
                return Imported(pack, "replaced")
        raise PackError(
            PackErrorCode.PACK_EXISTS,
            f"Another version of this pack is stored: revision {row[0]}, and the file has "
            f"revision {pack.revision}. Nothing was changed.",
        )

    def load(self, pack_id: str, spaces: Sequence[str] | None = None) -> Pack:
        """`spaces` limits the search. A pack elsewhere is reported as missing."""
        with self._connect() as connection:
            row = _row(connection, pack_id, spaces)
        if row is None:
            raise not_found()
        return _read(row[1])

    def find(self, prefix: str) -> str:
        """The full ID for its first characters."""
        if not _PREFIX.fullmatch(prefix):
            raise not_found()
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id FROM packs WHERE substr(id, 1, ?) = ? LIMIT 2", (len(prefix), prefix)
            ).fetchall()
        if len(rows) > 1:
            raise invalid("Several packs have an ID that starts like this. Give more of it.")
        if not rows:
            raise not_found()
        return str(rows[0][0])

    def summaries(self, spaces: Sequence[str] | None = None) -> list[PackSummary]:
        """Newest first."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, space, revision, title, updated_at FROM packs "
                "ORDER BY updated_at DESC, id"
            ).fetchall()
        return [PackSummary(*row) for row in rows if spaces is None or row[1] in spaces]

    def delete(self, pack_id: str) -> None:
        """Delete a pack and overwrite its text in the file."""
        with self._connect() as connection:
            if not connection.execute("DELETE FROM packs WHERE id = ?", (pack_id,)).rowcount:
                raise not_found()

    def _prepare(self, connection: sqlite3.Connection) -> None:
        if _version(connection) == _SCHEMA_VERSION:
            return
        connection.execute("BEGIN IMMEDIATE")
        found = _version(connection)  # again, now that no other program can change it
        if found == 0:
            connection.execute(_SCHEMA)
            connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
        elif found != _SCHEMA_VERSION:
            raise _unavailable(
                "The packs were saved by a newer version of TokenLess. Update this one. "
                "Nothing was changed."
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            connection = sqlite3.connect(self._path, timeout=_BUSY_SECONDS)
            try:
                connection.execute("PRAGMA secure_delete = ON")
                with connection:
                    yield connection
            finally:
                connection.close()
        except sqlite3.Error as error:
            raise _unavailable("The file of the packs could not be read or written.") from error


def check_space(space: str) -> str:
    if not _SPACE.fullmatch(space):
        raise invalid("The name of a space can have up to 64 letters, digits, '.', '_' and '-'.")
    return space


def not_found() -> PackError:
    return PackError(PackErrorCode.PACK_NOT_FOUND, "There is no pack with this ID.")


def _version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def _row(
    connection: sqlite3.Connection, pack_id: str, spaces: Sequence[str] | None = None
) -> tuple[int, str] | None:
    row = connection.execute(
        "SELECT revision, body, space FROM packs WHERE id = ?", (pack_id,)
    ).fetchone()
    if row is None or (spaces is not None and row[2] not in spaces):
        return None
    return int(row[0]), str(row[1])


def _insert(connection: sqlite3.Connection, pack: Pack, space: str) -> None:
    try:
        connection.execute(
            "INSERT INTO packs (id, space, revision, title, updated_at, body) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (pack.id, space, *_columns(pack)),
        )
    except sqlite3.IntegrityError:
        raise PackError(
            PackErrorCode.PACK_EXISTS, "A pack with this ID is stored already."
        ) from None


def _columns(pack: Pack) -> tuple[int, str, str, str]:
    return pack.revision, pack.title, pack.updated_at, dumps(pack)


def _read(body: str) -> Pack:
    return loads(body.encode("utf-8"))


def _unavailable(message: str) -> PackError:
    return PackError(PackErrorCode.STORE_UNAVAILABLE, message)
