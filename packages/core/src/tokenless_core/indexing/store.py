"""SQLite storage for document indexes.

The file contains document text. It is created for its owner only, and deleted content is
overwritten. File paths are stored as hashes, and only to notice that a file has changed.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from array import array
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.indexing.document import DocumentIndex
from tokenless_core.retrieval.embeddings import Vector

_SCHEMA_VERSION = 1
_BUSY_SECONDS = 10.0
_TABLES = ("token_counts", "vectors", "sources", "documents")
_SCHEMA = """
CREATE TABLE documents (key TEXT PRIMARY KEY, content_hash TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE sources (
    path_hash TEXT PRIMARY KEY,
    key TEXT NOT NULL REFERENCES documents ON DELETE CASCADE
);
CREATE TABLE vectors (
    key TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
    model_id TEXT NOT NULL,
    windows TEXT NOT NULL,
    data BLOB NOT NULL,
    PRIMARY KEY (key, model_id)
);
CREATE TABLE token_counts (
    key TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
    tokenizer_id TEXT NOT NULL,
    tokens INTEGER NOT NULL,
    PRIMARY KEY (key, tokenizer_id)
);
"""


class IndexStore:
    """Safe to use from several threads and processes: every call opens its own connection."""

    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.touch(mode=0o600)
        except OSError as error:
            raise _unavailable("The index file could not be created.") from error
        with self._connect() as connection:
            self._prepare(connection)

    def load(self, key: str) -> DocumentIndex | None:
        with self._connect() as connection:
            row = connection.execute("SELECT body FROM documents WHERE key = ?", (key,)).fetchone()
        if row is None:
            return None
        try:
            return DocumentIndex.from_json(row[0])
        except (ValueError, KeyError, TypeError, IndexError) as error:
            raise _unavailable("A stored index is damaged. Delete it and try again.") from error

    def save(self, index: DocumentIndex) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO documents VALUES (?, ?, ?)",
                (index.key, index.content_hash, index.to_json()),
            )

    def remember_source(self, path: Path, key: str) -> bool:
        """Record which index belongs to a file. Returns whether an outdated index was deleted."""
        path_hash = hashlib.sha256(os.fsencode(path.resolve())).hexdigest()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT key FROM sources WHERE path_hash = ?", (path_hash,)
            ).fetchone()
            if row is not None and row[0] == key:
                return False
            connection.execute("INSERT OR REPLACE INTO sources VALUES (?, ?)", (path_hash, key))
            if row is None:
                return False
            deleted = connection.execute(
                "DELETE FROM documents WHERE key = ? AND key NOT IN (SELECT key FROM sources)", row
            )
            return deleted.rowcount > 0

    def delete(self, content_hash: str) -> int:
        """Delete everything derived from a document. The PDF itself is not touched."""
        with self._connect() as connection:
            deleted = connection.execute(
                "DELETE FROM documents WHERE content_hash = ?", (content_hash,)
            )
            return deleted.rowcount

    def load_vectors(self, key: str, model_id: str) -> list[list[Vector]] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT windows, data FROM vectors WHERE key = ? AND model_id = ?", (key, model_id)
            ).fetchone()
        if row is None:
            return None
        values = array("f")
        try:
            counts: list[int] = json.loads(row[0])
            values.frombytes(row[1])
        except (ValueError, TypeError) as error:
            raise _unavailable("Stored vectors are damaged. Delete the index and try again.") from (
                error
            )
        if sys.byteorder == "big":
            values.byteswap()
        total = sum(counts)
        if not total or len(values) % total:
            raise _unavailable("Stored vectors are damaged. Delete the index and try again.")
        size = len(values) // total
        vectors = [values[n * size : (n + 1) * size].tolist() for n in range(total)]
        result: list[list[Vector]] = []
        for count in counts:
            result.append([*vectors[:count]])
            vectors = vectors[count:]
        return result

    def save_vectors(self, key: str, model_id: str, vectors: Sequence[Sequence[Vector]]) -> None:
        values = array("f", (x for windows in vectors for window in windows for x in window))
        if sys.byteorder == "big":
            values.byteswap()
        counts = json.dumps([len(windows) for windows in vectors])
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO vectors VALUES (?, ?, ?, ?)",
                (key, model_id, counts, values.tobytes()),
            )

    def load_token_count(self, key: str, tokenizer_id: str) -> int | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT tokens FROM token_counts WHERE key = ? AND tokenizer_id = ?",
                (key, tokenizer_id),
            ).fetchone()
        return None if row is None else int(row[0])

    def save_token_count(self, key: str, tokenizer_id: str, tokens: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO token_counts VALUES (?, ?, ?)", (key, tokenizer_id, tokens)
            )

    def _prepare(self, connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == _SCHEMA_VERSION:
            return
        # An index only repeats what the PDF contains, so an old one is rebuilt, not migrated.
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("PRAGMA user_version").fetchone()[0] != _SCHEMA_VERSION:
            for table in _TABLES:
                connection.execute(f"DROP TABLE IF EXISTS {table}")
            for statement in _SCHEMA.split(";"):
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            connection = sqlite3.connect(self._path, timeout=_BUSY_SECONDS)
            try:
                connection.execute("PRAGMA secure_delete = ON")
                connection.execute("PRAGMA foreign_keys = ON")
                with connection:
                    yield connection
            finally:
                connection.close()
        except sqlite3.Error as error:
            raise _unavailable("The index file could not be read or written.") from error


def _unavailable(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.INDEX_UNAVAILABLE, message, stage="indexing")
