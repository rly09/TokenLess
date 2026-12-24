from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from helpers import document, line, page
from tokenless_core import EngineConfig, ErrorCode, IndexStore, TokenlessError, optimize
from tokenless_core.config import ChunkingOptions, SelectionOptions
from tokenless_core.indexing import DocumentIndex, build_index, index_key


def make_index(text: str = "The secret deposit is due.") -> DocumentIndex:
    return build_index(optimize(document(page(1, [line(text)]))), EngineConfig(), "test")


def test_an_index_survives_storage_unchanged(tmp_path: Path) -> None:
    index = make_index()
    IndexStore(tmp_path / "a" / "index.sqlite3").save(index)
    loaded = IndexStore(tmp_path / "a" / "index.sqlite3").load(index.key)
    assert loaded == index
    assert IndexStore(tmp_path / "other.sqlite3").load(index.key) is None


def test_the_key_changes_with_everything_that_shapes_an_index() -> None:
    config = EngineConfig()
    base = index_key("a" * 64, "parser-1", config)
    assert index_key("b" * 64, "parser-1", config) != base
    assert index_key("a" * 64, "parser-2", config) != base
    smaller = EngineConfig(chunking=ChunkingOptions(target_chars=900))
    assert index_key("a" * 64, "parser-1", smaller) != base
    asking = EngineConfig(selection=SelectionOptions(max_chunks=3))
    assert index_key("a" * 64, "parser-1", asking) == base  # no new index for a query setting


def test_vectors_and_token_counts(tmp_path: Path) -> None:
    store, index = IndexStore(tmp_path / "i.sqlite3"), make_index()
    store.save(index)
    assert store.load_vectors(index.key, "m") is None
    store.save_vectors(index.key, "m", [[[0.5, 1.0], [0.25, 0.0]], [[1.0, 2.0]]])
    assert store.load_vectors(index.key, "m") == [[[0.5, 1.0], [0.25, 0.0]], [[1.0, 2.0]]]
    assert store.load_vectors(index.key, "other") is None
    store.save_token_count(index.key, "t", 7)
    assert store.load_token_count(index.key, "t") == 7


def test_deletion_removes_the_text_from_the_file(tmp_path: Path) -> None:
    path = tmp_path / "i.sqlite3"
    store, index = IndexStore(path), make_index()
    store.save(index)
    store.save_vectors(index.key, "m", [[[1.0]]])
    assert b"secret deposit" in path.read_bytes()
    assert store.delete(index.content_hash) == 1
    assert store.load(index.key) is None
    assert store.load_vectors(index.key, "m") is None
    assert b"secret deposit" not in path.read_bytes()


def test_an_outdated_index_is_deleted_with_its_last_file(tmp_path: Path) -> None:
    store = IndexStore(tmp_path / "i.sqlite3")
    old = make_index("Old words.")
    store.save(old)
    first, second = tmp_path / "a.pdf", tmp_path / "copy.pdf"
    store.remember_source(first, old.key)
    store.remember_source(second, old.key)
    new = DocumentIndex("new", "1" * 64, old.parser, old.pages, old.chunks, old.terms)
    store.save(new)
    assert not store.remember_source(first, new.key)  # the copy still uses the old index
    assert store.load(old.key) is not None
    assert store.remember_source(second, new.key)
    assert store.load(old.key) is None


def test_no_file_name_is_stored(tmp_path: Path) -> None:
    path = tmp_path / "i.sqlite3"
    store, index = IndexStore(path), make_index()
    store.save(index)
    store.remember_source(tmp_path / "divorce-papers.pdf", index.key)
    assert b"divorce" not in path.read_bytes()


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_only_the_owner_can_read_the_index(tmp_path: Path) -> None:
    path = tmp_path / "new" / "i.sqlite3"
    IndexStore(path)
    assert path.stat().st_mode & 0o077 == 0
    assert path.parent.stat().st_mode & 0o077 == 0


def test_damage_is_a_structured_error(tmp_path: Path) -> None:
    broken = tmp_path / "broken.sqlite3"
    broken.write_bytes(b"this is not a database, but it is long enough to be read" * 20)
    with pytest.raises(TokenlessError) as caught:
        IndexStore(broken)
    assert caught.value.code is ErrorCode.INDEX_UNAVAILABLE

    path = tmp_path / "i.sqlite3"
    store, index = IndexStore(path), make_index()
    store.save(index)
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("UPDATE documents SET body = '{}'")
    connection.close()
    with pytest.raises(TokenlessError) as caught:
        store.load(index.key)
    assert caught.value.code is ErrorCode.INDEX_UNAVAILABLE


def test_another_schema_version_is_rebuilt(tmp_path: Path) -> None:
    path = tmp_path / "i.sqlite3"
    index = make_index()
    IndexStore(path).save(index)
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 99")
    connection.close()
    assert IndexStore(path).load(index.key) is None
