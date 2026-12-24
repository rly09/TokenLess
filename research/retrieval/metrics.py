"""Ranking and evidence metrics. No engine code, so that the scoring can be tested alone."""

from __future__ import annotations

import json
import math
import random
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

_TAG = re.compile(r"</?[a-z]{1,4}>")


def normalize(text: str) -> str:
    """Letters and digits only, so that two parsers agree in spite of hyphens and Markdown."""
    folded = unicodedata.normalize("NFKC", _TAG.sub("", text)).casefold()
    return "".join(char for char in folded if char.isalnum())


@dataclass(frozen=True)
class Anchor:
    page: int
    text: str
    also: tuple[str, ...] = ()  # more text that is needed on the page, such as a table header

    def found(self, pages: Mapping[int, str]) -> bool:
        """`pages`: normalized text by page number."""
        page = pages.get(self.page, "")
        return all(normalize(text) in page for text in (self.text, *self.also))


@dataclass(frozen=True)
class Question:
    id: str
    document: str
    split: str
    type: str
    text: str
    evidence: tuple[tuple[Anchor, ...], ...]  # every group is needed; one anchor of it is enough

    @property
    def answerable(self) -> bool:
        return bool(self.evidence)

    def groups_found(self, pages: Mapping[int, str]) -> frozenset[int]:
        return frozenset(
            number
            for number, group in enumerate(self.evidence)
            if any(anchor.found(pages) for anchor in group)
        )


def load_questions(path: Path, corrections: Path | None = None) -> list[Question]:
    """`corrections` adds alternative anchors. It cannot remove or change an anchor."""
    added = json.loads(corrections.read_text(encoding="utf-8")) if corrections else {}
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        extra = {entry["group"]: entry["anchors"] for entry in added.pop(item["id"], ())}
        groups = tuple(
            tuple(
                Anchor(a["page"], a["anchor"], tuple(a.get("also", ())))
                for a in (*group, *extra.get(number, ()))
            )
            for number, group in enumerate(item["evidence"])
        )
        result.append(
            Question(
                item["id"],
                item["document"],
                item["split"],
                item["type"],
                item["question"],
                groups,
            )
        )
    if added:
        raise ValueError(f"corrections for unknown questions: {', '.join(added)}")
    return result


def recall_at(ranked: Sequence[frozenset[int]], groups: int, k: int) -> float:
    """Share of the evidence groups in the first k chunks. `ranked`: groups in each chunk."""
    return len(frozenset().union(*ranked[:k])) / groups


def precision_at(ranked: Sequence[frozenset[int]], k: int) -> float:
    return sum(1 for found in ranked[:k] if found) / k


def reciprocal_rank(ranked: Sequence[frozenset[int]]) -> float:
    return next((1 / rank for rank, found in enumerate(ranked, 1) if found), 0.0)


def ndcg_at(ranked: Sequence[frozenset[int]], relevant: int, k: int) -> float:
    """Binary gains. `relevant`: chunks of the whole document that hold evidence."""
    if not relevant:
        return 0.0
    gain = sum(1 / math.log2(rank + 1) for rank, found in enumerate(ranked[:k], 1) if found)
    best = sum(1 / math.log2(rank + 1) for rank in range(1, min(relevant, k) + 1))
    return gain / best


def trigrams(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", unicodedata.normalize("NFKC", _TAG.sub("", text)).casefold())
    return set(zip(words, words[1:], words[2:], strict=False))


def cites_right_page(text: str, page: int, pages: Mapping[int, set[tuple[str, ...]]]) -> bool:
    """Whether the independent parser has most of `text` on `page`, and on no page more of it."""
    wanted = trigrams(text)
    if not wanted:
        return True

    def share(number: int) -> float:
        return len(wanted & pages.get(number, set())) / len(wanted)

    here = share(page)
    if here >= 0.8:
        return True
    return here >= 0.5 and all(share(number) <= here for number in pages)


def interval(
    values: Mapping[str, Sequence[float]],
    statistic: Callable[[list[float]], float] = lambda v: sum(v) / len(v),
    rounds: int = 2000,
) -> tuple[float, float]:
    """95 % bootstrap interval. Documents are drawn, not questions: questions on one document
    are not independent."""
    chooser = random.Random(20240501)  # noqa: S311 - reproducible sample
    names = sorted(values)
    results = sorted(
        statistic([v for name in chooser.choices(names, k=len(names)) for v in values[name]])
        for _ in range(rounds)
    )
    return results[int(0.025 * rounds)], results[int(0.975 * rounds)]
