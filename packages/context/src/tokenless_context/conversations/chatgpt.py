"""One conversation of the official ChatGPT export.

The format has no public description. Every field may be missing or have another type. What is
not understood is counted or marked as omitted, never guessed.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from tokenless_context.conversations.model import (
    ASSISTANT,
    CHATGPT,
    CODE,
    OMITTED,
    TEXT,
    TOOL,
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

_ASSETS = {
    "image_asset_pointer": "image",
    "audio_asset_pointer": "audio",
    "video_container_asset_pointer": "video",
    "real_time_user_audio_video_asset_pointer": "audio and video",
}
_REASONING = ("thoughts", "reasoning_recap")


def matches(item: Mapping[str, Any]) -> bool:
    return isinstance(item.get("mapping"), dict)


def read(item: Mapping[str, Any]) -> Conversation:
    skipped: Counter[str] = Counter()
    nodes: dict[str, Node] = {}
    for name, value in item["mapping"].items():
        fields = value if isinstance(value, dict) else {}
        parent = fields.get("parent")
        data = fields.get("message")
        message = _message(data, skipped) if isinstance(data, dict) else None
        if not isinstance(value, dict) or not (data is None or isinstance(data, dict)):
            skipped["damaged messages"] += 1
        nodes[name] = Node(name, parent if isinstance(parent, str) else None, message)
    last = item.get("current_node")
    if not isinstance(last, str) or last not in nodes:
        last = _newest(nodes)
    return Conversation(
        platform=CHATGPT,
        title=name_of(item.get("title")) or UNTITLED,
        messages=arranged(nodes, last),
        created_at=time_of(item.get("create_time")),
        updated_at=time_of(item.get("update_time")),
        source_id=id_of(item.get("conversation_id")) or id_of(item.get("id")),
        skipped=counted(skipped),
    )


def _message(data: Mapping[str, Any], skipped: Counter[str]) -> Message | None:
    author = _object(data.get("author"))
    metadata = _object(data.get("metadata"))
    role = author.get("role")
    parts = _parts(_object(data.get("content")), metadata)
    if not has_content(parts):
        # The root and the instructions of the website are usually empty.
        if role in (USER, ASSISTANT):
            skipped["empty messages"] += 1
        return None
    if metadata.get("is_visually_hidden_from_conversation") is True:
        skipped["messages that the website hides"] += 1
        return None
    if role == TOOL:
        tool = name_of(author.get("name"), 60)
        parts = (Part(OMITTED, label=f"output of a tool{f': {tool}' if tool else ''}"),)
    elif role not in (USER, ASSISTANT):
        skipped["system messages" if role == "system" else "messages of an unknown role"] += 1
        return None
    return Message(
        number=0,
        role=str(role),
        parts=parts,
        created_at=time_of(data.get("create_time")),
        model=name_of(metadata.get("model_slug"), 100) or None,
        source_id=id_of(data.get("id")),
    )


def _parts(content: Mapping[str, Any], metadata: Mapping[str, Any]) -> tuple[Part, ...]:
    kind = content.get("content_type")
    found: list[Part] = []
    if kind in ("text", "multimodal_text"):
        values = content.get("parts")
        for value in values if isinstance(values, list) else []:
            found += _part(value)
    elif kind == "code":
        language = name_of(content.get("language"), 40)
        text = clean(content.get("text"))
        found.append(Part(CODE, text, "" if language == "unknown" else language))
    elif kind in _REASONING:
        found.append(Part(OMITTED, label="reasoning"))
    elif kind is not None:
        found.append(Part(OMITTED, label=name_of(kind, 60) or "unknown content"))
    attached = metadata.get("attachments")
    for value in attached if isinstance(attached, list) else []:
        name = name_of(_object(value).get("name"))
        found.append(Part(OMITTED, label=f"file: {name}" if name else "file"))
    return tuple(part for part in found if part.type == OMITTED or part.text.strip())


def _part(value: object) -> list[Part]:
    if isinstance(value, str):
        return [Part(TEXT, clean(value))]
    fields = _object(value)
    kind = fields.get("content_type")
    if kind == "audio_transcription" and isinstance(fields.get("text"), str):
        return [Part(TEXT, clean(fields["text"]))]
    label = _ASSETS.get(kind) if isinstance(kind, str) else None
    return [Part(OMITTED, label=label or name_of(kind, 60) or "unknown content")]


def _newest(nodes: Mapping[str, Node]) -> str | None:
    """For an export that does not say which branch was shown last."""
    kept = [(node.message.created_at or "", n, name)
            for n, (name, node) in enumerate(nodes.items()) if node.message]  # fmt: skip
    return max(kept)[2] if kept else None


def _object(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, dict) else {}
