"""Conversations from exports of AI websites, as they are kept on this computer.

An export is a tree: an edited question or a new answer starts another branch. `main` marks the
messages of the branch that the website showed last. They are numbered first, from 1, and the
messages of the other branches follow. So no two versions of an answer look like one conversation.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from tokenless_context.model import timestamp

CHATGPT = "chatgpt"
CLAUDE = "claude"
PLATFORMS = (CHATGPT, CLAUDE)

USER = "user"
ASSISTANT = "assistant"
TOOL = "tool"
ROLES = (USER, ASSISTANT, TOOL)

TEXT = "text"
CODE = "code"  # `label` is the language
FILE = "file"  # text of an attached file; `label` is its name
OMITTED = "omitted"  # not in the store; `label` says what it was, such as "image"

UNTITLED = "Untitled conversation"
_UNSTORABLE = re.compile("[\0\ud800-\udfff]")
_ID_SPACE = uuid.UUID("6f0a3b0e-3f3c-5f0e-8f43-0d2f1d3c9b51")  # any fixed value


@dataclass(frozen=True, slots=True)
class Part:
    type: str  # TEXT, CODE, FILE or OMITTED
    text: str = ""
    label: str = ""


@dataclass(frozen=True, slots=True)
class Message:
    number: int  # from 1, in the order described above
    role: str  # one of ROLES
    parts: tuple[Part, ...]
    parent: int | None = None  # number of the message that this one follows
    main: bool = True
    created_at: str | None = None  # in UTC, as in a context pack
    model: str | None = None
    source_id: str | None = None  # ID that the website gave

    @property
    def text(self) -> str:
        """Everything that was said, without the names of files and languages."""
        return "\n\n".join(part.text for part in self.parts if part.type != OMITTED)

    @property
    def search_text(self) -> str:
        names = (p.label for p in self.parts if p.type in (FILE, OMITTED) and p.label)
        return "\n".join((self.text, *names))


@dataclass(frozen=True, slots=True)
class Conversation:
    platform: str
    title: str
    messages: tuple[Message, ...]
    created_at: str | None = None
    updated_at: str | None = None
    source_id: str | None = None  # ID that the website gave
    skipped: Mapping[str, int] = field(default_factory=dict)  # what was not kept, and how often

    @property
    def hash(self) -> str:
        """SHA-256 of the content. The same conversation in another export has the same."""
        content = [
            self.platform,
            self.title,
            self.created_at,
            self.source_id,
            [
                [m.role, m.parent, m.main, m.created_at, m.model, m.source_id, _pairs(m)]
                for m in self.messages
            ],
        ]
        data = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    @property
    def id(self) -> str:
        """The same for every export of this conversation, if the website gave it an ID."""
        return str(uuid.uuid5(_ID_SPACE, f"{self.platform}\n{self.source_id or self.hash}"))


@dataclass(frozen=True, slots=True)
class Node:
    """A message as an importer finds it, before the branches are sorted out."""

    id: str
    parent: str | None
    message: Message | None  # None: nothing to keep, but others can follow it


def arranged(nodes: Mapping[str, Node], last: str | None) -> tuple[Message, ...]:
    """The messages in the order of `Conversation`. `last` is the end of the main branch."""
    main: list[str] = []
    on_main: set[str] = set()
    current = last
    while (
        current is not None and current in nodes and current not in on_main
    ):  # an export can be damaged into a circle
        main.append(current)
        on_main.add(current)
        current = nodes[current].parent
    order = [*reversed(main), *(name for name in nodes if name not in on_main)]
    kept = [name for name in order if nodes[name].message is not None]
    numbers = {name: number for number, name in enumerate(kept, 1)}
    parents = _kept_parents(nodes)
    found = []
    seen: set[str] = set()
    for name in kept:
        message = nodes[name].message
        assert message is not None  # noqa: S101 - chosen above
        parent = parents[name]
        # An ID that is there twice does not name a message, and must not make two look like one.
        source_id = message.source_id if message.source_id not in seen else None
        if source_id:
            seen.add(source_id)
        found.append(
            Message(
                number=numbers[name],
                role=message.role,
                parts=message.parts,
                parent=None if parent is None else numbers[parent],
                main=name in on_main,
                created_at=message.created_at,
                model=message.model,
                source_id=source_id,
            )
        )
    return tuple(found)


def _kept_parents(nodes: Mapping[str, Node]) -> dict[str, str | None]:
    """For each node the nearest one above it that is kept. Every node is visited once."""
    found: dict[str, str | None] = {}
    for start in nodes:
        path: list[str] = []
        on_path: set[str] = set()
        name = start
        while name not in found and name not in on_path:
            path.append(name)
            on_path.add(name)
            parent = nodes[name].parent
            if parent is None or parent not in nodes:
                found[name] = None
                break
            name = parent
        else:
            if name in on_path:  # a circle has no beginning, so one is chosen
                found[name] = None
        for name in reversed(path):
            if name in found:
                continue
            parent = nodes[name].parent
            assert parent is not None  # noqa: S101 - otherwise it was found above
            found[name] = parent if nodes[parent].message is not None else found[parent]
    return found


# --- For importers: values of an export can have any type ---


def clean(value: object) -> str:
    """Text that can be stored. Broken characters become U+FFFD; nothing else is changed."""
    if not isinstance(value, str):
        return ""
    if not _UNSTORABLE.search(value):
        return value
    whole = value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return whole.replace("\0", "\ufffd")


def name_of(value: object, limit: int = 300) -> str:
    """One short line."""
    text = "".join(c if c.isprintable() else " " for c in clean(value))
    return " ".join(text.split())[:limit]


def id_of(value: object) -> str | None:
    text = clean(value)
    return text if 0 < len(text) <= 200 else None


def time_of(value: object) -> str | None:
    """Seconds since 1970, or ISO 8601. A time that cannot be read is left out."""
    try:
        if isinstance(value, str):
            moment = datetime.fromisoformat(value)
            moment = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            moment = datetime.fromtimestamp(value, UTC)
        else:
            return None
        return timestamp(moment)
    except (ValueError, OverflowError, OSError):
        return None


def has_content(parts: tuple[Part, ...]) -> bool:
    return any(part.type == OMITTED or part.text.strip() for part in parts)


def counted(skipped: Counter[str]) -> dict[str, int]:
    return dict(sorted(skipped.items()))


def _pairs(message: Message) -> list[tuple[str, str, str]]:
    return [(part.type, part.text, part.label) for part in message.parts]
