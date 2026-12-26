"""Imported conversations on this computer, in a SQLite file of their own.

They are apart from the packs and from the index of documents: private chats can be deleted as a
whole, and a program that may read packs does not get them with it. The file also keeps the terms
of each message for the engine's search. Those can be made again from the messages; nothing else
can, so nothing else is ever dropped.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tokenless_context.conversations.exports import Refused, read_export
from tokenless_context.conversations.model import Conversation, Message, Part
from tokenless_context.database import Database
from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.model import timestamp
from tokenless_context.ranking import searchable
from tokenless_core import EngineConfig
from tokenless_core.integration import TermIndex, index_key, terms

FILE_NAME = "conversations.sqlite3"
_SCHEMA_VERSION = 1
_PREFIX = re.compile(r"[0-9a-f-]{4,36}")
_IMPORT_CACHE_KIB = 64 * 1024
_SCHEMA = (
    """
    CREATE TABLE conversations (
        id TEXT PRIMARY KEY,
        platform TEXT NOT NULL,
        source_id TEXT,
        title TEXT NOT NULL,
        created_at TEXT,
        updated_at TEXT,
        hash TEXT NOT NULL,
        file TEXT NOT NULL,
        imported_at TEXT NOT NULL,
        messages INTEGER NOT NULL,
        other_branches INTEGER NOT NULL,
        skipped TEXT NOT NULL
    )
    """,
    # AUTOINCREMENT: the number of a deleted message is not used again.
    """
    CREATE TABLE messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation TEXT NOT NULL,
        number INTEGER NOT NULL,
        parent INTEGER,
        main INTEGER NOT NULL,
        role TEXT NOT NULL,
        created_at TEXT,
        model TEXT,
        source_id TEXT,
        parts TEXT NOT NULL,
        length INTEGER NOT NULL,
        UNIQUE (conversation, number)
    )
    """,
    """
    CREATE TABLE terms (
        term TEXT NOT NULL,
        message INTEGER NOT NULL,
        count INTEGER NOT NULL,
        PRIMARY KEY (term, message)
    ) WITHOUT ROWID
    """,
    "CREATE TABLE facts (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
)
_SUMMARY = (
    "id, platform, title, created_at, updated_at, hash, file, imported_at, messages, "
    "other_branches, skipped"
)
_MESSAGE = "number, role, parts, parent, main, created_at, model, source_id"


@dataclass(frozen=True, slots=True)
class ConversationSummary:
    id: str
    platform: str
    title: str
    created_at: str | None
    updated_at: str | None
    hash: str
    file: str  # name of the export, without its folder
    imported_at: str
    messages: int  # all of them
    other_branches: int  # of these, the ones that are not on the main branch
    skipped: dict[str, int]  # what the export has and the store does not


@dataclass(slots=True)
class ImportReport:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    older: int = 0  # the stored version is newer, and was kept
    messages: int = 0  # of the added and updated conversations
    skipped: Counter[str] = field(default_factory=Counter)
    refused: list[Refused] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Filter:
    """Which messages a search looks at. Times are compared as text, in UTC."""

    platform: str | None = None
    role: str | None = None
    conversation: str | None = None
    since: str | None = None  # "2026-01-31"
    until: str | None = None  # this day is included


class ConversationStore:
    def __init__(self, path: Path) -> None:
        self._connect = Database(path, _SCHEMA, _SCHEMA_VERSION, "conversations").connect

    def import_file(self, path: Path) -> ImportReport:
        """All of a file or, if the file is damaged, nothing. A conversation that is stored
        already is replaced only by a version that is not older."""
        report = ImportReport()
        with self._connect() as connection:
            connection.execute(f"PRAGMA cache_size = -{_IMPORT_CACHE_KIB}")
            connection.execute("BEGIN IMMEDIATE")
            _refresh_terms(connection)
            for found in read_export(path):
                if isinstance(found, Refused):
                    report.refused.append(found)
                else:
                    _keep(connection, found, path.name, report)
            if report.updated:
                _drop_lost_terms(connection)
        return report

    def summaries(self, platform: str | None = None) -> list[ConversationSummary]:
        """Newest first."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_SUMMARY} FROM conversations WHERE ? IS NULL OR platform = ? "  # noqa: S608
                "ORDER BY coalesce(updated_at, created_at, '') DESC, id",
                (platform, platform),
            ).fetchall()
        return [_summary(row) for row in rows]

    def having(self, where: Filter) -> set[str]:
        """The conversations with at least one message that the filter lets through."""
        condition, values = _condition(where)
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT DISTINCT conversation FROM messages WHERE {condition}",  # noqa: S608
                values,
            ).fetchall()
        return {name for (name,) in rows}

    def find(self, prefix: str) -> str:
        """The full ID for its first characters."""
        if not _PREFIX.fullmatch(prefix):
            raise not_found()
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id FROM conversations WHERE substr(id, 1, ?) = ? LIMIT 2",
                (len(prefix), prefix),
            ).fetchall()
        if len(rows) > 1:
            raise invalid("Several conversations have an ID that starts like this. Give more.")
        if not rows:
            raise not_found()
        return str(rows[0][0])

    def load(self, conversation_id: str) -> tuple[ConversationSummary, list[Message]]:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_SUMMARY} FROM conversations WHERE id = ?",  # noqa: S608
                (conversation_id,),
            ).fetchone()
            if row is None:
                raise not_found()
            messages = connection.execute(
                f"SELECT {_MESSAGE} FROM messages WHERE conversation = ? ORDER BY number",  # noqa: S608
                (conversation_id,),
            ).fetchall()
        return _summary(row), [_message(message) for message in messages]

    def delete(self, conversation_ids: Sequence[str]) -> None:
        """Delete conversations and overwrite their text in the file. All of them or none."""
        with self._connect() as connection:
            for name in dict.fromkeys(conversation_ids):
                if not connection.execute(
                    "DELETE FROM conversations WHERE id = ?", (name,)
                ).rowcount:
                    raise not_found()
                connection.execute("DELETE FROM messages WHERE conversation = ?", (name,))
            _drop_lost_terms(connection)

    # --- For the search ---

    def statistics(self, words: Iterable[str], where: Filter) -> tuple[list[int], TermIndex]:
        """What the engine needs to rank the messages for these terms, and the messages' keys."""
        condition, values = _condition(where)
        with self._connect() as connection:
            if not _has_present_terms(connection):
                connection.execute("BEGIN IMMEDIATE")
                _refresh_terms(connection)
            rows = connection.execute(
                f"SELECT id, length FROM messages WHERE {condition} ORDER BY id",  # noqa: S608
                values,
            ).fetchall()
            order = {key: number for number, (key, _) in enumerate(rows)}
            postings = {}
            for word in words:
                found = connection.execute(
                    "SELECT message, count FROM terms WHERE term = ?", (word,)
                )
                postings[word] = {order[key]: count for key, count in found if key in order}
        return [key for key, _ in rows], TermIndex(tuple(length for _, length in rows), postings)

    def messages(self, keys: Sequence[int]) -> Iterator[tuple[int, str, Message]]:
        """Key, conversation and message, in the order of the keys. One is read at a time."""
        with self._connect() as connection:
            for key in keys:
                row = connection.execute(
                    f"SELECT {_MESSAGE}, conversation FROM messages WHERE id = ?",  # noqa: S608
                    (key,),
                ).fetchone()
                if row is not None:  # deleted a moment ago
                    yield key, row[-1], _message(row[:-1])


def not_found() -> PackError:
    return PackError(PackErrorCode.CONVERSATION_NOT_FOUND, "There is no conversation with this ID.")


def _keep(
    connection: sqlite3.Connection, found: Conversation, file: str, report: ImportReport
) -> None:
    identifier, digest = found.id, found.hash
    known = connection.execute(
        "SELECT hash, updated_at FROM conversations WHERE id = ?", (identifier,)
    ).fetchone()
    if known is not None:
        if known[0] == digest:
            report.unchanged += 1
            return
        if (found.updated_at or "") < (known[1] or ""):
            report.older += 1
            return
        connection.execute("DELETE FROM conversations WHERE id = ?", (identifier,))
        connection.execute("DELETE FROM messages WHERE conversation = ?", (identifier,))
        report.updated += 1
    else:
        report.added += 1
    report.messages += len(found.messages)
    report.skipped.update(found.skipped)
    connection.execute(
        "INSERT INTO conversations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            identifier,
            found.platform,
            found.source_id,
            found.title,
            found.created_at,
            found.updated_at,
            digest,
            file,
            timestamp(),
            len(found.messages),
            sum(not message.main for message in found.messages),
            json.dumps(dict(found.skipped)),
        ),
    )
    for message in found.messages:
        counts = _counts(message)
        key = connection.execute(
            "INSERT INTO messages (conversation, number, parent, main, role, created_at, model, "
            "source_id, parts, length) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                identifier,
                message.number,
                message.parent,
                message.main,
                message.role,
                message.created_at,
                message.model,
                message.source_id,
                json.dumps([[p.type, p.text, p.label] for p in message.parts], ensure_ascii=False),
                counts.total(),
            ),
        ).lastrowid
        _add_terms(connection, key, counts)


# --- Terms: the same as the engine makes, kept so that a search does not read every message ---


def _counts(message: Message) -> Counter[str]:
    return Counter(terms(searchable(message.search_text)))


def _add_terms(connection: sqlite3.Connection, key: int | None, counts: Counter[str]) -> None:
    connection.executemany(
        "INSERT INTO terms VALUES (?, ?, ?)",
        sorted((term, key, count) for term, count in counts.items()),
    )


def _drop_lost_terms(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM terms WHERE message NOT IN (SELECT id FROM messages)")


def _engine_version() -> str:
    """Changes when the engine makes other terms from the same text."""
    return index_key("conversations", "", EngineConfig())


def _has_present_terms(connection: sqlite3.Connection) -> bool:
    row = connection.execute("SELECT value FROM facts WHERE name = 'terms'").fetchone()
    return row is not None and row[0] == _engine_version()


def _refresh_terms(connection: sqlite3.Connection) -> None:
    """Make the terms again after an update of the engine."""
    if _has_present_terms(connection):
        return
    connection.execute("DELETE FROM terms")
    for (key,) in connection.execute("SELECT id FROM messages").fetchall():
        row = connection.execute(f"SELECT {_MESSAGE} FROM messages WHERE id = ?", (key,))  # noqa: S608
        counts = _counts(_message(row.fetchone()))
        connection.execute("UPDATE messages SET length = ? WHERE id = ?", (counts.total(), key))
        _add_terms(connection, key, counts)
    connection.execute("INSERT OR REPLACE INTO facts VALUES ('terms', ?)", (_engine_version(),))


def _condition(where: Filter) -> tuple[str, list[str]]:
    parts, values = ["1 = 1"], []
    if where.platform:
        parts.append("conversation IN (SELECT id FROM conversations WHERE platform = ?)")
        values.append(where.platform)
    if where.conversation:
        parts.append("conversation = ?")
        values.append(where.conversation)
    if where.role:
        parts.append("role = ?")
        values.append(where.role)
    if where.since:
        parts.append("substr(created_at, 1, 10) >= ?")
        values.append(where.since)
    if where.until:
        parts.append("substr(created_at, 1, 10) <= ?")
        values.append(where.until)
    return " AND ".join(parts), values


def _summary(row: Sequence[Any]) -> ConversationSummary:
    values = [*row[:-1], json.loads(row[-1])]
    return ConversationSummary(*values)


def _message(row: Sequence[Any]) -> Message:
    number, role, parts, parent, main, created_at, model, source_id = row
    return Message(
        number=number,
        role=role,
        parts=tuple(Part(*part) for part in json.loads(parts)),
        parent=parent,
        main=bool(main),
        created_at=created_at,
        model=model,
        source_id=source_id,
    )
