"""SQLite storage of the library: documents, collections, conversations and preferences.

Separate from the search index, because an index can be rebuilt from the PDFs and this cannot.
Evidence holds document text, so it is deleted with its document, and answers that used it too.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from tokenless_desktop.errors import AppError, AppErrorCode
from tokenless_desktop.storage.records import (
    Collection,
    Conversation,
    Document,
    DocumentState,
    Evidence,
    Turn,
)

_BUSY_SECONDS = 10.0
# Each entry raises the schema by one version. Never change an entry that was released.
_MIGRATIONS = (
    """
    CREATE TABLE documents (
        id TEXT PRIMARY KEY,
        content_hash TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        size_bytes INTEGER NOT NULL,
        added_at REAL NOT NULL,
        state TEXT NOT NULL,
        page_count INTEGER,
        passage_count INTEGER,
        index_key TEXT,
        semantic INTEGER NOT NULL DEFAULT 0,
        pages_without_text TEXT NOT NULL DEFAULT '[]',
        error_code TEXT,
        error_message TEXT
    );
    CREATE TABLE collections (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE
    );
    CREATE TABLE collection_documents (
        collection_id TEXT NOT NULL REFERENCES collections ON DELETE CASCADE,
        document_id TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
        PRIMARY KEY (collection_id, document_id)
    );
    CREATE TABLE conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE TABLE turns (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL REFERENCES conversations ON DELETE CASCADE,
        question TEXT NOT NULL,
        created_at REAL NOT NULL,
        status TEXT NOT NULL,
        method TEXT NOT NULL,
        notes TEXT NOT NULL,
        evidence_found INTEGER NOT NULL,
        context_tokens INTEGER NOT NULL,
        answer TEXT,
        answer_model TEXT,
        answer_error TEXT
    );
    CREATE TABLE evidence (
        turn_id TEXT NOT NULL REFERENCES turns ON DELETE CASCADE,
        number INTEGER NOT NULL,
        document_id TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
        heading TEXT NOT NULL,
        text TEXT NOT NULL,
        spans TEXT NOT NULL,
        nearby INTEGER NOT NULL,
        PRIMARY KEY (turn_id, number)
    );
    CREATE INDEX evidence_document ON evidence (document_id);
    CREATE INDEX turns_conversation ON turns (conversation_id);
    CREATE TABLE preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
)
_DOCUMENT_FIELDS = frozenset(
    {
        "name",
        "state",
        "page_count",
        "passage_count",
        "index_key",
        "semantic",
        "pages_without_text",
        "error_code",
        "error_message",
    }
)


class LibraryStore:
    """Safe to use from several threads: every call opens its own connection."""

    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.touch(mode=0o600)
        except OSError as error:
            raise _failed() from error
        with self._connect() as db:
            self._migrate(db)

    # Documents

    def add_document(self, document: Document) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO documents (id, content_hash, name, size_bytes, added_at, state) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    document.id,
                    document.content_hash,
                    document.name,
                    document.size_bytes,
                    document.added_at,
                    document.state.value,
                ),
            )

    def update_document(self, document_id: str, **changes: object) -> bool:
        """Returns whether the document still exists."""
        if not changes.keys() <= _DOCUMENT_FIELDS:
            raise ValueError("unknown document field")
        if "pages_without_text" in changes:
            changes["pages_without_text"] = json.dumps(changes["pages_without_text"])
        columns = ", ".join(f"{name} = ?" for name in changes)
        with self._connect() as db:
            done = db.execute(
                f"UPDATE documents SET {columns} WHERE id = ?",  # noqa: S608 - checked names
                (*changes.values(), document_id),
            )
            return done.rowcount > 0

    def documents(self) -> list[Document]:
        with self._connect() as db:
            members: dict[str, list[str]] = {}
            for row in db.execute("SELECT document_id, collection_id FROM collection_documents"):
                members.setdefault(row[0], []).append(row[1])
            rows = db.execute("SELECT * FROM documents ORDER BY added_at DESC, name").fetchall()
        return [_document(row, tuple(sorted(members.get(row["id"], ())))) for row in rows]

    def document(self, document_id: str) -> Document | None:
        return self._one_document("id", document_id)

    def document_with_content(self, content_hash: str) -> Document | None:
        return self._one_document("content_hash", content_hash)

    def delete_document(self, document_id: str) -> bool:
        with self._connect() as db:
            db.execute(
                "UPDATE turns SET answer = NULL, answer_model = NULL WHERE id IN "
                "(SELECT turn_id FROM evidence WHERE document_id = ?)",
                (document_id,),
            )
            return db.execute("DELETE FROM documents WHERE id = ?", (document_id,)).rowcount > 0

    # Collections

    def collections(self) -> list[Collection]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, name, (SELECT COUNT(*) FROM collection_documents "
                "WHERE collection_id = collections.id) FROM collections ORDER BY name"
            ).fetchall()
        return [Collection(*row) for row in rows]

    def save_collection(self, collection_id: str, name: str) -> None:
        """Create a collection, or rename it."""
        try:
            with self._connect() as db:
                db.execute(
                    "INSERT INTO collections VALUES (?, ?) "
                    "ON CONFLICT (id) DO UPDATE SET name = excluded.name",
                    (collection_id, name),
                )
        except _ConstraintError as error:
            raise AppError(
                AppErrorCode.NAME_TAKEN, "A collection with this name already exists."
            ) from error

    def delete_collection(self, collection_id: str) -> bool:
        """The documents stay in the library."""
        with self._connect() as db:
            done = db.execute("DELETE FROM collections WHERE id = ?", (collection_id,))
            return done.rowcount > 0

    def set_member(self, collection_id: str, document_id: str, *, member: bool) -> None:
        with self._connect() as db:
            if member:
                db.execute(
                    "INSERT OR IGNORE INTO collection_documents VALUES (?, ?)",
                    (collection_id, document_id),
                )
            else:
                db.execute(
                    "DELETE FROM collection_documents WHERE collection_id = ? AND document_id = ?",
                    (collection_id, document_id),
                )

    # Conversations

    def conversations(self) -> list[Conversation]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, title, updated_at FROM conversations ORDER BY updated_at DESC"
            ).fetchall()
        return [Conversation(*row) for row in rows]

    def add_turn(self, conversation_id: str, title: str, turn: Turn) -> None:
        """Also creates the conversation. `title` is used only then."""
        with self._connect() as db:
            db.execute(
                "INSERT INTO conversations VALUES (?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET updated_at = excluded.updated_at",
                (conversation_id, title, turn.created_at),
            )
            db.execute(
                "INSERT INTO turns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    turn.id,
                    conversation_id,
                    turn.question,
                    turn.created_at,
                    turn.status,
                    turn.method,
                    json.dumps(turn.notes),
                    turn.evidence_found,
                    turn.context_tokens,
                    turn.answer,
                    turn.answer_model,
                    turn.answer_error,
                ),
            )
            db.executemany(
                "INSERT INTO evidence VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        turn.id,
                        item.number,
                        item.document_id,
                        item.heading,
                        item.text,
                        json.dumps(item.spans),
                        item.nearby,
                    )
                    for item in turn.evidence
                ],
            )

    def turns(self, conversation_id: str) -> list[Turn]:
        return self._turns("conversation_id", conversation_id)

    def turn(self, turn_id: str) -> Turn | None:
        return next(iter(self._turns("id", turn_id)), None)

    def has_conversation(self, conversation_id: str) -> bool:
        with self._connect() as db:
            found = db.execute("SELECT 1 FROM conversations WHERE id = ?", (conversation_id,))
            return found.fetchone() is not None

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._connect() as db:
            done = db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return done.rowcount > 0

    # Preferences

    def preferences(self) -> dict[str, str]:
        with self._connect() as db:
            return dict(db.execute("SELECT name, value FROM preferences").fetchall())

    def set_preference(self, name: str, value: str) -> None:
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES (?, ?)", (name, value))

    # Details

    def _one_document(self, column: str, value: str) -> Document | None:
        with self._connect() as db:
            row = db.execute(
                f"SELECT * FROM documents WHERE {column} = ?",  # noqa: S608 - fixed names
                (value,),
            ).fetchone()
            if row is None:
                return None
            members = db.execute(
                "SELECT collection_id FROM collection_documents WHERE document_id = ? "
                "ORDER BY collection_id",
                (row["id"],),
            ).fetchall()
        return _document(row, tuple(member[0] for member in members))

    def _turns(self, column: str, value: str) -> list[Turn]:
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM turns WHERE {column} = ? ORDER BY created_at",  # noqa: S608 - fixed
                (value,),
            ).fetchall()
            return [_turn(row, self._evidence(db, row["id"])) for row in rows]

    @staticmethod
    def _evidence(db: sqlite3.Connection, turn_id: str) -> tuple[Evidence, ...]:
        rows = db.execute(
            "SELECT evidence.*, documents.name FROM evidence "
            "JOIN documents ON documents.id = document_id WHERE turn_id = ? ORDER BY number",
            (turn_id,),
        ).fetchall()
        return tuple(
            Evidence(
                number=row["number"],
                document_id=row["document_id"],
                document_name=row["name"],
                heading=row["heading"],
                text=row["text"],
                spans=tuple((page, text) for page, text in json.loads(row["spans"])),
                nearby=bool(row["nearby"]),
            )
            for row in rows
        )

    @staticmethod
    def _migrate(db: sqlite3.Connection) -> None:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(_MIGRATIONS):
            raise AppError(
                AppErrorCode.STORAGE_FAILED,
                "This library was made by a newer version of TokenLess.",
            )
        for script in _MIGRATIONS[version:]:
            for statement in script.split(";"):
                db.execute(statement)
        db.execute(f"PRAGMA user_version = {len(_MIGRATIONS)}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            db = sqlite3.connect(self._path, timeout=_BUSY_SECONDS)
            try:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA secure_delete = ON")  # overwrite deleted text
                db.execute("PRAGMA foreign_keys = ON")
                with db:
                    yield db
            finally:
                db.close()
        except sqlite3.IntegrityError as error:
            raise _ConstraintError from error
        except sqlite3.Error as error:
            raise _failed() from error


class _ConstraintError(AppError):
    """Something that is referred to was deleted in the meantime, or a name exists."""

    def __init__(self) -> None:
        super().__init__(AppErrorCode.NOT_FOUND, "Something this needs was deleted. Try again.")


def _document(row: Any, collections: Sequence[str]) -> Document:  # noqa: ANN401 - sqlite3.Row
    return Document(
        id=row["id"],
        content_hash=row["content_hash"],
        name=row["name"],
        size_bytes=row["size_bytes"],
        added_at=row["added_at"],
        state=DocumentState(row["state"]),
        page_count=row["page_count"],
        passage_count=row["passage_count"],
        index_key=row["index_key"],
        semantic=bool(row["semantic"]),
        pages_without_text=tuple(json.loads(row["pages_without_text"])),
        error_code=row["error_code"],
        error_message=row["error_message"],
        collections=tuple(collections),
    )


def _turn(row: Any, evidence: tuple[Evidence, ...]) -> Turn:  # noqa: ANN401 - sqlite3.Row
    return Turn(
        id=row["id"],
        question=row["question"],
        created_at=row["created_at"],
        status=row["status"],
        method=row["method"],
        notes=tuple(json.loads(row["notes"])),
        evidence=evidence,
        evidence_found=row["evidence_found"],
        context_tokens=row["context_tokens"],
        answer=row["answer"],
        answer_model=row["answer_model"],
        answer_error=row["answer_error"],
    )


def _failed() -> AppError:
    return AppError(
        AppErrorCode.STORAGE_FAILED,
        "The library could not be read or written. Check the free space and the permissions.",
    )
