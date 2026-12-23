"""Score extracted text against fixture ground truth, page by page."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

_SPACE = re.compile(r"\s+")
_HEADING = re.compile(r"^#{1,6} ", re.MULTILINE)
_TABLE_RULE = re.compile(r"^\|(?:-\|)+$", re.MULTILINE)
_BULLET = re.compile(r"^- ", re.MULTILINE)
_SCRIPT_MARKS = re.compile(r"[\^_{}]")


@dataclass(slots=True)
class Tally:
    hits: int = 0
    total: int = 0

    def add(self, hits: int, total: int) -> None:
        self.hits += hits
        self.total += total

    @property
    def percent(self) -> float | None:
        return round(100 * self.hits / self.total, 1) if self.total else None


def score(truth_pages: Sequence[dict[str, Any]], output_pages: Sequence[str]) -> dict[str, Any]:
    """Compare on the same page only, so a fact on the wrong page counts as lost.

    units_intact    body units (paragraphs, headings, rows) present verbatim after
                    whitespace collapsing
    word_recall     body words present, ignoring order
    sequence        word trigrams of the page body present, which falls when text is
                    reordered, split or interrupted
    facts_intact    critical strings: negations, amounts, exponents, citations
    table_rows      rows whose cells all appear on one output line, in order
    furniture_left  running header/footer copies still present (count, not percent)
    """
    names = ("units_intact", "word_recall", "sequence", "facts_intact", "table_rows")
    tallies = {name: Tally() for name in names}
    furniture_left = furniture_total = 0
    for truth, output in zip(truth_pages, output_pages, strict=True):
        if truth["image_only"]:
            continue
        plain = _plain(output)
        units = [_collapse(unit) for unit in truth["body"]]
        tallies["units_intact"].add(sum(unit in plain for unit in units), len(units))

        expected_words = " ".join(units).split()
        expected = Counter(expected_words)
        found = expected & Counter(plain.split())
        tallies["word_recall"].add(found.total(), expected.total())

        wanted, present = _trigrams(expected_words), _trigrams(plain.split())
        tallies["sequence"].add((wanted & present).total(), wanted.total())

        collapsed = _collapse(output.replace("|", " "))
        facts = [_collapse(fact) for fact in truth["facts"]]
        tallies["facts_intact"].add(sum(fact in collapsed for fact in facts), len(facts))

        rows = truth["table_rows"]
        lines = [_collapse(line.replace("|", " ")) for line in output.splitlines()]
        intact = sum(any(_collapse(" ".join(row)) in line for line in lines) for row in rows)
        tallies["table_rows"].add(intact, len(rows))

        furniture_total += len(truth["furniture"])
        output_lines = Counter(_collapse(line) for line in output.splitlines())
        furniture_left += sum(output_lines[_collapse(item)] > 0 for item in truth["furniture"])
    result: dict[str, Any] = {name: tally.percent for name, tally in tallies.items()}
    result["furniture_left"] = furniture_left
    result["furniture_total"] = furniture_total
    return result


def _trigrams(words: list[str]) -> Counter[tuple[str, ...]]:
    return Counter(zip(words, words[1:], words[2:], strict=False))


def _plain(output: str) -> str:
    text = _BULLET.sub("\u2022 ", _HEADING.sub("", _TABLE_RULE.sub("", output)))
    return _collapse(_SCRIPT_MARKS.sub("", text.replace("|", " ")))


def _collapse(text: str) -> str:
    return _SPACE.sub(" ", text).strip()
