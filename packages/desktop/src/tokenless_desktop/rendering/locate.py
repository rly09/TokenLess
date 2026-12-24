"""Find a passage or a search text on a page, and return the boxes to mark.

The engine stores passages without positions, and in its own reading order. So a passage is found
again by its letters and digits. What cannot be found is reported, never guessed.
"""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import NamedTuple

_GRID = 10_000
_MIN_KEY = 10  # shorter pieces, such as "12.5", would match in wrong places
_SOFT_HYPHENS = "\u00ad\ufffe\x02"
_PIECES = re.compile(r"\n+|(?<=[.!?;:])\s+")


class Rect(NamedTuple):
    """Relative to the page: 0 is its left or top edge, 1 its right or bottom edge."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class PageText:
    chars: str
    boxes: tuple[int, ...]  # x0, y0, x1, y1 for each character, from 0 to 10,000

    @cached_property
    def letters(self) -> tuple[str, tuple[int, ...]]:
        return _reduced(self.chars, _letters)

    @cached_property
    def words(self) -> tuple[str, tuple[int, ...]]:
        return _reduced(self.chars, _spaced)

    def box(self, index: int) -> tuple[int, int, int, int]:
        x0, y0, x1, y1 = self.boxes[4 * index : 4 * index + 4]
        return x0, y0, x1, y1


def locate_passage(page: PageText, texts: Iterable[str]) -> tuple[list[Rect], bool]:
    """Boxes of the texts, line by line, and whether every longer part was found."""
    ranges: list[tuple[int, int]] = []
    complete = True
    position = 0
    for text in texts:
        for piece in [text] if _find(page, text, position) else _PIECES.split(text):
            found, whole = _locate(page, piece, position)
            ranges.extend(found)
            complete = complete and whole
            if found:
                position = found[-1][1]
    return _rects(page, ranges), complete


def find_text(page: PageText, wanted: str) -> list[list[Rect]]:
    """Every occurrence of a search text, without regard to case and line breaks."""
    key = normalized(wanted)
    if not key:
        return []
    stream, sources = page.words
    return [
        _rects(page, [(sources[at], sources[at + len(key) - 1] + 1)])
        for at in _occurrences(stream, key)
    ]


def count_text(text: str, wanted: str) -> int:
    key = normalized(wanted)
    return sum(1 for _ in _occurrences(_reduced(text, _spaced)[0], key)) if key else 0


def normalized(text: str) -> str:
    return _reduced(text, _spaced)[0].strip()


def _occurrences(stream: str, key: str) -> Iterable[int]:
    at = stream.find(key)
    while at >= 0:
        yield at
        at = stream.find(key, at + len(key))


def _locate(page: PageText, text: str, position: int) -> tuple[list[tuple[int, int]], bool]:
    """Halve a text that is not on the page as a whole, for example because of a note in it."""
    size = len(_reduced(text, _letters)[0])
    if size < _MIN_KEY:
        return [], True  # too short to say
    found = _find(page, text, position)
    if found is not None:
        return [found], True
    words = text.split()
    if size < 2 * _MIN_KEY or len(words) < 2:
        return [], False
    middle = len(words) // 2
    first, first_whole = _locate(page, " ".join(words[:middle]), position)
    second, second_whole = _locate(
        page, " ".join(words[middle:]), first[-1][1] if first else position
    )
    return first + second, first_whole and second_whole


def _find(page: PageText, text: str, position: int) -> tuple[int, int] | None:
    """Range of characters. Of several occurrences, the first after `position`."""
    key = _reduced(text, _letters)[0]
    if len(key) < _MIN_KEY:
        return None
    stream, sources = page.letters
    at = stream.find(key, bisect_left(sources, position))
    if at < 0:
        at = stream.find(key)
    return None if at < 0 else (sources[at], sources[at + len(key) - 1] + 1)


def _rects(page: PageText, ranges: Sequence[tuple[int, int]]) -> list[Rect]:
    """One box for each line of each range."""
    lines: list[list[int]] = []
    for start, end in ranges:
        current: list[int] | None = None
        for index in range(start, end):
            x0, y0, x1, y1 = page.box(index)
            if page.chars[index].isspace() or x1 <= x0 or y1 <= y0:
                continue
            if current is not None and _same_line(current, (x0, y0, x1, y1)):
                current[:] = (
                    min(current[0], x0),
                    min(current[1], y0),
                    max(current[2], x1),
                    max(current[3], y1),
                )
            else:
                current = [x0, y0, x1, y1]
                lines.append(current)
    return [_rect(line) for line in lines]


def _same_line(line: list[int], box: tuple[int, int, int, int]) -> bool:
    height = min(line[3] - line[1], box[3] - box[1])
    overlap = min(line[3], box[3]) - max(line[1], box[1])
    gap = max(box[0] - line[2], line[0] - box[2])
    return overlap > height / 2 and gap < 4 * height


def _letters(char: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", char).casefold() if c.isalnum())


def _spaced(char: str) -> str:
    if char.isspace():
        return " "
    return unicodedata.normalize("NFKC", char).casefold()


def _reduced(text: str, reduce: Callable[[str], str]) -> tuple[str, tuple[int, ...]]:
    """The characters that count, and where each comes from. Spaces are joined."""
    stream: list[str] = []
    sources: list[int] = []
    joined = False  # after a hyphen that PDFium marks as one that only divides a word
    for index, char in enumerate(text):
        if char in _SOFT_HYPHENS:
            joined = True
            continue
        if joined and char.isspace():
            continue
        joined = False
        for part in reduce(char):
            if part == " " and stream and stream[-1] == " ":
                continue
            stream.append(part)
            sources.append(index)
    return "".join(stream), tuple(sources)


def text_lines(page: PageText) -> list[tuple[str, Rect]]:
    """Runs of characters on one line, in the order of the PDF."""
    lines: list[tuple[str, Rect]] = []
    start = 0
    for end in range(len(page.chars) + 1):
        if end < len(page.chars) and page.chars[end] not in "\r\n":
            continue
        if page.chars[start:end].strip():
            lines.extend(_parts(page, start, end))
        start = end + 1
    return lines


def _parts(page: PageText, start: int, end: int) -> Iterable[tuple[str, Rect]]:
    """Usually one part. PDFium also joins distant columns to one line, and those are divided."""
    text = ""
    line: list[int] | None = None
    for index in range(start, end):
        x0, y0, x1, y1 = page.box(index)
        visible = not page.chars[index].isspace() and x1 > x0 and y1 > y0
        if visible and line is not None and not _same_line(line, (x0, y0, x1, y1)):
            yield text, _rect(line)
            text, line = "", None
        text += page.chars[index]
        if visible:
            line = (
                [x0, y0, x1, y1]
                if line is None
                else [min(line[0], x0), min(line[1], y0), max(line[2], x1), max(line[3], y1)]
            )
    if line is not None:
        yield text, _rect(line)


def _rect(box: Sequence[int]) -> Rect:
    x0, y0, x1, y1 = box
    return Rect(x0 / _GRID, y0 / _GRID, (x1 - x0) / _GRID, (y1 - y0) / _GRID)
