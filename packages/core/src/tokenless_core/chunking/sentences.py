"""Sentence boundaries by rule. When in doubt, two sentences stay together."""

from __future__ import annotations

import re

_END = re.compile(r"[.!?][\"'”’)\]]*(?:\^(?:\{[^}]*\}|\w))?\s+(?=[\"'“‘(\[]?[A-Z0-9])")
_ABBREVIATION = re.compile(
    r"(?:\b(?:e\.g|i\.e|etc|vs|cf|al|approx|resp|incl|Fig|Figs|Eq|Eqs|Ref|Refs|Sec|Secs|Ch|No|Nos|"
    r"Vol|pp|p|Tab|Thm|Lem|Prop|Def|Dr|Mr|Mrs|Ms|Prof|Jr|Sr|St|Inc|Ltd|Co|Corp|Pub|Stat|Jan|Feb|"
    r"Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)|(?:^|[\s.(])[A-Za-z])\.$"
)


def sentence_starts(text: str) -> list[int]:
    """Offsets where a sentence starts, beginning with 0."""
    starts = [0]
    for match in _END.finditer(text):
        before = text[max(starts[-1], match.start() - 12) : match.start() + 1]
        if text[match.start()] == "." and _ABBREVIATION.search(before):
            continue
        starts.append(match.end())
    return starts


def ends_sentence(text: str) -> bool:
    return bool(re.search(r"[.!?:;][\"'”’)\]]*(?:\^(?:\{[^}]*\}|\w+))?\s*$", text))


def divide(text: str, starts: list[int], target: int, limit: int) -> list[tuple[int, int]]:
    """Ranges that cover the text without gaps, cut at `starts` and about `target` long.

    A single piece above `limit` is cut at a space, or anywhere if it has none.
    """
    pieces: list[tuple[int, int]] = []
    for start, end in zip(starts, [*starts[1:], len(text)], strict=True):
        while end - start > limit:
            space = max(
                text.rfind(" ", start + 1, start + target),
                text.rfind("\n", start + 1, start + target),
            )
            cut = space + 1 if space > start else start + target
            pieces.append((start, cut))
            start = cut
        pieces.append((start, end))
    merged = pieces[:1]
    for start, end in pieces[1:]:
        if end - merged[-1][0] <= target:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged
