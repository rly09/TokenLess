"""Warnings about a pack before it is saved or handed over: likely secrets and hidden text.

Known patterns only, so no warning does not mean that there is nothing. Nothing is removed. A
finding names the place and never the text.

There are two looks. One goes through the parts of the pack, and knows the exact place. The other
goes through the finished text as it is handed over, so that nothing can be in it unseen.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from tokenless_context.model import KINDS, Pack
from tokenless_context.render import EVIDENCE, LeftOut, items_of

_SECRETS = {
    "a private key": re.compile(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY"),
    "an AWS key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "a GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50})"),
    "a Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10}"),
    "a Google API key": re.compile(r"\bAIza[A-Za-z0-9_-]{35}"),
    "an API key": re.compile(r"\bsk-[A-Za-z0-9_-]{20}"),
    "a signed web token": re.compile(r"\beyJ[A-Za-z0-9_-]{10,2000}\.eyJ[A-Za-z0-9_-]{10}"),
    "a password in an address": re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s/:@]{1,100}:[^\s/@]+@"),
    "a password": re.compile(
        r"(?i)\b(?:password|passwd|api[_-]?key|secret[_-]?key|access[_-]?token)\b"
        r"[\"']?\s{0,3}[:=]\s{0,3}[\"']?[^\s\"']{8}"
    ),
}
# Text that a person does not see but a model reads: tag characters, and marks that reorder text.
_HIDDEN = re.compile("[\U000e0000-\U000e007f\u202a-\u202e\u2066-\u2069\u200b\u2060\ufeff]")


@dataclass(frozen=True, slots=True)
class Caution:
    code: str  # "POSSIBLE_SECRET" or "HIDDEN_CHARACTERS"
    where: str  # ID of the entry, evidence or source, or "title" or "text"
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.where} seems to contain {self.detail}."


@dataclass(frozen=True, slots=True)
class _Part:
    """One text of the pack."""

    where: str
    text: str
    name: str = ""  # which part of an entry or quote, if it is not its text
    is_evidence: bool = False


_Found = tuple[str, str, str]  # code, what it is, the characters themselves


def cautions(
    pack: Pack, left_out: Sequence[LeftOut] = (), text: str | None = None
) -> list[Caution]:
    """About everything in the pack except `left_out`. With `text`, the finished text that belongs
    to `left_out`: about exactly what is in it, read as a whole."""
    out = {(item.kind == EVIDENCE, item.id) for item in left_out}
    found: dict[Caution, None] = {}
    seen: set[tuple[bool, str, str]] = set()  # evidence or not, place, what
    titles: set[_Found] = set()
    for part in dict.fromkeys(_parts(pack, out)):
        for code, detail, match in _findings(part.text):
            # Not all names and titles of a pack are written into the text.
            if part.name and text is not None and match not in text:
                continue
            place = f" in {part.name}" if part.name else ""
            found[Caution(code, part.where, detail + place)] = None
            seen.add((part.is_evidence, part.where, detail))
            if part.name == _SOURCE:
                titles.add((code, detail, match))
    if text is not None:
        places = _Places(pack, out, text)
        for start, finding in _positions(text):
            is_evidence, where = places.at(start)
            code, detail, _ = finding
            # The title of a source is written wherever it is quoted. One warning is enough.
            if (is_evidence, where, detail) not in seen and finding not in titles:
                found[Caution(code, where, detail)] = None
    return list(found)


def _positions(text: str) -> Iterator[tuple[int, _Found]]:
    for detail, pattern in _SECRETS.items():
        for match in pattern.finditer(text):
            yield match.start(), ("POSSIBLE_SECRET", detail, match[0])
    for match in _HIDDEN.finditer(text):
        yield match.start(), ("HIDDEN_CHARACTERS", "characters that are not visible", match[0])


def _findings(text: str) -> list[_Found]:
    return list(dict.fromkeys(finding for _, finding in _positions(text)))


class _Places:
    """Which entry or quote a position in the finished text belongs to."""

    def __init__(self, pack: Pack, out: set[tuple[bool, str]], text: str) -> None:
        self._starts: list[int] = []
        self._ends: list[int] = []
        self._names: list[tuple[bool, str]] = []
        end = 0
        for item in items_of(pack, show_ids=False):
            is_evidence = item.kind == EVIDENCE
            name = (is_evidence, item.id.removeprefix(f"{EVIDENCE}:") if is_evidence else item.id)
            start = -1 if name in out else text.find(item.text, end)
            if start < 0:
                continue
            end = start + len(item.text)
            self._starts.append(start)
            self._ends.append(end)
            self._names.append(name)

    def at(self, position: int) -> tuple[bool, str]:
        number = bisect_right(self._starts, position) - 1
        if number >= 0 and position < self._ends[number]:
            return self._names[number]
        return False, "title" if number < 0 else "text"


_SOURCE = "its title"


def _parts(pack: Pack, out: set[tuple[bool, str]]) -> Iterator[_Part]:
    yield _Part("title", pack.title)
    for entry in pack.entries:
        if (False, entry.id) in out:
            continue
        yield _Part(entry.id, entry.text)
        if entry.reason:
            yield _Part(entry.id, entry.reason)
        if entry.kind not in KINDS:
            yield _Part(entry.id, entry.kind, "its kind")
        if entry.code:
            yield _Part(entry.id, entry.code.path or "", "the path of the code")
            yield _Part(entry.id, entry.code.language or "", "the language of the code")
    for item in pack.evidence:
        if (True, item.id) in out:
            continue
        for quote in item.quotes:
            yield _Part(item.id, quote.text, is_evidence=True)
        for title in item.section:
            yield _Part(item.id, title, "the title of a section", is_evidence=True)
    for source in pack.sources:
        yield _Part(source.id, source.title, _SOURCE)
