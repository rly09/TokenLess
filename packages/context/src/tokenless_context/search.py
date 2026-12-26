"""Search in the statements, quotes and titles of several packs at once."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from tokenless_context.model import ACTIVE, KINDS, NOTE, Entry, Evidence, Pack
from tokenless_context.ranking import Ranker
from tokenless_context.render import EVIDENCE

TITLE = "title"


@dataclass(frozen=True, slots=True)
class PackHit:
    pack: int  # number of the pack in the order in which it was given
    kind: str  # of the entry, or "evidence" or "title"
    id: str  # of the entry or evidence; empty for the title
    status: str  # of the entry. Superseded ones are found too: they tell what was decided before
    text: str


class PackIndex:
    """Reads the packs once, for any number of questions."""

    def __init__(self, packs: Iterable[Pack]) -> None:
        found = [part for number, pack in enumerate(packs) for part in _parts(number, pack)]
        self._hits = [hit for hit, _ in found]
        self._keys = [_key(text) for _, text in found]
        self._ranker = Ranker([text for _, text in found])

    def search(self, question: str, limit: int = 20) -> list[PackHit]:
        """Best first, as the engine ranks them. It compares whole English words, so parts that
        contain every word of the question letter by letter follow. That finds the start of a word
        and other languages."""
        words = _key(question).split()
        if not words or limit < 1:
            return []
        order = dict.fromkeys(self._ranker.best(question, limit))
        for number, key in enumerate(self._keys):
            if len(order) >= limit:
                break
            if number not in order and all(word in key for word in words):
                order[number] = None
        return [self._hits[number] for number in order]


def _parts(number: int, pack: Pack) -> Iterator[tuple[PackHit, str]]:
    """Each hit with the text that is searched."""
    yield PackHit(number, TITLE, "", ACTIVE, pack.title), pack.title
    titles = {source.id: source.title for source in pack.sources}
    for entry in pack.entries:
        kind = entry.kind if entry.kind in KINDS else NOTE
        yield PackHit(number, kind, entry.id, entry.status, entry.text), _entry_text(entry)
    for item in pack.evidence:
        quotes = "\n".join(quote.text for quote in item.quotes)
        text = _evidence_text(item, quotes, titles[item.source])
        yield PackHit(number, EVIDENCE, item.id, ACTIVE, quotes), text


def _entry_text(entry: Entry) -> str:
    path = entry.code.path if entry.code else None
    return "\n".join(filter(None, (entry.text, entry.reason, path)))


def _evidence_text(item: Evidence, quotes: str, title: str) -> str:
    return "\n".join((quotes, *item.section, title))


def _key(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()
