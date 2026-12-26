"""Messages that a person chose, as quoted evidence of a context pack.

A message is quoted word for word, with who said it, its number and its date. So an answer of an
AI stays visible as such, and is never taken for a statement of the user or a fact.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from tokenless_context.conversations.model import ASSISTANT, FILE, OMITTED, Message
from tokenless_context.conversations.store import ConversationSummary
from tokenless_context.errors import invalid
from tokenless_context.evidence import one_line
from tokenless_context.model import PackBuilder, Quote

_BLOCK = re.compile(r"[A-Za-z0-9_-]{1,64}")


def add_messages(
    builder: PackBuilder, summary: ConversationSummary, messages: Sequence[Message]
) -> list[str]:
    """One piece of evidence for each message, and one for each file attached to it, because a
    file is not what the person said. Returns the IDs. The source has the hash of the stored
    conversation, and each quote the ID that the website gave to the message."""
    chosen = [(message, _passages(message)) for message in messages]
    empty = [str(message.number) for message, passages in chosen if not passages]
    if empty:
        raise invalid(f"There is no text to quote in message {', '.join(empty)}.")
    source = builder.add_source(
        "conversation",
        one_line(summary.title),
        sha256=summary.hash,
        platform=summary.platform,
    )
    return [
        builder.add_evidence(source, quotes, [_label(message), *section])
        for message, passages in chosen
        for quotes, section in passages
    ]


def _passages(message: Message) -> list[tuple[list[Quote], list[str]]]:
    """Quotes, and the name of the file that they are from."""
    known = message.source_id
    block = known if known and _BLOCK.fullmatch(known) else f"m{message.number}"
    said: list[Quote] = []
    files: list[tuple[list[Quote], list[str]]] = []
    for part in message.parts:
        if part.type == OMITTED or not part.text.strip():
            continue
        quote = Quote(part.text, block=block)
        if part.type == FILE:
            files.append(([quote], [one_line(f"attached file: {part.label}")]))
        else:
            said.append(quote)
    return [*([(said, [])] if said else []), *files]


def _label(message: Message) -> str:
    """For example "AI, message 12, 2026-01-31"."""
    parts = ["AI" if message.role == ASSISTANT else "User", f"message {message.number}"]
    if message.created_at:
        parts.append(message.created_at[:10])
    if not message.main:
        parts.append("from another branch")
    return ", ".join(parts)
