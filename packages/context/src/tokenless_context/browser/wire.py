"""Native messaging: four bytes of length, then JSON in UTF-8.

The browser takes at most 1 MB in one message. A longer answer is sent as parts of its JSON text.
"""

from __future__ import annotations

import json
import struct
from collections.abc import Mapping
from typing import BinaryIO

MAX_REQUEST = 64 * 1024 * 1024  # the browser does not send more
_LENGTH = struct.Struct("=I")
# A character needs at most 4 bytes, also after it is quoted once more. This stays below 1 MB.
_PART = 240_000


class BrokenConnection(Exception):
    """The stream cannot be read any further."""


def read(stream: BinaryIO) -> bytes | None:
    """The next message, or None at the regular end."""
    head = stream.read(_LENGTH.size)
    if not head:
        return None
    if len(head) < _LENGTH.size:
        raise BrokenConnection
    size = _LENGTH.unpack(head)[0]
    if size > MAX_REQUEST:
        raise BrokenConnection
    body = stream.read(size)
    if len(body) < size:
        raise BrokenConnection
    return body


def write(stream: BinaryIO, answer: Mapping[str, object]) -> None:
    text = _json(answer)
    if len(text) <= _PART:
        _send(stream, text)
        return
    parts = [text[start : start + _PART] for start in range(0, len(text), _PART)]
    for number, part in enumerate(parts):
        _send(
            stream,
            _json({"id": answer["id"], "part": number, "parts": len(parts), "text": part}),
        )


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _send(stream: BinaryIO, text: str) -> None:
    body = text.encode("utf-8")
    stream.write(_LENGTH.pack(len(body)) + body)
    stream.flush()
