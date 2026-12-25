"""Warnings about a pack before it is saved or handed over: likely secrets and hidden text.

Known patterns only, so no warning does not mean that there is nothing. Nothing is removed. A
finding names the place and never the text.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from tokenless_context.model import Pack
from tokenless_context.render import EVIDENCE, LeftOut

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
    where: str  # ID of the entry, evidence or source, or "title"
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.where} seems to contain {self.detail}."


def cautions(pack: Pack, left_out: Sequence[LeftOut] = ()) -> list[Caution]:
    """With `left_out` of a rendered text, only about what is in that text."""
    out = {(item.kind == EVIDENCE, item.id) for item in left_out}
    found = []
    for where, text in dict.fromkeys(_texts(pack, out)):
        for detail, pattern in _SECRETS.items():
            if pattern.search(text):
                found.append(Caution("POSSIBLE_SECRET", where, detail))
        if _HIDDEN.search(text):
            found.append(Caution("HIDDEN_CHARACTERS", where, "characters that are not visible"))
    return list(dict.fromkeys(found))


def _texts(pack: Pack, out: set[tuple[bool, str]]) -> Iterator[tuple[str, str]]:
    yield "title", pack.title
    for entry in pack.entries:
        if (False, entry.id) in out:
            continue
        yield entry.id, entry.text
        if entry.reason:
            yield entry.id, entry.reason
    for item in pack.evidence:
        if (True, item.id) in out:
            continue
        for quote in item.quotes:
            yield item.id, quote.text
    for source in pack.sources:
        yield source.id, source.title
