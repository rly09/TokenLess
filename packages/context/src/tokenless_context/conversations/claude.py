"""One conversation of the official Claude export.

The format has no public description. Every field may be missing or have another type. What is
not understood is counted or marked as omitted, never guessed.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from tokenless_context.conversations.model import (
    ASSISTANT,
    CLAUDE,
    CODE,
    FILE,
    OMITTED,
    TEXT,
    UNTITLED,
    USER,
    Conversation,
    Message,
    Node,
    Part,
    arranged,
    clean,
    counted,
    has_content,
    id_of,
    name_of,
    time_of,
)

_ROLES = {"human": USER, "assistant": ASSISTANT}


def matches(item: Mapping[str, Any]) -> bool:
    return isinstance(item.get("chat_messages"), list)


def read(item: Mapping[str, Any]) -> Conversation:
    skipped: Counter[str] = Counter()
    values = [value for value in item["chat_messages"] if isinstance(value, dict)]
    if damaged := len(item["chat_messages"]) - len(values):
        skipped["damaged messages"] += damaged
    # Without links between messages, they follow each other in the order of the file.
    linked = any(isinstance(value.get("parent_message_uuid"), str) for value in values)
    nodes: dict[str, Node] = {}
    previous: str | None = None
    for number, value in enumerate(values):
        name = id_of(value.get("uuid")) or f"message {number}"
        if name in nodes:
            name = f"message {number}"
        parent = value.get("parent_message_uuid") if linked else previous
        nodes[name] = Node(
            name, parent if isinstance(parent, str) else None, _message(value, skipped)
        )
        previous = name
    return Conversation(
        platform=CLAUDE,
        title=name_of(item.get("name")) or UNTITLED,
        messages=arranged(nodes, previous),
        created_at=time_of(item.get("created_at")),
        updated_at=time_of(item.get("updated_at")),
        source_id=id_of(item.get("uuid")),
        skipped=counted(skipped),
    )


def _message(value: Mapping[str, Any], skipped: Counter[str]) -> Message | None:
    parts = _parts(value)
    role = _ROLES.get(str(value.get("sender")))
    if role is None:
        skipped["messages of an unknown role"] += 1
        return None
    if not has_content(parts):
        skipped["empty messages"] += 1
        return None
    return Message(
        number=0,
        role=role,
        parts=parts,
        created_at=time_of(value.get("created_at")),
        source_id=id_of(value.get("uuid")),
    )


def _parts(value: Mapping[str, Any]) -> tuple[Part, ...]:
    blocks = value.get("content")
    found = [_block(block) for block in blocks] if isinstance(blocks, list) else []
    if not has_content(tuple(found)):
        found = [Part(TEXT, clean(value.get("text")))]  # the only text in older exports
    for item in _objects(value.get("attachments")):
        name = name_of(item.get("file_name")) or "attachment"
        text = clean(item.get("extracted_content"))
        found.append(Part(FILE, text, name) if text.strip() else _file(name))
    found += [_file(name_of(item.get("file_name"))) for item in _objects(value.get("files"))]
    return tuple(part for part in found if part.type == OMITTED or part.text.strip())


def _block(block: object) -> Part:
    fields = block if isinstance(block, dict) else {}
    kind = fields.get("type")
    if kind == "text":
        return Part(TEXT, clean(fields.get("text")))
    if kind == "thinking":
        return Part(OMITTED, label="reasoning")
    if kind == "tool_use":
        name = name_of(fields.get("name"), 60)
        data = fields.get("input")
        if name == "artifacts" and isinstance(data, dict) and clean(data.get("content")).strip():
            return Part(CODE, clean(data["content"]), name_of(data.get("language"), 40))
        return Part(OMITTED, label=f"use of a tool{f': {name}' if name else ''}")
    if kind == "tool_result":
        return Part(OMITTED, label="output of a tool")
    return Part(OMITTED, label=name_of(kind, 60) or "unknown content")


def _file(name: str) -> Part:
    return Part(OMITTED, label=f"file: {name}" if name else "file")


def _objects(value: object) -> list[Mapping[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []
