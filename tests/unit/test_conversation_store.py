"""Stored conversations: no duplicates, search that finds them, and deletion that is complete."""

from __future__ import annotations

import sqlite3
import stat
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chat_exports import as_file, chatgpt, chatgpt_message, claude, claude_message
from tokenless_context import PackBuilder, PackError, PackErrorCode, PackIndex, PackStore
from tokenless_context.conversations import ConversationStore, Filter, add_messages, search
from tokenless_context.conversations import store as store_module


@pytest.fixture
def file(tmp_path: Path) -> Path:
    return tmp_path / "data" / "conversations.sqlite3"


@pytest.fixture
def store(file: Path) -> ConversationStore:
    return ConversationStore(file)


def test_import_twice_changes_nothing(store: ConversationStore, tmp_path: Path) -> None:
    export = as_file(tmp_path / "a.json", chatgpt(), claude())
    before = export.read_bytes()
    first = store.import_file(export)
    assert (first.added, first.updated, first.unchanged, first.messages) == (2, 0, 0, 4)
    kept = store.summaries()
    again = store.import_file(export)
    assert (again.added, again.updated, again.unchanged, again.messages) == (0, 0, 2, 0)
    # The same conversation in a file of another name, and twice in one file.
    twice = store.import_file(as_file(tmp_path / "b.json", chatgpt(), chatgpt()))
    assert (twice.added, twice.unchanged) == (0, 2)
    assert store.summaries() == kept
    assert [(s.platform, s.title, s.messages, s.file) for s in kept] == [
        ("claude", "Tax return", 2, "a.json"),
        ("chatgpt", "Storage choice", 2, "a.json"),
    ]
    assert export.read_bytes() == before


def test_a_longer_version_replaces_and_an_older_one_does_not(
    store: ConversationStore, tmp_path: Path
) -> None:
    old = as_file(tmp_path / "old.json", chatgpt())
    nodes = [
        ("u1", "root", chatgpt_message("Which database should we use?")),
        ("a1", "u1", chatgpt_message("Use DuckDB.", "assistant")),
        ("u2", "a1", chatgpt_message("Why?")),
    ]
    longer = chatgpt(nodes=nodes, current="u2", update_time=1767270000)
    store.import_file(old)
    identifier = store.summaries()[0].id
    report = store.import_file(as_file(tmp_path / "new.json", longer))
    assert (report.added, report.updated) == (0, 1)
    assert store.import_file(old).older == 1
    summary, messages = store.load(identifier)
    assert (summary.messages, len(messages), summary.file) == (3, 3, "new.json")
    assert [hit.message.number for hit in search(store, "DuckDB").messages] == [2]
    assert search(store, "Postgres").messages == ()


def test_conversations_without_an_id_are_known_by_their_content(
    store: ConversationStore, tmp_path: Path
) -> None:
    item = chatgpt(id=None, conversation_id=None)
    store.import_file(as_file(tmp_path / "a.json", item))
    assert store.import_file(as_file(tmp_path / "b.json", item)).unchanged == 1


def test_a_damaged_file_leaves_nothing(store: ConversationStore, tmp_path: Path) -> None:
    export = as_file(tmp_path / "a.json", chatgpt(), claude())
    export.write_bytes(export.read_bytes()[:-20])
    with pytest.raises(PackError) as caught:
        store.import_file(export)
    assert caught.value.code is PackErrorCode.EXPORT_DAMAGED
    assert store.summaries() == []


def test_deleted_text_is_not_in_the_file(
    store: ConversationStore, file: Path, tmp_path: Path
) -> None:
    secret = claude("k2", "Zebrafish", [claude_message("h", "The quokka jumps")])
    store.import_file(as_file(tmp_path / "a.json", chatgpt(), secret))
    assert b"quokka" in file.read_bytes()
    (name,) = [s.id for s in store.summaries() if s.title == "Zebrafish"]
    with pytest.raises(PackError):  # all or nothing
        store.delete([name, "0" * 8])
    assert len(store.summaries()) == 2
    store.delete([name])
    data = file.read_bytes()
    assert b"quokka" not in data
    assert b"Zebrafish" not in data
    assert search(store, "quokka").messages == ()
    assert len(search(store, "SQLite").messages) == 1
    assert [path.name for path in file.parent.iterdir()] == [file.name]
    for action in (store.load, store.find):
        with pytest.raises(PackError) as caught:
            action(name)
        assert caught.value.code is PackErrorCode.CONVERSATION_NOT_FOUND


def test_conversations_are_apart_from_packs(
    store: ConversationStore, file: Path, tmp_path: Path
) -> None:
    packs = PackStore(file.parent / "context.sqlite3")
    before = (file.parent / "context.sqlite3").read_bytes()
    store.import_file(as_file(tmp_path / "a.json", chatgpt()))
    assert packs.summaries() == []
    assert (file.parent / "context.sqlite3").read_bytes() == before
    assert PackIndex([]).search("SQLite") == []
    if sys.platform != "win32":
        assert stat.S_IMODE(file.stat().st_mode) == 0o600


def test_a_store_of_a_newer_version_is_not_touched(file: Path) -> None:
    file.parent.mkdir()
    connection = sqlite3.connect(file)
    connection.execute("PRAGMA user_version = 9")
    connection.close()
    before = file.read_bytes()
    with pytest.raises(PackError, match="conversations were saved by a newer version"):
        ConversationStore(file)
    assert file.read_bytes() == before


def test_search_ranks_filters_and_points_to_the_message(
    store: ConversationStore, tmp_path: Path
) -> None:
    long = "Something else entirely. " * 60 + "The migrations run at night." + " More words." * 60
    messages = [
        claude_message("h1", "How do migrations work?", created_at="2026-03-01T00:00:00Z"),
        claude_message("a1", long, "assistant", created_at="2026-03-05T23:30:00Z"),
        claude_message("h2", "Lunch?", files=[{"file_name": "menu-friday.pdf"}]),
    ]
    store.import_file(as_file(tmp_path / "a.json", chatgpt(), claude("k", "Plans", messages)))

    found = search(store, "migration")  # another form of the word
    assert [hit.message.number for hit in found.messages] == [1, 2]
    hit = found.messages[1]
    assert "The migrations run at night." in hit.excerpt
    assert hit.excerpt.startswith("… ")
    assert hit.excerpt.endswith(" …")
    assert hit.excerpt.strip("… ") in long
    assert len(hit.excerpt) <= 310
    assert hit.reference == f"{hit.conversation.id[:8]}:2"

    def numbers(where: Filter, question: str = "migration") -> list[int]:
        return [hit.message.number for hit in search(store, question, where).messages]

    assert numbers(Filter(role="assistant")) == [2]
    assert numbers(Filter(since="2026-03-02")) == [2]
    assert numbers(Filter(until="2026-03-05")) == [1, 2]
    assert numbers(Filter(until="2026-03-04")) == [1]
    assert numbers(Filter(platform="chatgpt")) == []
    assert numbers(Filter(conversation=hit.conversation.id)) == [1, 2]
    assert len(search(store, "migration", limit=1).messages) == 1
    # Names of files and titles
    assert numbers(Filter(), "menu-friday.pdf") == [3]
    assert [item.title for item in search(store, "storage choices").titles] == ["Storage choice"]
    # The start of a word, exact words, other languages, and nothing
    assert numbers(Filter(), "igratio") == [1, 2]
    assert numbers(Filter(), '"run at night"') == [2]
    assert search(store, '"night at run"').missing_phrases == ("night at run",)
    for question in ("", "  ", '""', "zzqq"):
        assert search(store, question).messages == ()


def test_code_and_other_languages_are_found(store: ConversationStore, tmp_path: Path) -> None:
    code = "```python\ndef load_index(path):\n    return IndexStore(path)\n```"
    messages = [claude_message("a", code, "assistant"), claude_message("b", "検索を速くする")]
    store.import_file(as_file(tmp_path / "a.json", claude(messages=messages)))
    for question, number in (("load_index", 1), ("IndexStore(path)", 1), ("検索", 2)):
        assert [h.message.number for h in search(store, question).messages] == [number]


def test_the_ranking_is_the_one_of_the_engine(store: ConversationStore, tmp_path: Path) -> None:
    """The stored terms must give the same order as terms made from all texts at once."""
    from tokenless_context.ranking import Ranker

    texts = [f"{'cat ' * (n % 4)}{'dog ' * (n % 3)}{'filler ' * n}end" for n in range(30)]
    messages = [claude_message(f"m{n}", text) for n, text in enumerate(texts)]
    store.import_file(as_file(tmp_path / "a.json", claude(messages=messages)))
    for question in ("cat", "dogs and cats", '"cat dog"', "filler"):
        expected = [n + 1 for n in Ranker(texts).best(question, 10)]
        found = search(store, question, limit=len(expected)).messages
        assert [hit.message.number for hit in found] == expected


def test_terms_are_made_again_after_an_update_of_the_engine(
    store: ConversationStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.import_file(as_file(tmp_path / "a.json", chatgpt()))
    before = search(store, "SQLite")
    monkeypatch.setattr(store_module, "_engine_version", lambda: "next")
    monkeypatch.setattr(store_module, "terms", lambda text: ["same"] if "SQLite" in text else [])
    assert search(store, "same").messages[0].message == before.messages[0].message


def test_very_long_words_do_not_stop_the_import(store: ConversationStore, tmp_path: Path) -> None:
    text = "a_b" * 20_000 + " quokka"
    store.import_file(as_file(tmp_path / "a.json", claude(messages=[claude_message("a", text)])))
    assert "quokka" in search(store, "quokka").messages[0].excerpt


def test_nothing_of_a_deleted_conversation_can_be_found(
    store: ConversationStore, file: Path, tmp_path: Path
) -> None:
    message = claude_message(
        "h",
        "The quokka jumps",
        attachments=[{"file_name": "wombat.txt", "extracted_content": "koala"}],
    )
    store.import_file(as_file(tmp_path / "a.json", claude("k2", "Zebrafish", [message]), chatgpt()))
    (name,) = [s.id for s in store.summaries("claude")]
    questions = ("quokka", "quok", '"quokka jumps"', "wombat.txt", "koala", "Zebrafish")
    for question in questions:
        found = search(store, question)
        assert found.messages or found.titles, question
    store.delete([name])
    for question in questions:
        found = search(store, question)
        assert (found.messages, found.titles) == ((), ()), question
    data = file.read_bytes().lower()
    for word in (b"quokka", b"wombat", b"koala", b"zebrafish", name.encode()):
        assert word not in data
    connection = sqlite3.connect(file)
    left = connection.execute(
        "SELECT (SELECT count(*) FROM messages), (SELECT count(DISTINCT message) FROM terms)"
    ).fetchone()
    connection.close()
    assert left == (2, 2)  # those of the other conversation


def test_replaced_text_is_not_in_the_file(
    store: ConversationStore, file: Path, tmp_path: Path
) -> None:
    old = claude(messages=[claude_message("h", "The quokka jumps")])
    new = claude(messages=[claude_message("h", "It sleeps")], updated_at="2026-03-01T00:00:00Z")
    store.import_file(as_file(tmp_path / "a.json", old))
    assert store.import_file(as_file(tmp_path / "b.json", new)).updated == 1
    assert b"quokka" not in file.read_bytes()


def test_an_updated_export_changes_only_what_is_new(
    store: ConversationStore, tmp_path: Path
) -> None:
    store.import_file(as_file(tmp_path / "a.json", chatgpt("c1"), chatgpt("c2"), claude()))
    kept = {s.id: s for s in store.summaries()}
    longer = claude(
        messages=[*claude()["chat_messages"], claude_message("h2", "Thanks")],
        updated_at="2026-03-01T00:00:00Z",
    )
    export = as_file(tmp_path / "b.json", chatgpt("c1"), chatgpt("c2"), longer, chatgpt("c3"))
    report = store.import_file(export)
    assert (report.added, report.updated, report.unchanged, report.messages) == (1, 1, 2, 5)
    now = {s.id: s for s in store.summaries()}
    assert set(kept) < set(now)
    assert sorted(s.messages for s in now.values()) == [2, 2, 2, 3]


def test_titles_follow_the_filters(store: ConversationStore, tmp_path: Path) -> None:
    undated = claude("k2", "Tax draft", [{"uuid": "h", "sender": "human", "text": "x"}])
    store.import_file(as_file(tmp_path / "a.json", claude(), undated))

    def titles(**where: str) -> list[str]:
        return sorted(item.title for item in search(store, "tax", Filter(**where)).titles)

    assert titles() == ["Tax draft", "Tax return"]
    assert titles(role="assistant") == ["Tax return"]
    assert titles(since="2026-02-01", until="2026-02-01") == ["Tax return"]  # has a date
    assert titles(since="2026-02-02") == []
    assert titles(platform="chatgpt") == []
    # Filters work together.
    both = Filter(platform="claude", role="assistant", since="2026-01-01")
    assert [h.message.role for h in search(store, "July", both).messages] == ["assistant"]


_TEXT = st.text(st.characters(), max_size=8)


@settings(max_examples=60, deadline=None)
@given(
    st.lists(st.tuples(_TEXT, st.sampled_from(["human", "assistant"]), _TEXT), max_size=5), _TEXT
)
def test_any_text_can_be_stored_found_and_quoted(
    values: list[tuple[str, str, str]], title: str
) -> None:
    messages = [
        claude_message(
            "m", text, sender, attachments=[{"file_name": name, "extracted_content": text}]
        )
        for text, sender, name in values
    ]
    with TemporaryDirectory() as folder:
        store = ConversationStore(Path(folder) / "c.sqlite3")
        store.import_file(as_file(Path(folder) / "a.json", claude(title=title, messages=messages)))
        for summary in store.summaries():
            _, everything = store.load(summary.id)
            found = [message for message in everything if message.text.strip()]
            if not found:
                continue
            builder = PackBuilder(summary.title)
            add_messages(builder, summary, found)
            pack = builder.build()
            quoted = {quote.text for item in pack.evidence for quote in item.quotes}
            assert quoted == {p.text for m in found for p in m.parts if p.type != "omitted"}
            for message in found:
                speaker = "AI" if message.role == "assistant" else "User"
                assert any(
                    item.section[0].startswith(f"{speaker}, message {message.number}")
                    for item in pack.evidence
                )
            search(store, found[0].text)
