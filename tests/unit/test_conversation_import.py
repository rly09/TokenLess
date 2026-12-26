"""Exports of ChatGPT and Claude: structure is kept, gaps are visible, and bad files are safe."""

from __future__ import annotations

import json
import os
import struct
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chat_exports import ROOT, as_file, as_zip, chatgpt, chatgpt_message, claude, claude_message
from tokenless_context import PackError, PackErrorCode
from tokenless_context.conversations import Conversation, Message, Refused, exports, read_export
from tokenless_context.conversations.model import time_of


def read(path: Path) -> list[Conversation]:
    found = list(read_export(path))
    assert all(isinstance(item, Conversation) for item in found), found
    return [item for item in found if isinstance(item, Conversation)]


def one(tmp_path: Path, conversation: object) -> Conversation:
    (found,) = read(as_file(tmp_path / "conversations.json", conversation))
    return found


def refusal(path: Path) -> PackErrorCode:
    with pytest.raises(PackError) as caught:
        list(read_export(path))
    return caught.value.code


def outline(messages: tuple[Message, ...]) -> list[tuple[int, str, str, int | None, bool]]:
    return [(m.number, m.role, m.text, m.parent, m.main) for m in messages]


def test_chatgpt_keeps_roles_order_times_and_model(tmp_path: Path) -> None:
    found = one(tmp_path, chatgpt())
    assert (found.platform, found.title, found.source_id) == ("chatgpt", "Storage choice", "c1")
    assert (found.created_at, found.updated_at) == ("2026-01-01T10:00:00Z", "2026-01-01T11:00:00Z")
    assert outline(found.messages) == [
        (1, "user", "Which database should we use?", None, True),
        (2, "assistant", "Use SQLite, not Postgres.", 1, True),
    ]
    assert [m.model for m in found.messages] == [None, "gpt-5"]
    assert found.messages[0].created_at == "2026-01-01T10:00:00Z"


def test_claude_keeps_roles_order_and_times(tmp_path: Path) -> None:
    found = one(tmp_path, claude())
    assert (found.platform, found.title, found.source_id) == ("claude", "Tax return", "k1")
    assert found.updated_at == "2026-02-01T11:00:00Z"
    assert outline(found.messages) == [
        (1, "user", "When is the tax due?", None, True),
        (2, "assistant", "On 31 July, unless you have an adviser.", 1, True),
    ]


def test_edited_and_regenerated_messages_are_other_branches(tmp_path: Path) -> None:
    nodes: list[tuple[str, str, dict[str, Any] | None]] = [
        ("u1", "root", chatgpt_message("first wording")),
        ("a1", "u1", chatgpt_message("old answer", "assistant")),
        ("u2", "root", chatgpt_message("second wording")),
        ("a2", "u2", chatgpt_message("answer A", "assistant")),
        ("a3", "u2", chatgpt_message("answer B", "assistant")),
    ]
    found = one(tmp_path, chatgpt(nodes=nodes, current="a3"))
    assert outline(found.messages) == [
        (1, "user", "second wording", None, True),
        (2, "assistant", "answer B", 1, True),
        (3, "user", "first wording", None, False),
        (4, "assistant", "old answer", 3, False),
        (5, "assistant", "answer A", 1, False),
    ]


def test_claude_branches_if_the_export_has_links(tmp_path: Path) -> None:
    messages = [
        claude_message("h1", "a", parent_message_uuid=ROOT),
        claude_message("a1", "b", "assistant", parent_message_uuid="h1"),
        claude_message("a2", "c", "assistant", parent_message_uuid="h1"),
    ]
    found = one(tmp_path, claude(messages=messages))
    assert [(m.text, m.parent, m.main) for m in found.messages] == [
        ("a", None, True),
        ("c", 1, True),
        ("b", 1, False),
    ]


def test_what_is_not_kept_is_visible(tmp_path: Path) -> None:
    hidden = {"is_visually_hidden_from_conversation": True}
    picture = {"content_type": "image_asset_pointer", "asset_pointer": "file-service://x"}
    nodes: list[tuple[str, str, dict[str, Any] | None]] = [
        ("s", "root", chatgpt_message("be nice", "system")),
        ("h", "s", chatgpt_message("about me", metadata=hidden)),
        (
            "u",
            "h",
            chatgpt_message(
                "",
                content={"content_type": "multimodal_text", "parts": [picture, "What is this?"]},
                metadata={"attachments": [{"name": "plan.pdf"}]},
            ),
        ),
        ("t", "u", chatgpt_message("", "assistant", content={"content_type": "thoughts"})),
        (
            "c",
            "t",
            chatgpt_message(
                "",
                "assistant",
                content={"content_type": "code", "language": "python", "text": "print(1)\n"},
            ),
        ),
        ("o", "c", chatgpt_message("1", "tool", author={"role": "tool", "name": "python"})),
        ("e", "o", chatgpt_message("", "assistant")),
        ("a", "e", chatgpt_message("A plan.", "assistant")),
        ("x", "a", chatgpt_message("?", "critic")),
        ("n", "x", chatgpt_message("", "assistant", content={"content_type": "new_thing"})),
    ]
    found = one(tmp_path, chatgpt(nodes=nodes, current="n"))
    assert [[(p.type, p.text, p.label) for p in m.parts] for m in found.messages] == [
        [
            ("omitted", "", "image"),
            ("text", "What is this?", ""),
            ("omitted", "", "file: plan.pdf"),
        ],
        [("omitted", "", "reasoning")],
        [("code", "print(1)\n", "python")],
        [("omitted", "", "output of a tool: python")],
        [("text", "A plan.", "")],
        [("omitted", "", "new_thing")],
    ]
    assert [m.parent for m in found.messages] == [None, 1, 2, 3, 4, 5]
    assert found.skipped == {
        "empty messages": 1,
        "messages of an unknown role": 1,
        "messages that the website hides": 1,
        "system messages": 1,
    }


def test_claude_blocks_attachments_and_the_older_text_field(tmp_path: Path) -> None:
    artifact = {"content": "def f(): pass", "language": "python", "title": "f"}
    messages = [
        claude_message(
            "h1",
            "See file",
            attachments=[{"file_name": "log.txt", "extracted_content": "ERROR 42"}],
            files=[{"file_name": "photo.png"}],
        ),
        claude_message(
            "a1",
            "ignored, because the blocks have the text",
            "assistant",
            content=[
                {"type": "thinking", "thinking": "hm"},
                {"type": "text", "text": "Here:"},
                {"type": "tool_use", "name": "artifacts", "input": artifact},
                {"type": "tool_use", "name": "web_search", "input": {"query": "x"}},
                {"type": "tool_result", "content": []},
            ],
        ),
        {"uuid": "h2", "sender": "human", "text": "thanks"},
        claude_message("a2", "", "assistant"),
    ]
    found = one(tmp_path, claude(messages=messages))
    assert [[(p.type, p.text, p.label) for p in m.parts] for m in found.messages] == [
        [("text", "See file", ""), ("file", "ERROR 42", "log.txt"),
         ("omitted", "", "file: photo.png")],
        [("omitted", "", "reasoning"), ("text", "Here:", ""), ("code", "def f(): pass", "python"),
         ("omitted", "", "use of a tool: web_search"), ("omitted", "", "output of a tool")],
        [("text", "thanks", "")],
    ]  # fmt: skip
    assert found.skipped == {"empty messages": 1}


def test_archives_with_one_or_several_conversation_files(tmp_path: Path) -> None:
    path = as_zip(
        tmp_path / "export.zip",
        {
            "user.json": {"email": "x"},
            "chat.html": b"<html>",
            "conversations-000.json": [chatgpt("c1")],
            "data/conversations-001.json": [chatgpt("c2")],
            "../../conversations.json": [claude()],  # only the name is used, nothing is unpacked
            "shared_conversations.json": [{"id": "x"}],
        },
    )
    assert [c.source_id for c in read(path)] == ["c1", "c2", "k1"]
    assert [p.name for p in tmp_path.iterdir()] == ["export.zip"]


def test_a_bad_conversation_does_not_stop_the_others(tmp_path: Path) -> None:
    good = json.dumps(chatgpt())
    text = f'[{{"mapping": oops}}, {{"id": 1}}, {good}, {{"mapping": {{}}}}, {{"mapping": NaN}}]'
    (tmp_path / "a.json").write_text(text)
    found = list(read_export(tmp_path / "a.json"))
    assert [item if isinstance(item, Refused) else item.title for item in found] == [
        Refused("The file, conversation 1", "it is not valid JSON"),
        Refused("The file, conversation 2", "its format is not known"),
        "Storage choice",
        Refused("The file, conversation 4", "it has no messages"),
        Refused("The file, conversation 5", "it is not valid JSON"),
    ]


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", PackErrorCode.EXPORT_DAMAGED),
        (b"[", PackErrorCode.EXPORT_DAMAGED),
        (b'[{"mapping": {', PackErrorCode.EXPORT_DAMAGED),
        (b"[{}{}]", PackErrorCode.EXPORT_DAMAGED),
        (b"[{},]", PackErrorCode.EXPORT_DAMAGED),
        (b"[] []", PackErrorCode.EXPORT_DAMAGED),
        (b'[{"a": "\xff"}]', PackErrorCode.EXPORT_DAMAGED),
        (b"PK\x03\x04 not an archive", PackErrorCode.EXPORT_DAMAGED),
        (b'{"conversations": []}', PackErrorCode.EXPORT_UNSUPPORTED),
        (b"[1, 2]", PackErrorCode.EXPORT_UNSUPPORTED),
        (b'[{"header": "Gemini Apps", "title": "Prompted x"}]', PackErrorCode.EXPORT_UNSUPPORTED),
        (b"<html></html>", PackErrorCode.EXPORT_UNSUPPORTED),
        (b"%PDF-1.7", PackErrorCode.EXPORT_UNSUPPORTED),
    ],
)
def test_wrong_files_are_refused_by_name(tmp_path: Path, content: bytes, code: str) -> None:
    (tmp_path / "x").write_bytes(content)
    assert refusal(tmp_path / "x") is code


def test_paths_that_are_not_files(tmp_path: Path) -> None:
    paths = [tmp_path, tmp_path / "missing"]
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "pipe")  # reading it would wait forever
        paths.append(tmp_path / "pipe")
    for path in paths:
        assert refusal(path) is PackErrorCode.FILE_UNREADABLE


def test_archives_that_cannot_be_read(tmp_path: Path) -> None:
    other = as_zip(tmp_path / "other.zip", {"MyActivity.json": []})
    assert refusal(other) is PackErrorCode.EXPORT_UNSUPPORTED

    good = as_zip(tmp_path / "good.zip", {"conversations.json": [chatgpt()]}).read_bytes()
    locked = bytearray(good)
    for signature, flags in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        locked[locked.index(signature) + flags] |= 1
    (tmp_path / "locked.zip").write_bytes(locked)
    assert refusal(tmp_path / "locked.zip") is PackErrorCode.EXPORT_UNSUPPORTED

    for cut in (len(good) // 2, len(good) - 30):
        (tmp_path / "cut.zip").write_bytes(good[:cut])
        assert refusal(tmp_path / "cut.zip") is PackErrorCode.EXPORT_DAMAGED
    changed = bytearray(good)
    changed[80] ^= 0xFF
    (tmp_path / "changed.zip").write_bytes(changed)
    assert refusal(tmp_path / "changed.zip") is PackErrorCode.EXPORT_DAMAGED


def test_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bomb = as_zip(tmp_path / "bomb.zip", {"conversations.json": b"[" + b" " * 30_000_000})
    assert bomb.stat().st_size < 100_000
    monkeypatch.setattr(exports, "MAX_BYTES", 10_000_000)
    assert refusal(bomb) is PackErrorCode.EXPORT_TOO_LARGE

    long = chatgpt("long", nodes=[("a1", "root", chatgpt_message("x" * 5000))])
    path = as_file(tmp_path / "a.json", long, chatgpt())
    monkeypatch.setattr(exports, "MAX_CHARACTERS", 4000)
    found = list(read_export(path))
    assert found[0] == Refused("The file, conversation 1", "it is too large")
    assert isinstance(found[1], Conversation)

    monkeypatch.setattr(exports, "MAX_CHARACTERS", 10**9)
    monkeypatch.setattr(exports, "MAX_MARKS", 1000)
    (tmp_path / "b.json").write_text(f'[{{"mapping": [{"0," * 2000}0]}}, {json.dumps(chatgpt())}]')
    found = list(read_export(tmp_path / "b.json"))
    assert found[0] == Refused("The file, conversation 1", "it is too large")
    monkeypatch.setattr(exports, "MAX_MARKS", 10**9)
    (tmp_path / "c.json").write_text("[" + '{"a":' * 5000 + "1" + "}" * 5000 + "]")
    assert "too large" in str(list(read_export(tmp_path / "c.json")))


def test_a_long_list_of_files_in_an_archive_is_not_loaded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = as_zip(tmp_path / "a.zip", {f"file-{n}": b"" for n in range(300)})
    monkeypatch.setattr(exports, "_MAX_DIRECTORY", 5000)
    assert refusal(path) is PackErrorCode.EXPORT_TOO_LARGE
    data = bytearray(as_zip(tmp_path / "b.zip", {"conversations.json": []}).read_bytes())
    data[-10:-6] = struct.pack("<I", 2**31)  # a list of files of 2 GiB, says the archive
    (tmp_path / "b.zip").write_bytes(data)
    assert refusal(tmp_path / "b.zip") in (
        PackErrorCode.EXPORT_TOO_LARGE,
        PackErrorCode.EXPORT_DAMAGED,
    )


def test_damaged_trees_end(tmp_path: Path) -> None:
    text = chatgpt_message("x")
    circle: list[tuple[str, str, dict[str, Any] | None]] = [
        ("a", "b", text), ("b", "a", text), ("c", "c", text), ("d", "lost", text), ("e", "a", None),
        ("f", "e", text),
    ]  # fmt: skip
    for current in ("a", "f", "nowhere", None):
        found = one(tmp_path, chatgpt(nodes=circle, current=current))
        assert len(found.messages) == 5
        assert [m.number for m in found.messages] == [1, 2, 3, 4, 5]
        assert any(m.main for m in found.messages)


def test_a_very_long_conversation_is_fast(tmp_path: Path) -> None:
    size = 30_000  # deeper than Python could follow by recursion, and mostly without text
    nodes: list[tuple[str, str, dict[str, Any] | None]] = [
        (f"n{n}", f"n{n - 1}" if n else "root", chatgpt_message("x") if n % 1000 == 0 else None)
        for n in range(size)
    ]
    found = one(tmp_path, chatgpt(nodes=nodes[::-1], current=f"n{size - 1}"))
    assert [m.parent for m in found.messages] == [None, *range(1, 30)]


def test_broken_characters_and_wrong_types(tmp_path: Path) -> None:
    text = "half \ud83d, zero \0, whole \ud83d\ude00"
    item = chatgpt(title=None, nodes=[("a1", "root", chatgpt_message(text, time=float(10**30)))])  # type: ignore[arg-type]
    item["create_time"] = "yesterday"
    found = one(tmp_path, item)
    assert found.title == "Untitled conversation"
    assert found.messages[0].text == "half \ufffd, zero \ufffd, whole 😀"
    assert (found.created_at, found.messages[0].created_at) == (None, None)


_JSON = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | st.text(max_size=5),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(
        st.sampled_from(["message", "parent", "content", "parts", "author", "role", "metadata",
                         "content_type", "attachments", "sender", "text", "uuid", "type", "files",
                         "input", "name", "create_time"]), inner, max_size=4),
    max_leaves=12,
)  # fmt: skip


@given(st.dictionaries(st.text(max_size=2), _JSON, max_size=4), st.lists(_JSON, max_size=4), _JSON)
def test_any_types_give_a_conversation_or_a_reason(
    mapping: dict[str, Any], messages: list[Any], other: object
) -> None:
    for item in (
        {"mapping": mapping, "title": other, "current_node": other, "id": other},
        {"chat_messages": messages, "name": other, "uuid": other, "created_at": other},
    ):
        found = exports._conversation(json.dumps(item), "here")
        if isinstance(found, Conversation):
            assert len(found.hash) == 64
            assert found.messages


@given(st.lists(st.dictionaries(st.text(), _JSON | st.text(), max_size=3), max_size=5), st.data())
def test_the_scanner_finds_the_same_objects_as_json(
    items: list[dict[str, Any]], data: st.DataObject
) -> None:
    text = json.dumps(items, ensure_ascii=data.draw(st.booleans()), indent=data.draw(
        st.none() | st.just(1)))  # fmt: skip
    size = data.draw(st.integers(1, 9))

    def pieces() -> Iterator[str]:
        yield from (text[n : n + size] for n in range(0, len(text), size))

    assert [json.loads(found or "") for found in exports.elements(pieces())] == items


def test_an_archive_packed_in_another_way(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "a.zip", "w", zipfile.ZIP_BZIP2) as archive:
        archive.writestr("conversations.json", json.dumps([chatgpt()]))
    assert len(read(tmp_path / "a.zip")) == 1


def test_damaged_messages_are_counted(tmp_path: Path) -> None:
    item = chatgpt()
    item["mapping"]["x"] = "not a node"
    item["mapping"]["y"] = {"parent": "a1", "message": "not a message"}
    found = one(tmp_path, item)
    assert (len(found.messages), found.skipped) == (2, {"damaged messages": 2})
    found = one(tmp_path, claude(messages=[claude_message("a", "x"), "text", None]))  # type: ignore[list-item]
    assert (len(found.messages), found.skipped) == (1, {"damaged messages": 2})


@pytest.mark.parametrize("field", ["title", "create_time", "update_time", "current_node", "id"])
@pytest.mark.parametrize("value", [None, "missing", 5, [], {}, True])
def test_chatgpt_without_a_usable_field(tmp_path: Path, field: str, value: object) -> None:
    item = chatgpt()
    item[field] = value
    if value == "missing":
        del item[field]
    assert [m.text for m in one(tmp_path, item).messages] == [
        "Which database should we use?",
        "Use SQLite, not Postgres.",
    ]


@pytest.mark.parametrize("field", ["name", "created_at", "updated_at", "uuid"])
@pytest.mark.parametrize("value", [None, "missing", 5, [], {}, True])
def test_claude_without_a_usable_field(tmp_path: Path, field: str, value: object) -> None:
    item = claude()
    for target in (item, *item["chat_messages"]):
        target[field] = value
        if value == "missing":
            del target[field]
    found = one(tmp_path, item)
    assert [(m.number, m.role) for m in found.messages] == [(1, "user"), (2, "assistant")]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1767261600, "2026-01-01T10:00:00Z"),
        (1767261600.999, "2026-01-01T10:00:00Z"),
        ("2026-01-01T10:00:00Z", "2026-01-01T10:00:00Z"),
        ("2026-01-01T12:30:00.5+02:30", "2026-01-01T10:00:00Z"),
        ("2026-01-01T10:00:00", "2026-01-01T10:00:00Z"),
        (None, None),
        ("", None),
        ("soon", None),
        (0, None),
        (-5, None),
        (True, None),
        (1e300, None),
        ([], None),
    ],
)
def test_times(value: object, expected: str | None) -> None:
    assert time_of(value) == expected


def test_an_id_that_is_there_twice_names_no_message(tmp_path: Path) -> None:
    messages = [claude_message("same", "ok"), claude_message("same", "ok", "assistant")]
    found = one(tmp_path, claude(messages=messages))
    assert [(m.role, m.source_id) for m in found.messages] == [
        ("user", "same"),
        ("assistant", None),
    ]


@pytest.mark.parametrize("name", ["chat.html", "user.json", "folder"])
def test_the_message_says_what_to_give_instead(tmp_path: Path, name: str) -> None:
    (tmp_path / "folder").mkdir()
    (tmp_path / "chat.html").write_text("<html>")
    (tmp_path / "user.json").write_text('{"id": "x"}')
    with pytest.raises(PackError, match=r"ChatGPT and Claude: the ZIP, or conversations\.json"):
        list(read_export(tmp_path / name))
