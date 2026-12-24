"""The handoff form: the AI that a user already has open writes down the state of a task.

TokenLess gives the user a request to send, and reads the reply. It calls no model itself. A reply
can be wrong or incomplete, so its entries are marked as written by a model. Whatever does not fit
the form becomes a note: no text is dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from tokenless_context.codec import MAX_NAME
from tokenless_context.model import (
    CODE,
    DECISION,
    FACT,
    GOAL,
    NEXT_STEP,
    NOTE,
    OPEN_QUESTION,
    REQUIREMENT,
    Code,
    Origin,
    PackBuilder,
)

REQUEST = """\
Write down the state of our work so that another AI tool can continue it. Use exactly the form below, as Markdown.

Rules:
- One statement per bullet. Keep numbers, names, conditions, exceptions and the word "not" exactly as we agreed.
- Include every requirement and decision that is still valid. For a decision add a line "Reason:".
- If something is uncertain or was never settled, put it under Open questions. Do not guess.
- Copy code unchanged into fenced blocks, with a line "File: path" before each. Leave out code that did not change.
- Leave out passwords, keys and personal data.
- Write "None" under a heading that has nothing.

# <short title of the task>

## Goal
- ...

## Requirements
- ...

## Decisions
- ...
  Reason: ...

## Open questions
- ...

## Next steps
- ...

## Facts
- ...

## Code
File: path/to/file
```language
...
```

## Notes
- ...
"""  # noqa: E501 - a person copies this text, so its lines are not broken

_HEADINGS = {
    "goal": GOAL,
    "goals": GOAL,
    "requirement": REQUIREMENT,
    "requirements": REQUIREMENT,
    "constraints": REQUIREMENT,
    "decision": DECISION,
    "decisions": DECISION,
    "open question": OPEN_QUESTION,
    "open questions": OPEN_QUESTION,
    "next step": NEXT_STEP,
    "next steps": NEXT_STEP,
    "fact": FACT,
    "facts": FACT,
    "code": CODE,
    "note": NOTE,
    "notes": NOTE,
}
_HEADING = re.compile(r" {0,3}(#{1,6})\s+(.*)")
_BULLET = re.compile(r" ?(?:[-*•]|\d{1,3}[.)])\s+(.*)")
_REASON = re.compile(r"\s*(?:[-*]\s+)?\**Reason:?\**:?\s+(.*)", re.IGNORECASE)
_FILE = re.compile(r"\s*(?:[-*]\s+)?\**(?:File|Path):?\**:?\s+`?([^`]+?)`?\s*", re.IGNORECASE)
_FENCE = re.compile(r"\s{0,3}(`{3,}|~{3,})\s*([^`\s]*).*")
_NOTHING = re.compile(r"(?:none|nothing|n/a|-)\.?", re.IGNORECASE)


@dataclass(slots=True)
class Draft:
    kind: str
    text: str
    reason: str | None = None
    code: Code | None = None


@dataclass(frozen=True, slots=True)
class FormReply:
    title: str | None
    drafts: tuple[Draft, ...]


def parse_reply(text: str) -> FormReply:
    return _Reader(_unwrapped(text.replace("\r\n", "\n").split("\n"))).read()


def add_reply(
    builder: PackBuilder, reply: FormReply, *, platform: str | None = None, model: str | None = None
) -> list[str]:
    origin = Origin("model", "handoff_form", platform, model)
    return [
        builder.add_entry(draft.kind, draft.text, origin, reason=draft.reason, code=draft.code)
        for draft in reply.drafts
    ]


def _unwrapped(lines: list[str]) -> list[str]:
    """Some models put the whole answer into one code block."""
    filled = [number for number, line in enumerate(lines) if line.strip()]
    if len(filled) < 3:
        return lines
    first, last = filled[0], filled[-1]
    opening = _FENCE.fullmatch(lines[first])
    if (
        opening
        and opening[2].lower() in ("", "markdown", "md", "text")
        and lines[last].strip() == opening[1]
        and any(_HEADING.fullmatch(line) for line in lines[first:last])
    ):
        return lines[first + 1 : last]
    return lines


class _Reader:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines
        self._title: str | None = None
        self._kind = NOTE
        self._drafts: list[Draft] = []
        self._open: Draft | None = None  # the entry that the next line continues
        self._path: str | None = None

    def read(self) -> FormReply:
        position = 0
        while position < len(self._lines):
            line = self._lines[position]
            if fence := _FENCE.fullmatch(line):
                end = self._end_of_block(position, fence[1])
                self._block(fence[2], self._lines[position : end + 1])
                position = end
            elif heading := _HEADING.fullmatch(line):
                self._heading(len(heading[1]), heading[2].rstrip("# \t"))
            else:
                self._line(line)
            position += 1
        self._keep_path()
        for draft in self._drafts:
            draft.text = draft.text.strip("\n") if draft.kind != CODE else draft.text
        kept = tuple(d for d in self._drafts if d.text.strip() and not _is_nothing(d))
        return FormReply(self._title, kept)

    def _end_of_block(self, start: int, fence: str) -> int:
        for number in range(start + 1, len(self._lines)):
            found = self._lines[number].strip()
            if len(found) >= len(fence) and not found.strip(fence[0]):
                return number
        return len(self._lines)  # never closed: the rest is code

    def _heading(self, level: int, name: str) -> None:
        self._keep_path()
        self._open = None
        plain = name.strip("*_: ")
        kind = _HEADINGS.get(plain.lower())
        if kind is not None:
            self._kind = kind
        elif level == 1 and self._title is None and _is_title(plain):
            self._title = plain
        else:  # a heading of its own: keep it with the text below
            self._kind = NOTE
            self._add(name)

    def _line(self, line: str) -> None:
        if not line.strip():
            if self._open is not None and self._open.kind != CODE:
                self._open.text += "\n"
            return
        if self._kind == CODE and (path := _FILE.fullmatch(line)):
            self._keep_path()
            self._path = path[1].strip()
            return
        if (
            self._open is not None
            and self._open.reason is None
            and (why := _REASON.fullmatch(line))
        ):
            self._open.reason = why[1]
            return
        if bullet := _BULLET.fullmatch(line):
            self._add(bullet[1])
        elif self._open is None:
            self._add(line.strip())
        elif self._open.reason is not None:
            self._open.reason += f"\n{line.strip()}"
        else:
            self._open.text += f"\n{line.removeprefix('  ')}"

    def _block(self, language: str, lines: list[str]) -> None:
        if self._kind != CODE:  # code inside a statement belongs to it
            if self._open is None:
                self._add("\n".join(lines))
            elif self._open.reason is not None:
                self._open.reason += "\n" + "\n".join(lines)
            else:
                self._open.text += "\n" + "\n".join(lines)
            return
        closed = len(lines) > 1 and not lines[-1].strip().strip("`~")
        text = "\n".join(lines[1:-1] if closed else lines[1:])
        path, self._path = self._path, None
        usable = path if path is not None and _is_relative(path) else None
        if path is not None and usable is None:
            self._add(f"File: {path}")
        self._open = None
        if text.strip():
            self._drafts.append(Draft(CODE, text, code=Code(language[:64] or None, usable)))

    def _add(self, text: str) -> None:
        self._open = Draft(self._kind if self._kind != CODE else NOTE, text)
        self._drafts.append(self._open)

    def _keep_path(self) -> None:
        """A path without code after it."""
        if self._path is not None:
            path, self._path = self._path, None
            self._add(f"File: {path}")


def _is_nothing(draft: Draft) -> bool:
    return draft.reason is None and bool(_NOTHING.fullmatch(draft.text.strip()))


def _is_title(text: str) -> bool:
    return bool(text) and len(text) <= MAX_NAME and text.isprintable()


def _is_relative(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    outside = parts[0] in ("", "~") or ".." in parts or bool(re.match(r"[A-Za-z]:", path))
    return not outside and _is_title(path)
