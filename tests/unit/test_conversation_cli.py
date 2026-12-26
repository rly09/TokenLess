"""`tokenless chats` as a user types it, from an export to a pack in another AI tool."""

from __future__ import annotations

import json
import socket
from collections.abc import Callable
from pathlib import Path

import pytest

from chat_exports import as_file, as_zip, chatgpt, chatgpt_message, claude, claude_message
from tokenless_context import PackStore, dumps, loads
from tokenless_core.cli import main

Run = Callable[..., tuple[int, str, str]]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Run:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setenv("TOKENLESS_HOME", str(tmp_path / "home"))

    def command(*arguments: str | Path) -> tuple[int, str, str]:
        code = main([str(argument) for argument in arguments])
        out = capsys.readouterr()
        return code, out.out, out.err

    return command


@pytest.fixture
def imported(run: Run, tmp_path: Path) -> Run:
    path = as_zip(tmp_path / "export.zip", {"conversations.json": [chatgpt(), claude()]})
    code, out, err = run("chats", "import", path)
    assert (code, err) == (0, "")
    assert "export.zip: 2 added, 0 updated, 0 unchanged. 4 messages saved." in out
    return run


def test_from_an_export_to_a_pack(imported: Run, tmp_path: Path) -> None:
    run = imported
    code, out, _ = run("chats", "search", "which sqlite", "--json")
    assert code == 0
    hit = json.loads(out)["messages"][0]
    assert (hit["message"], hit["role"], hit["platform"]) == (2, "assistant", "chatgpt")
    assert hit["excerpt"] == "Use SQLite, not Postgres."

    chosen = hit["reference"].replace(":2", ":1-2")
    packs = PackStore(tmp_path / "home" / "context.sqlite3")
    code, out, err = run("chats", "pack", chosen)
    assert code == 0
    assert "Storage choice (User, message 1, 2026-01-01):\n  > Which database" in out
    assert "Storage choice (AI, message 2, 2026-01-01):\n  > Use SQLite, not Postgres." in out
    assert "Nothing was saved" in err
    assert packs.summaries() == []

    code, out, _ = run("chats", "pack", chosen, "--title", "Database", "--save")
    assert code == 0
    (summary,) = packs.summaries()
    pack = packs.load(summary.id)
    assert loads(dumps(pack).encode()) == pack
    stored = json.loads(run("chats", "show", hit["reference"][:8], "--json")[1])
    (source,) = pack.sources
    assert (source.type, source.title, source.platform, source.sha256) == (
        "conversation", "Storage choice", "chatgpt", stored["hash"],
    )  # fmt: skip
    assert [(q.text, q.block, q.page) for item in pack.evidence for q in item.quotes] == [
        ("Which database should we use?", "c1-u1", None),
        ("Use SQLite, not Postgres.", "c1-a1", None),
    ]
    code, out, _ = run("pack", "render", pack.id[:8])
    assert "> Use SQLite, not Postgres." in out

    # More messages, from another conversation, as the next revision
    other = json.loads(run("chats", "search", "tax", "--json")[1])["messages"][0]["reference"]
    assert run("chats", "pack", other, "--add-to", pack.id[:8])[0] == 0
    assert packs.load(pack.id) == pack
    assert run("chats", "pack", other, "--add-to", pack.id[:8], "--save")[0] == 0
    assert (packs.load(pack.id).revision, len(packs.load(pack.id).sources)) == (2, 2)
    code, _, err = run("chats", "pack", other, "--add-to", pack.id[:8], "--save")
    assert (code, "already" in err) == (1, True)

    # A pack is a copy: it stays when the conversations are deleted.
    assert "Deleted 2 conversations" in run("chats", "delete", "--all")[1]
    assert len(packs.load(pack.id).evidence) == 3


def test_list_show_and_delete(imported: Run) -> None:
    run = imported
    lines = run("chats", "list")[1].splitlines()
    assert [line.split("  ")[-1] for line in lines] == ["Tax return", "Storage choice"]
    assert len(run("chats", "list", "--platform", "claude")[1].splitlines()) == 1
    name = lines[0].split()[0]
    code, out, _ = run("chats", "show", name)
    assert code == 0
    assert "[2] AI, 2026-02-01 10:00:00Z\nOn 31 July, unless you have an adviser." in out
    assert run("chats", "delete", name)[0] == 0
    assert len(run("chats", "list")[1].splitlines()) == 1
    code, _, err = run("chats", "show", name)
    assert (code, err.split(":")[0]) == (1, "CONVERSATION_NOT_FOUND")
    for wrong in (("delete",), ("delete", "abcd", "--all")):
        assert run("chats", *wrong)[0] == 1
    assert len(run("chats", "list")[1].splitlines()) == 1


def test_other_branches_and_gaps_are_shown(run: Run, tmp_path: Path) -> None:
    content = {"content_type": "multimodal_text", "parts": [{"content_type": "x_pointer"}]}
    nodes = [
        ("u1", "root", chatgpt_message("old wording")),
        ("u2", "root", chatgpt_message("new wording")),
        ("a1", "u2", chatgpt_message("", "assistant", content=content)),
    ]
    run("chats", "import", as_file(tmp_path / "a.json", chatgpt(nodes=nodes)))
    name = run("chats", "list")[1].split()[0]
    out = run("chats", "show", name)[1]
    assert "old wording" not in out
    assert "1 messages are on other branches" in out
    assert "[not imported: x_pointer]" in out
    assert "(follows nothing)\nold wording" in run("chats", "show", name, "--branches")[1]
    assert "on another branch" in run("chats", "search", "old")[1]
    assert "from another branch" in run("chats", "pack", f"{name}:3")[1]
    code, _, err = run("chats", "pack", f"{name}:1-2")
    assert (code, "no text to quote in message 2" in err) == (1, True)


@pytest.mark.parametrize("reference", ["x", "{0}", "{0}:", "{0}:0", "{0}:3", "{0}:2-1", "{0}:1,,2"])
def test_wrong_references(imported: Run, reference: str) -> None:
    name = imported("chats", "list")[1].split()[0]
    code, out, err = imported("chats", "pack", reference.format(name), "--save")
    assert (code, out) == (1, "")
    assert err.split(":")[0] in ("PACK_INVALID", "CONVERSATION_NOT_FOUND")


def test_one_bad_file_does_not_hide_the_other(run: Run, tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('[{"mapping": {')
    code, out, err = run("chats", "import", bad, as_file(tmp_path / "good.json", claude()))
    assert code == 1
    assert "bad.json: EXPORT_DAMAGED" in err
    assert "Nothing was imported" in err
    assert "good.json: 1 added" in out


def test_warnings_and_unsafe_text(run: Run, tmp_path: Path) -> None:
    messages = [claude_message("a", "\x1b[31mred, key ghp_" + "a" * 36)]
    item = claude(title="T\x1b[0m \u202eevil", messages=messages)
    run("chats", "import", as_file(tmp_path / "a.json", item))
    name = run("chats", "list")[1].split()[0]
    code, out, err = run("chats", "pack", f"{name}:1")
    assert code == 0
    assert "a GitHub token" in err
    for text in (out, err, run("chats", "show", name)[1], run("chats", "search", "red")[1]):
        assert "\x1b" not in text
        assert "\u202e" not in text


def test_nothing_found_and_wrong_days(imported: Run) -> None:
    code, _, err = imported("chats", "search", "zzqq")
    assert (code, err) == (3, "Nothing was found.\n")
    with pytest.raises(SystemExit):
        imported("chats", "search", "tax", "--since", "yesterday")


def test_a_file_is_not_quoted_as_the_words_of_a_person(run: Run, tmp_path: Path) -> None:
    attached = [{"file_name": "log.txt", "extracted_content": "ERROR 42"}]
    messages = [
        claude_message("same", "ok", attachments=attached),
        claude_message("same", "ok", "assistant"),
    ]
    run("chats", "import", as_file(tmp_path / "a.json", claude(messages=messages)))
    name = run("chats", "list")[1].split()[0]
    out = run("chats", "pack", f"{name}:1-2", "--save")[1]
    assert "(User, message 1, 2026-02-01):\n  > ok\n" in out
    assert "(User, message 1, 2026-02-01 > attached file: log.txt):\n  > ERROR 42" in out
    assert "(AI, message 2, 2026-02-01):\n  > ok" in out  # equal words, another speaker
    packs = PackStore(tmp_path / "home" / "context.sqlite3")
    pack = packs.load(packs.summaries()[0].id)
    assert pack.entries == ()  # no decision, fact or other statement was made of them
    assert len(pack.evidence) == 3


def test_a_deleted_conversation_cannot_be_used(imported: Run) -> None:
    name = imported("chats", "list")[1].split()[0]
    imported("chats", "delete", name)
    for command in (("show", name), ("pack", f"{name}:1"), ("search", "x", "--in", name)):
        code, out, err = imported("chats", *command)
        assert (code, out, err.split(":")[0]) == (1, "", "CONVERSATION_NOT_FOUND")


def test_an_export_without_conversations(run: Run, tmp_path: Path) -> None:
    code, out, _ = run("chats", "import", as_file(tmp_path / "a.json"))
    assert (code, out) == (0, "a.json: the file has no conversations.\n")
