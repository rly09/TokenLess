"""Output of the commands. Text of packs and conversations can come from anyone."""

from __future__ import annotations

import io
import json
import re
import sys

# Escape sequences could change what a terminal shows, and other marks reorder the text.
_UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def prepare_output() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper) and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")


def safe(text: str) -> str:
    return _UNSAFE.sub(lambda m: f"\\u{ord(m[0]):04x}", text)


def say(text: str) -> None:
    text = safe(text)
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def say_json(value: object) -> None:
    """The escapes of `say` are also valid inside JSON texts."""
    say(json.dumps(value, ensure_ascii=False, indent=2))
