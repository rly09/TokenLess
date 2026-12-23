"""Character-level cleanup.

NFKC is deliberately not used: it rewrites superscripts, fractions and symbols
("10\u00b2" becomes "102"), which changes meaning.
"""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
}
_INVISIBLE = {"\u200b", "\ufeff", "\u2060"}
_LIGATURE_PATTERN = re.compile("[" + "".join(_LIGATURES) + "]")
_SPACES = re.compile(r"[^\S\n]+")


class CleanText(NamedTuple):
    text: str
    removed: str
    inserted: str


def clean_characters(text: str) -> CleanText:
    """Expand ligatures, compose accents and drop invisible characters, recording each edit."""
    removed: list[str] = []
    inserted: list[str] = []

    def expand(match: re.Match[str]) -> str:
        removed.append(match.group())
        inserted.append(_LIGATURES[match.group()])
        return inserted[-1]

    result = _LIGATURE_PATTERN.sub(expand, text)
    dropped = [char for char in result if _is_dropped(char)]
    if dropped:
        removed.extend(dropped)
        result = "".join(char for char in result if not _is_dropped(char))
    composed = unicodedata.normalize("NFC", result)
    if composed != result:
        removed.append(result)
        inserted.append(composed)
    return CleanText(composed, "".join(removed), "".join(inserted))


def collapse_spaces(text: str) -> str:
    return _SPACES.sub(" ", text).strip()


def _is_dropped(char: str) -> bool:
    return char in _INVISIBLE or (unicodedata.category(char) == "Cc" and not char.isspace())
