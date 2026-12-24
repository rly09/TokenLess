"""Packs on disk: nothing is overwritten by accident, and deleted text is gone."""

from __future__ import annotations

import os
import sqlite3
import stat
import sys
import threading
from dataclasses import replace
from pathlib import Path

import pytest

from context_packs import NOW, USER, sample
from tokenless_context import (
    OnConflict,
    Pack,
    PackBuilder,
    PackError,
    PackErrorCode,
    PackStore,
    dumps,
    read_pack,
    write_new,
)

VERSION_1 = """
CREATE TABLE packs (
    id TEXT PRIMARY KEY, space TEXT NOT NULL, revision INTEGER NOT NULL, title TEXT NOT NULL,
    updated_at TEXT NOT NULL, body TEXT NOT NULL
);
PRAGMA user_version = 1;
"""


@pytest.fixture
def store(tmp_path: Path) -> PackStore:
    return PackStore(tmp_path / "data" / "context.sqlite3")


def next_revision(pack: Pack, text: str = "more") -> Pack:
    builder = PackBuilder(base=pack)
    builder.add_entry("note", text, USER)
    return builder.build(NOW)


def code_of(error: pytest.ExceptionInfo[PackError]) -> PackErrorCode:
    return error.value.code


def test_save_load_list_and_delete(store: PackStore, tmp_path: Path) -> None:
    pack = sample()
    store.create(pack, "work")
    assert store.load(pack.id) == pack
    assert [(s.id, s.space, s.revision) for s in store.summaries()] == [(pack.id, "work", 1)]
    assert store.summaries(["home"]) == []
    assert store.find(pack.id[:6]) == pack.id
    file = tmp_path / "data" / "context.sqlite3"
    assert b"notice period" in file.read_bytes()
    store.delete(pack.id)
    assert b"notice period" not in file.read_bytes()
    assert [path.name for path in file.parent.iterdir()] == [file.name]
    for action in (store.load, store.delete, store.find):
        with pytest.raises(PackError) as caught:
            action(pack.id)
        assert code_of(caught) is PackErrorCode.PACK_NOT_FOUND


def test_other_spaces_look_like_missing_packs(store: PackStore) -> None:
    pack = sample()
    store.create(pack, "private")
    with pytest.raises(PackError) as caught:
        store.load(pack.id, ["work"])
    assert code_of(caught) is PackErrorCode.PACK_NOT_FOUND
    for name in ("", "../x", "a b", "x" * 65):
        with pytest.raises(PackError):
            store.create(sample(), name)


def test_a_stored_pack_is_never_replaced_silently(store: PackStore) -> None:
    pack = sample()
    store.create(pack)
    with pytest.raises(PackError) as caught:
        store.create(replace(pack, title="Other"))
    assert code_of(caught) is PackErrorCode.PACK_EXISTS

    assert store.import_pack(pack).outcome == "unchanged"
    other = next_revision(pack)
    with pytest.raises(PackError) as caught:
        store.import_pack(other)
    assert code_of(caught) is PackErrorCode.PACK_EXISTS
    assert store.load(pack.id) == pack

    copied = store.import_pack(other, on_conflict=OnConflict.COPY)
    assert copied.outcome == "copied"
    assert copied.pack.id != pack.id
    assert store.load(copied.pack.id).copied_from == pack.id
    assert store.load(copied.pack.id).entries == other.entries
    assert store.load(pack.id) == pack

    assert store.import_pack(other, on_conflict=OnConflict.REPLACE).outcome == "replaced"
    assert store.load(pack.id) == other


def test_two_writers_cannot_undo_each_other(store: PackStore) -> None:
    pack = sample()
    store.create(pack)
    outcomes: list[str] = []
    barrier = threading.Barrier(4)

    def write(number: int) -> None:
        mine = next_revision(pack, f"from {number}")
        barrier.wait()
        try:
            store.update(mine)
            outcomes.append("saved")
        except PackError as error:
            outcomes.append(error.code.value)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["PACK_CHANGED"] * 3 + ["saved"]
    assert store.load(pack.id).revision == 2
    with pytest.raises(PackError) as caught:
        store.update(next_revision(sample()))
    assert code_of(caught) is PackErrorCode.PACK_NOT_FOUND


def test_a_store_of_version_1_opens(tmp_path: Path) -> None:
    file, pack = tmp_path / "old.sqlite3", sample()
    with sqlite3.connect(file) as connection:
        connection.executescript(VERSION_1)
        row = (pack.id, "default", 1, pack.title, pack.updated_at, dumps(pack))
        connection.execute("INSERT INTO packs VALUES (?, ?, ?, ?, ?, ?)", row)
    connection.close()
    assert PackStore(file).load(pack.id) == pack


def test_a_store_of_a_newer_version_is_not_touched(tmp_path: Path) -> None:
    file = tmp_path / "new.sqlite3"
    connection = sqlite3.connect(file)
    connection.execute("CREATE TABLE packs (something TEXT)")
    connection.execute("PRAGMA user_version = 9")
    connection.close()
    before = file.read_bytes()
    with pytest.raises(PackError, match="newer version") as caught:
        PackStore(file)
    assert code_of(caught) is PackErrorCode.STORE_UNAVAILABLE
    assert file.read_bytes() == before


def test_damage_in_the_store_is_noticed(store: PackStore, tmp_path: Path) -> None:
    pack = sample()
    store.create(pack)
    file = tmp_path / "data" / "context.sqlite3"
    connection = sqlite3.connect(file)
    with connection:
        connection.execute("UPDATE packs SET body = replace(body, '30 days', '90 days')")
    connection.close()
    with pytest.raises(PackError) as caught:
        store.load(pack.id)
    assert code_of(caught) is PackErrorCode.PACK_DAMAGED
    file.write_bytes(b"not a database, but long enough to be read as one" * 100)
    with pytest.raises(PackError) as caught:
        store.summaries()
    assert code_of(caught) is PackErrorCode.STORE_UNAVAILABLE


def test_an_id_start_must_be_clear(store: PackStore) -> None:
    for number in (1, 2):
        store.create(replace(sample(), id=f"abcdef0{number}-0000-0000-0000-000000000000"))
    assert store.find("abcdef01").startswith("abcdef01")
    with pytest.raises(PackError, match="Several"):
        store.find("abcd")
    for wrong in ("abc", "%%%%", "____", "zzzz"):
        with pytest.raises(PackError):
            store.find(wrong)


def test_files_are_never_written_over(tmp_path: Path) -> None:
    file, victim = tmp_path / "a.tokenless.json", tmp_path / "victim"
    write_new(file, dumps(sample()))
    before = file.read_bytes()
    for target in (file, tmp_path):
        with pytest.raises(PackError):
            write_new(target, "x")
    assert file.read_bytes() == before
    with pytest.raises(PackError) as caught:
        write_new(tmp_path / "missing" / "a", "x")
    assert code_of(caught) is PackErrorCode.FILE_UNREADABLE
    if sys.platform != "win32":
        link = tmp_path / "link"
        link.symlink_to(victim)
        with pytest.raises(PackError):
            write_new(link, "x")
        assert not victim.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows uses the permissions of the folder")
def test_only_the_owner_can_read(store: PackStore, tmp_path: Path) -> None:
    write_new(tmp_path / "a", "x")
    for path in (tmp_path / "a", tmp_path / "data" / "context.sqlite3"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_only_ordinary_files_are_read(tmp_path: Path) -> None:
    paths = [tmp_path, tmp_path / "missing"]
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "pipe")  # reading it would wait forever
        paths.append(tmp_path / "pipe")
    for path in paths:
        with pytest.raises(PackError) as caught:
            read_pack(path)
        assert code_of(caught) is PackErrorCode.FILE_UNREADABLE
