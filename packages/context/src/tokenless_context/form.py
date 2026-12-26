"""The handoff form: the AI that a user already has open writes down the state of a task.

TokenLess gives the user a request to send, and reads the reply. It calls no model itself. A reply
can be wrong or incomplete, so its entries are marked as written by a model. Whatever does not fit
the form becomes a note: no text is dropped.

Copying a reply from a website can lose the "#" of its headings. `_unmarked_headings` finds them.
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
_LABEL = re.compile(r"\W*(?:Reason|File|Path)\b", re.IGNORECASE)
_SENTENCE_END = tuple(".,;!?。、！？")
_MAX_UNKNOWN_HEADING = 60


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
    unknown_headings: tuple[str, ...] = ()  # they are notes, and so is what they stand above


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
    ):
        inside = lines[first + 1 : last]
        if any(_HEADING.fullmatch(line) for line in inside) or _unmarked_headings(inside):
            return inside
    return lines


def _end_of_block(lines: list[str], start: int, fence: str) -> int:
    for number in range(start + 1, len(lines)):
        found = lines[number].strip()
        if len(found) >= len(fence) and not found.strip(fence[0]):
            return number
    return len(lines)  # never closed: the rest is code


def _unmarked_headings(lines: list[str]) -> dict[int, int]:
    """Lines that were headings before a copy lost their "#", with their level.

    Only the names in the form can start a section. The result is empty, and the reply is read as
    it stands, unless there are two different sections, one of them only without a marker.
    """
    marked: dict[int, str | None] = {}
    named: dict[int, str] = {}
    text: list[int] = []  # lines with text, outside code
    position = 0
    while position < len(lines):
        line = lines[position]
        if fence := _FENCE.fullmatch(line):
            text.append(position)
            position = _end_of_block(lines, position, fence[1])
        elif heading := _HEADING.fullmatch(line):
            text.append(position)
            marked[position] = _section(heading[2].rstrip("# \t"))
        elif line.strip():
            text.append(position)
            if (kind := _section(line)) and line.strip("*_")[:1].isupper():
                named[position] = kind
        position += 1

    sections = {number: kind for number, kind in marked.items() if kind}
    unmarked: dict[int, str] = {}
    headings = named.keys() | marked.keys()
    for index, number in enumerate(text):
        if number in named and _starts_section(lines, text, index, headings):
            unmarked[number] = named[number]
    known = set(sections.values())
    if not set(unmarked.values()) - known or len(known | set(unmarked.values())) < 2:
        return {}

    levels = dict.fromkeys(unmarked, 2)
    first = text.index(min(unmarked.keys() | marked.keys()))
    if first and _is_unmarked_title(lines, text[first - 1]):
        levels[text[first - 1]] = 1
    # A heading that the form does not have. "Rejected alternatives" under Decisions shows why its
    # bullets become notes: a wrong section is worse than none.
    inside = False
    for index, number in enumerate(text[:-1]):
        if number in unmarked or number in marked:
            inside = number in unmarked
        elif (
            inside
            and _BULLET.fullmatch(lines[text[index + 1]])
            and _looks_like_heading(lines[number])
            and unmarked.get(text[index - 1]) != GOAL  # the goal itself, with details below it
            and (text[index - 1] in unmarked or _stands_apart(lines, number))
        ):
            levels[number] = 2
    return levels


def _section(name: str) -> str | None:
    return _HEADINGS.get(name.rstrip().strip("*_: ").lower()) if name[:1].strip() else None


def _starts_section(lines: list[str], text: list[int], index: int, headings: set[int]) -> bool:
    """A name of a section, alone on its line, can also be the end of a sentence."""
    number = text[index]
    if index + 1 < len(text):
        after = lines[text[index + 1]]
        if (
            text[index + 1] in headings
            or _BULLET.fullmatch(after)
            or _FENCE.fullmatch(after)
            or _FILE.fullmatch(after)
            or _NOTHING.fullmatch(after.strip())
            or (
                index + 2 < len(text)
                and _looks_like_heading(after)
                and _BULLET.fullmatch(lines[text[index + 2]])
            )
        ):
            return index == 0 or not (
                text[index - 1] == number - 1 and lines[number - 1].rstrip().endswith((",", ";"))
            )
    # Followed by a sentence or by nothing, so it must stand apart from the text above it.
    return index <= 1 or _is_blank(lines, number - 1) or number - 1 in headings


def _stands_apart(lines: list[str], number: int) -> bool:
    """Otherwise the line may continue the entry above it."""
    above = lines[number - 1].rstrip()
    return (
        not above
        or _is_blank(lines, number + 1)
        or (above.endswith(_SENTENCE_END) and not above.endswith((",", ";", "、")))
    )


def _is_blank(lines: list[str], number: int) -> bool:
    return not lines[number].strip()


def _is_unmarked_title(lines: list[str], number: int) -> bool:
    line = lines[number]
    return (
        (number == 0 or _is_blank(lines, number - 1))
        and not line[:1].isspace()
        and not _BULLET.fullmatch(line)
        and not _FENCE.fullmatch(line)
        and not _LABEL.match(line)
        and not line.rstrip("*_ ").endswith((*_SENTENCE_END, ":"))
        and _is_title(line.strip("*_: "))
    )


def _looks_like_heading(line: str) -> bool:
    plain = line.rstrip().strip("*_:")
    return (
        plain[:1].isalnum()
        and not plain[0].islower()
        and len(plain) <= _MAX_UNKNOWN_HEADING
        and not plain.endswith(_SENTENCE_END)
        and not _BULLET.fullmatch(line)
        and not _LABEL.match(line)
        and not _NOTHING.fullmatch(plain)
    )


class _Reader:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines
        self._unmarked = _unmarked_headings(lines)
        self._title: str | None = None
        self._kind = NOTE
        self._drafts: list[Draft] = []
        self._open: Draft | None = None  # the entry that the next line continues
        self._path: str | None = None
        self._unknown: list[str] = []

    def read(self) -> FormReply:
        position = 0
        while position < len(self._lines):
            line = self._lines[position]
            if fence := _FENCE.fullmatch(line):
                end = _end_of_block(self._lines, position, fence[1])
                self._block(fence[2], self._lines[position : end + 1])
                position = end
            elif heading := _HEADING.fullmatch(line):
                self._heading(len(heading[1]), heading[2].rstrip("# \t"))
            elif level := self._unmarked.get(position):
                self._heading(level, line.strip())
            else:
                self._line(line)
            position += 1
        self._keep_path()
        for draft in self._drafts:
            draft.text = draft.text.strip("\n") if draft.kind != CODE else draft.text
        kept = tuple(d for d in self._drafts if d.text.strip() and not _is_nothing(d))
        return FormReply(self._title, kept, tuple(self._unknown))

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
            if plain:
                self._unknown.append(plain)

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
        if path is not None and (usable is None or not text.strip()):  # no code to carry it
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
