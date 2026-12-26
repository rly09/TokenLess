"""Exports for tests, made from the structure alone. No text of a real person is in them."""

from __future__ import annotations

import json
import zipfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = "00000000-0000-4000-8000-000000000000"


def chatgpt_message(
    text: str, role: str = "user", *, time: float = 1767261600, **more: object
) -> dict[str, Any]:
    return {
        "author": {"role": role, "name": None, "metadata": {}},
        "create_time": time,
        "content": {"content_type": "text", "parts": [text]},
        "metadata": {"model_slug": "gpt-5"} if role == "assistant" else {},
        **more,
    }


def chatgpt(
    name: str = "c1",
    title: str = "Storage choice",
    nodes: Sequence[tuple[str, str, dict[str, Any] | None]] | None = None,
    current: str | None = "a1",
    **more: object,
) -> dict[str, Any]:
    """`nodes`: ID, ID of the parent, message. The root is added."""
    if nodes is None:
        nodes = [
            ("u1", "root", chatgpt_message("Which database should we use?")),
            ("a1", "u1", chatgpt_message("Use SQLite, not Postgres.", "assistant")),
        ]
    mapping: dict[str, Any] = {"root": {"id": "root", "message": None, "parent": None}}
    for node, parent, message in nodes:
        data = None if message is None else {"id": f"{name}-{node}", **message}
        mapping[node] = {"id": node, "message": data, "parent": parent, "children": []}
    return {
        "id": name,
        "conversation_id": name,
        "title": title,
        "create_time": 1767261600.5,
        "update_time": 1767265200.25,
        "mapping": mapping,
        "current_node": current,
        **more,
    }


def claude_message(name: str, text: str, sender: str = "human", **more: object) -> dict[str, Any]:
    return {
        "uuid": name,
        "sender": sender,
        "text": text,
        "content": [{"type": "text", "text": text}],
        "created_at": "2026-02-01T10:00:00.123456Z",
        "attachments": [],
        "files": [],
        **more,
    }


def claude(
    name: str = "k1",
    title: str = "Tax return",
    messages: list[dict[str, Any]] | None = None,
    **more: object,
) -> dict[str, Any]:
    return {
        "uuid": name,
        "name": title,
        "created_at": "2026-02-01T10:00:00.000000Z",
        "updated_at": "2026-02-01T11:00:00.000000Z",
        "chat_messages": messages
        if messages is not None
        else [
            claude_message("h1", "When is the tax due?"),
            claude_message("a1", "On 31 July, unless you have an adviser.", "assistant"),
        ],
        **more,
    }


def as_file(path: Path, *conversations: object) -> Path:
    path.write_text(json.dumps(conversations), encoding="utf-8")
    return path


def as_zip(path: Path, files: dict[str, object]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content if isinstance(content, bytes) else json.dumps(content))
    return path
